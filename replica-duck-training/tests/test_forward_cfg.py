"""Contract tests for the dedicated forward-only walking task."""

from __future__ import annotations

import math

import pytest

import mjlab_microduck.tasks  # noqa: F401  (registers replica task ids)
from mjlab.tasks.registry import list_tasks, load_env_cfg, load_rl_cfg


TASK = "Mjlab-Forward-Flat-MicroDuck-HD1910"
TASK04 = "Mjlab-Forward04-Flat-MicroDuck-HD1910"
TASK08 = "Mjlab-Forward08-Flat-MicroDuck-HD1910"
TASK_TURN = "Mjlab-TurnInPlace-Flat-MicroDuck-HD1910"
TASK_TURN_JUMP = "Mjlab-TurnJump-Flat-MicroDuck-HD1910"
BASE = "Mjlab-Velocity-Flat-MicroDuck-HD1910"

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


def _weights(cfg):
    return {name: term.weight for name, term in cfg.rewards.items()}


def test_forward_task_registered():
    assert TASK in list_tasks()


def test_forward_command_contract():
    cfg = load_env_cfg(TASK)
    command = cfg.commands["twist"]
    assert command.ranges.lin_vel_x == (0.05, 0.10)
    assert command.ranges.lin_vel_y == (0.0, 0.0)
    assert command.ranges.ang_vel_z == (0.0, 0.0)
    assert command.rel_standing_envs == 0.10
    assert command.rel_forward_envs == 0.0
    assert command.rel_heading_envs == 0.0
    assert command.rel_world_envs == 0.0
    assert command.rel_turn_in_place_envs == 0.0
    assert command.heading_command is False
    assert command.ranges.heading is None
    assert command.init_velocity_prob == 0.0


def test_forward_zero_head_and_body_commands():
    cfg = load_env_cfg(TASK)
    assert cfg.commands["head_pose"].ranges == ((0.0, 0.0),) * 4
    assert cfg.commands["body_pose"].ranges == ((0.0, 0.0),) * 6
    assert "head_pose_range" not in cfg.curriculum
    assert "body_pose_range" not in cfg.curriculum
    assert "standing_envs" not in cfg.curriculum


def test_forward_observation_action_and_termination_contract():
    cfg = load_env_cfg(TASK)
    assert list(cfg.observations["actor"].terms) == ACTOR_TERMS
    assert list(cfg.observations["critic"].terms) == CRITIC_TERMS
    assert cfg.actions["joint_pos"].scale == 1.0
    assert cfg.actions["joint_pos"].use_default_offset is True
    assert set(cfg.terminations) == {
        "time_out",
        "fell_over",
        "out_of_terrain_bounds",
        "nan_state",
    }
    assert cfg.terminations["fell_over"].params["limit_angle"] == pytest.approx(
        math.radians(70.0)
    )
    assert cfg.decimation * cfg.sim.mujoco.timestep == pytest.approx(0.02)


def test_forward04_is_fixed_04_mps_warm_start_task():
    cfg = load_env_cfg(TASK04)
    command = cfg.commands["twist"]
    assert command.ranges.lin_vel_x == (0.40, 0.40)
    assert command.ranges.lin_vel_y == (0.0, 0.0)
    assert command.ranges.ang_vel_z == (0.0, 0.0)
    assert command.rel_standing_envs == 0.0
    assert cfg.rewards["track_linear_velocity"].params["std"] == 0.30
    assert _weights(cfg)["forward_planar_velocity_l1"] == -2.0
    rl = load_rl_cfg(TASK04)
    assert rl.experiment_name == "microduck_hd1910_forward"
    assert rl.max_iterations == 2000
    # The 0.05-0.10 m/s task must remain unchanged.
    assert load_env_cfg(TASK).commands["twist"].ranges.lin_vel_x == (0.05, 0.10)


def test_forward08_is_fixed_08_mps_warm_start_task():
    cfg = load_env_cfg(TASK08)
    command = cfg.commands["twist"]
    assert command.ranges.lin_vel_x == (0.80, 0.80)
    assert command.ranges.lin_vel_y == (0.0, 0.0)
    assert command.ranges.ang_vel_z == (0.0, 0.0)
    assert command.rel_standing_envs == 0.0
    rl = load_rl_cfg(TASK08)
    assert rl.experiment_name == "microduck_hd1910_forward"
    assert rl.max_iterations == 2000
    # Earlier task variants must remain unchanged.
    assert load_env_cfg(TASK04).commands["twist"].ranges.lin_vel_x == (0.40, 0.40)
    assert load_env_cfg(TASK).commands["twist"].ranges.lin_vel_x == (0.05, 0.10)


def test_turn_is_fixed_yaw_and_origin_radius_task():
    cfg = load_env_cfg(TASK_TURN)
    command = cfg.commands["twist"]
    assert command.ranges.lin_vel_x == (0.8, 0.8)
    assert command.ranges.lin_vel_y == (0.0, 0.0)
    assert command.ranges.ang_vel_z == (0.0, 0.0)
    assert command.rel_standing_envs == 0.0
    assert _weights(cfg)["turn_origin_radius"] == -4.0
    assert cfg.rewards["turn_origin_radius"].params["radius"] == 20.0
    assert "turn_command" in cfg.curriculum
    play_cfg = load_env_cfg(TASK_TURN, play=True)
    assert play_cfg.commands["twist"].ranges.lin_vel_x == (0.0, 0.0)
    assert play_cfg.commands["twist"].ranges.ang_vel_z == (0.5, 0.5)
    assert play_cfg.rewards["turn_origin_radius"].params["radius"] == 0.10
    assert "turn_command" not in play_cfg.curriculum
    rl = load_rl_cfg(TASK_TURN)
    assert rl.experiment_name == "microduck_hd1910_forward"
    assert rl.max_iterations == 2000
    # Earlier variants must remain unchanged.
    assert load_env_cfg(TASK08).commands["twist"].ranges.lin_vel_x == (0.80, 0.80)
    assert load_env_cfg(TASK04).commands["twist"].ranges.lin_vel_x == (0.40, 0.40)


def test_turn_jump_ablation_has_no_curriculum():
    cfg = load_env_cfg(TASK_TURN_JUMP)
    command = cfg.commands["twist"]
    assert command.ranges.lin_vel_x == (0.0, 0.0)
    assert command.ranges.ang_vel_z == (0.5, 0.5)
    assert cfg.rewards["turn_origin_radius"].params["radius"] == 0.10
    assert "turn_command" not in cfg.curriculum
    rl = load_rl_cfg(TASK_TURN_JUMP)
    assert rl.max_iterations == 1000
    # The curriculum task must still start from the forward command.
    assert load_env_cfg(TASK_TURN).commands["twist"].ranges.lin_vel_x == (0.8, 0.8)


def test_forward_rewards_add_planar_speed_penalty():
    cfg = load_env_cfg(TASK)
    base = load_env_cfg(BASE)
    forward_weights = _weights(cfg)
    base_weights = _weights(base)
    assert set(forward_weights) - set(base_weights) == {"forward_planar_velocity_l1"}
    assert forward_weights["forward_planar_velocity_l1"] == -2.0
    for name, weight in base_weights.items():
        assert forward_weights[name] == weight
    assert cfg.rewards["track_linear_velocity"].params["std"] == 0.30
    assert base.rewards["track_linear_velocity"].params["std"] == pytest.approx(
        math.sqrt(0.1)
    )
    assert "head_pose_tracking" in cfg.rewards
    assert cfg.rewards["head_pose_tracking"].weight == 2.0
    assert cfg.rewards["body_pose_tracking"].weight == 0.0


def test_forward_ppo_contract():
    cfg = load_rl_cfg(TASK)
    assert cfg.experiment_name == "microduck_hd1910_forward"
    assert cfg.max_iterations == 3000
    assert cfg.num_steps_per_env == 24
    assert cfg.save_interval == 250
    assert cfg.actor.hidden_dims == (512, 256, 128)
    assert cfg.critic.hidden_dims == (512, 256, 128)
    assert cfg.actor.obs_normalization is True
    assert cfg.algorithm.learning_rate == 1.0e-3
    assert cfg.algorithm.desired_kl == 0.01


def test_forward_does_not_mutate_base_task():
    forward = load_env_cfg(TASK)
    base = load_env_cfg(BASE)
    assert forward.commands["twist"].ranges.lin_vel_x == (0.05, 0.10)
    assert base.commands["twist"].ranges.lin_vel_x == (-0.4, 0.4)
    assert "head_pose_range" in base.curriculum
    assert "standing_envs" in base.curriculum
    assert base.rewards["track_linear_velocity"].params["std"] == pytest.approx(
        math.sqrt(0.1)
    )
