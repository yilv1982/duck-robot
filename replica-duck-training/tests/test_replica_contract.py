"""Fidelity contract for the replica training tree.

These tests pin the reference values that make up the training recipe: PPO,
BAM, rewards, terminations, commands, observation layout and task registration.
They are meant to run inside the training environment (mjlab + BAM installed),
not on a bare Windows host.
"""

from __future__ import annotations

import math

import pytest

from mjlab.tasks.registry import list_tasks, load_env_cfg, load_rl_cfg

from mjlab_microduck.tasks.microduck_hd1910_env_cfg import (
    make_microduck_hd1910_velocity_env_cfg,
)
from mjlab_microduck.tasks.microduck_velocity_env_cfg import (
    MicroduckRlCfg,
    make_microduck_velocity_env_cfg,
)


FLAT = "Mjlab-Velocity-Flat-MicroDuck"
FLAT_HD = "Mjlab-Velocity-Flat-MicroDuck-HD1910"

ACTOR_TERMS = [
    "base_ang_vel",
    "projected_gravity",
    "joint_pos",
    "joint_vel",
    "actions",
    "command",
    "head_command",
    "body_command",
]
CRITIC_TERMS = [
    "base_lin_vel",
    "base_ang_vel",
    "projected_gravity",
    "joint_pos",
    "joint_vel",
    "actions",
    "command",
    "foot_height",
    "foot_air_time",
    "foot_contact",
    "foot_contact_forces",
    "head_command",
    "body_command",
]
TERM_DIMS = {
    "base_lin_vel": 3,
    "base_ang_vel": 3,
    "projected_gravity": 3,
    "joint_pos": 14,
    "joint_vel": 14,
    "actions": 14,
    "command": 3,
    "foot_height": 2,
    "foot_air_time": 2,
    "foot_contact": 2,
    "foot_contact_forces": 6,
    "head_command": 4,
    "body_command": 6,
}

EXPECTED_REWARD_WEIGHTS = {
    "track_linear_velocity": 2.0,
    "track_angular_velocity": 2.0,
    "upright": 2.0,
    "pose": 1.0,
    "body_ang_vel": -0.05,
    "angular_momentum": -0.02,
    "dof_pos_limits": -1.0,
    "action_rate_l2": -0.1,
    "air_time": 3.0,
    "foot_clearance": -2.0,
    "foot_swing_height": -0.25,
    "foot_slip": -0.1,
    "self_collisions": -1.0,
    "head_pose_tracking": 2.0,
    "body_pose_tracking": 0.0,
    "head_pose_bias": 0.0,
}


def _robot_cfg(env_cfg):
    return env_cfg.scene.entities["robot"]


def _weights(env_cfg):
    return {name: term.weight for name, term in env_cfg.rewards.items()}


def test_ppo_hyperparameters_match_reference():
    cfg = load_rl_cfg(FLAT_HD)
    assert cfg.actor.hidden_dims == (512, 256, 128)
    assert cfg.critic.hidden_dims == (512, 256, 128)
    assert cfg.actor.activation == "elu"
    assert cfg.critic.activation == "elu"
    assert cfg.actor.obs_normalization is True
    assert cfg.critic.obs_normalization is True
    assert cfg.actor.distribution_cfg == {
        "class_name": "GaussianDistribution",
        "init_std": 1.0,
        "std_type": "scalar",
    }
    alg = cfg.algorithm
    assert alg.value_loss_coef == 1.0
    assert alg.use_clipped_value_loss is True
    assert alg.clip_param == 0.2
    assert alg.entropy_coef == 0.01
    assert alg.num_learning_epochs == 5
    assert alg.num_mini_batches == 4
    assert alg.learning_rate == 1.0e-3
    assert alg.schedule == "adaptive"
    assert alg.gamma == 0.99
    assert alg.lam == 0.95
    assert alg.desired_kl == 0.01
    assert alg.max_grad_norm == 1.0
    assert alg.symmetry_cfg is None
    assert cfg.num_steps_per_env == 24
    assert cfg.save_interval == 250
    assert cfg.max_iterations == 50_000
    assert cfg.experiment_name == "microduck_hd1910_velocity"
    assert cfg.logger == "tensorboard"


def test_observation_layout_is_61_actor_and_76_critic():
    cfg = make_microduck_velocity_env_cfg()
    assert list(cfg.observations["actor"].terms) == ACTOR_TERMS
    assert list(cfg.observations["critic"].terms) == CRITIC_TERMS
    assert sum(TERM_DIMS[name] for name in ACTOR_TERMS) == 61
    assert sum(TERM_DIMS[name] for name in CRITIC_TERMS) == 76
    assert cfg.observations["actor"].concatenate_terms is True
    assert cfg.observations["critic"].concatenate_terms is True
    assert cfg.observations["actor"].enable_corruption is True
    assert cfg.observations["critic"].enable_corruption is False
    # Command block order is part of the runtime contract: twist, head, body.
    assert cfg.observations["actor"].terms["command"].params["command_name"] == "twist"
    assert cfg.observations["actor"].terms["head_command"].params["command_name"] == "head_pose"
    assert cfg.observations["actor"].terms["body_command"].params["command_name"] == "body_pose"


def test_reward_weights_and_key_parameters_match_reference():
    cfg = make_microduck_velocity_env_cfg()
    assert _weights(cfg) == EXPECTED_REWARD_WEIGHTS
    assert "soft_landing" not in cfg.rewards
    assert cfg.rewards["track_linear_velocity"].params["std"] == pytest.approx(math.sqrt(0.1))
    assert cfg.rewards["track_angular_velocity"].params["std"] == pytest.approx(math.sqrt(0.5))
    assert cfg.rewards["upright"].params["std"] == pytest.approx(math.sqrt(0.05))
    assert cfg.rewards["pose"].params["walking_threshold"] == 0.01
    assert cfg.rewards["air_time"].params["threshold_min"] == 0.125
    assert cfg.rewards["air_time"].params["threshold_max"] == 0.300
    assert cfg.rewards["foot_clearance"].params["target_height"] == 0.02
    assert cfg.rewards["foot_swing_height"].params["target_height"] == 0.02
    assert cfg.rewards["foot_slip"].params["command_threshold"] == 0.01
    assert cfg.rewards["head_pose_tracking"].params["std"] == 0.5
    assert cfg.rewards["body_pose_tracking"].params["nominal_height"] == 0.095
    assert cfg.rewards["body_pose_tracking"].params["angle_std"] == pytest.approx(math.radians(15))
    assert cfg.rewards["head_pose_bias"].params["tau_s"] == 1.0
    pose_joints = cfg.rewards["pose"].params["asset_cfg"].joint_names
    assert pose_joints == (r"^(?!passive_|.*neck.*|.*head.*).*",)


def test_terminations_match_reference():
    cfg = make_microduck_velocity_env_cfg()
    assert set(cfg.terminations) == {
        "time_out",
        "fell_over",
        "out_of_terrain_bounds",
        "nan_state",
    }
    assert cfg.terminations["time_out"].time_out is True
    assert cfg.terminations["fell_over"].params["limit_angle"] == pytest.approx(math.radians(70.0))
    assert cfg.terminations["out_of_terrain_bounds"].time_out is True
    assert cfg.terminations["nan_state"].time_out is False
    assert cfg.terminations["nan_state"].params["sensor_names"] == ("feet_ground_contact",)


def test_actions_commands_and_curricula_match_reference():
    cfg = make_microduck_velocity_env_cfg()
    action = cfg.actions["joint_pos"]
    assert action.scale == 1.0
    assert action.use_default_offset is True
    twist = cfg.commands["twist"]
    assert twist.rel_standing_envs == 0.02
    assert twist.rel_heading_envs == 0.0
    assert twist.rel_turn_in_place_envs == 0.15
    assert twist.ranges.lin_vel_x == (-0.4, 0.4)
    assert twist.ranges.lin_vel_y == (-0.3, 0.3)
    assert twist.ranges.ang_vel_z == (-1.0, 1.0)
    head = cfg.commands["head_pose"]
    assert head.resampling_time_range == (2.0, 5.0)
    assert head.ranges == (
        (-0.05, 0.05),
        (-0.05, 0.05),
        (-0.07, 0.07),
        (-0.015, 0.015),
    )
    body = cfg.commands["body_pose"]
    assert body.ranges[3:] == ((-0.05, 0.05), (-0.05, 0.05), (-0.05, 0.05))
    # Curriculum stages are env-step based (iteration x 24).
    action_cur = cfg.curriculum["action_rate_weight"].params["weight_stages"]
    assert action_cur[0] == {"step": 0, "weight": -0.1}
    assert action_cur[-1] == {"step": 1500 * 24, "weight": -1.0}
    assert "command_vel" not in cfg.curriculum
    assert "terrain_levels" not in cfg.curriculum


def test_hd1910_bam_contract():
    cfg = load_env_cfg(FLAT_HD)
    actuators = _robot_cfg(cfg).articulation.actuators
    assert len(actuators) == 1
    actuator = actuators[0]
    assert type(actuator).__name__ == "FeetechBamActuatorCfg"
    assert actuator.target_names_expr == (r"^(?!passive_).*",)
    assert actuator.json_path.endswith("1910_m6.json")
    assert actuator.kp_fw == 5.0
    assert actuator.vin_range == (7.4, 8.0)
    assert actuator.vin_drop_gain_range == (0.0, 0.2)
    assert actuator.vin_min == 7.0
    assert actuator.delay_min_lag == 3
    assert actuator.delay_max_lag == 6
    assert "expand_bam_friction_fields" in cfg.events
    assert cfg.decimation * cfg.sim.mujoco.timestep == pytest.approx(0.02)
    assert list(cfg.observations["actor"].terms) == ACTOR_TERMS


def test_task_registry_has_bam_tasks():
    tasks = set(list_tasks())
    for task in (FLAT, FLAT_HD):
        assert task in tasks


def test_hd1910_factory_isolated_from_base_factory():
    first = make_microduck_hd1910_velocity_env_cfg()
    first_robot = _robot_cfg(first)
    first_robot.articulation.actuators[0].kp_fw = 99
    first_robot.init_state.joint_pos[".*left_hip_pitch.*"] = 1.0
    second = make_microduck_hd1910_velocity_env_cfg()
    original = make_microduck_velocity_env_cfg()
    assert _robot_cfg(second).articulation.actuators[0].kp_fw == 5.0
    assert _robot_cfg(second).init_state == _robot_cfg(original).init_state
    base_actuator = _robot_cfg(original).articulation.actuators[0]
    assert base_actuator.motor_name == "xl330"
    assert base_actuator.kp_fw == 200.0
    assert MicroduckRlCfg.experiment_name == "velocity"
