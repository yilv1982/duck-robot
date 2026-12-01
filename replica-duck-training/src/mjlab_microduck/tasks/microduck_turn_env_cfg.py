"""In-place turning task for the Feetech HD-1910 replica.

Warm-started from the 0.8 m/s forward policy. Training starts from its known
0.8 m/s forward command and ramps to zero linear velocity plus a fixed positive
yaw rate, so the policy is not asked to turn in place while it is still in a
forward gait basin. Short-term radial deviation is allowed; a dead-band
penalty starts at TURN_ORIGIN_RADIUS so the policy is only pushed back once it
has wandered outside the requested 10 cm circle.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import torch

from mjlab.envs import ManagerBasedRlEnvCfg
from mjlab.managers import CurriculumTermCfg, RewardTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg

from .microduck_forward_env_cfg import make_microduck_forward_env_cfg
from .microduck_hd1910_env_cfg import MicroduckHD1910RlCfg


TURN_YAW_RATE = 0.5
TURN_YAW_START = 0.0
TURN_LINEAR_START = 0.8
TURN_YAW_WARMUP_ITERS = 800
TURN_STEPS_PER_ENV = 24
TURN_ORIGIN_RADIUS = 0.10
TURN_ORIGIN_START_RADIUS = 20.0
TURN_ORIGIN_WEIGHT = -4.0
TURN_MAX_ITERATIONS = 2000


def turn_origin_radius(
    env,
    asset_cfg: SceneEntityCfg = SceneEntityCfg("robot"),
    radius: float = TURN_ORIGIN_RADIUS,
) -> torch.Tensor:
    """Non-negative cost outside the allowed origin radius; use a negative weight."""

    pos_xy = env.scene[asset_cfg.name].data.root_link_pos_w[:, :2]
    # Each parallel env lives at a different terrain origin; compare against
    # its own episode-start position, not the world origin.
    if not hasattr(env, "_turn_origin_xy"):
        env._turn_origin_xy = pos_xy.clone()
    reset_mask = env.episode_length_buf <= 1
    if reset_mask.any():
        env._turn_origin_xy[reset_mask] = pos_xy[reset_mask]
    distance = torch.linalg.vector_norm(pos_xy - env._turn_origin_xy, dim=1)
    return torch.clamp(distance - radius, min=0.0)


def turn_command_curriculum(
    env,
    env_ids,
    command_name: str = "twist",
    linear_start: float = TURN_LINEAR_START,
    yaw_start: float = TURN_YAW_START,
    yaw_end: float = TURN_YAW_RATE,
    origin_start: float = TURN_ORIGIN_START_RADIUS,
    origin_end: float = TURN_ORIGIN_RADIUS,
    warmup_iters: float = TURN_YAW_WARMUP_ITERS,
) -> dict[str, float]:
    """Move from forward walking to zero-linear / full-yaw in-place turning."""

    del env_ids
    counter = int(env.common_step_counter)
    # The curriculum manager also runs during env construction/reset, before
    # runner.load restores the training iteration. Defer the baseline until
    # the first non-zero counter so resume does not jump straight to the end.
    if not hasattr(env, "_turn_curriculum_step0"):
        env._turn_curriculum_step0 = counter if counter > 0 else None
    if env._turn_curriculum_step0 is None:
        if counter > 0:
            env._turn_curriculum_step0 = counter
        elapsed_steps = 0
    else:
        elapsed_steps = counter - env._turn_curriculum_step0
    iteration = float(elapsed_steps) / TURN_STEPS_PER_ENV
    fraction = min(max(iteration / warmup_iters, 0.0), 1.0)
    linear = linear_start * (1.0 - fraction)
    yaw = yaw_start + (yaw_end - yaw_start) * fraction
    origin = origin_start + (origin_end - origin_start) * fraction
    term = env.command_manager.get_term(command_name)
    term.cfg.ranges.lin_vel_x = (linear, linear)
    term.cfg.ranges.ang_vel_z = (yaw, yaw)
    env.reward_manager.get_term_cfg("turn_origin_radius").params["radius"] = origin
    return {
        "turn_linear": linear,
        "turn_yaw": yaw,
        "turn_origin_radius": origin,
    }


def make_microduck_turn_env_cfg(
    play: bool = False,
    rough: bool = False,
    curriculum: bool = True,
) -> ManagerBasedRlEnvCfg:
    """Create the flat in-place turning task."""

    cfg = make_microduck_forward_env_cfg(play=play, rough=rough)
    command = cfg.commands["twist"]
    command.ranges.lin_vel_y = (0.0, 0.0)
    command.rel_standing_envs = 0.0
    if play or not curriculum:
        command.ranges.lin_vel_x = (0.0, 0.0)
        command.ranges.ang_vel_z = (TURN_YAW_RATE, TURN_YAW_RATE)
        origin_radius = TURN_ORIGIN_RADIUS
    else:
        command.ranges.lin_vel_x = (TURN_LINEAR_START, TURN_LINEAR_START)
        command.ranges.ang_vel_z = (TURN_YAW_START, TURN_YAW_START)
        origin_radius = TURN_ORIGIN_START_RADIUS

    cfg.rewards["turn_origin_radius"] = RewardTermCfg(
        func=turn_origin_radius,
        weight=TURN_ORIGIN_WEIGHT,
        params={
            "asset_cfg": SceneEntityCfg("robot"),
            "radius": origin_radius,
        },
    )
    if not play and curriculum:
        # The 0.8 m/s policy is stable while walking forward. Ramp its forward
        # command to zero while yaw rises to 0.5, and shrink the origin
        # dead-band from 20 m to 0.1 m over the first 800 iterations.
        cfg.curriculum["turn_command"] = CurriculumTermCfg(
            func=turn_command_curriculum,
            params={
                "command_name": "twist",
                "linear_start": TURN_LINEAR_START,
                "yaw_start": TURN_YAW_START,
                "yaw_end": TURN_YAW_RATE,
                "origin_start": TURN_ORIGIN_START_RADIUS,
                "origin_end": TURN_ORIGIN_RADIUS,
                "warmup_iters": TURN_YAW_WARMUP_ITERS,
            },
        )
    return cfg


MicroduckTurnRlCfg = replace(
    deepcopy(MicroduckHD1910RlCfg),
    experiment_name="microduck_hd1910_forward",
    run_name="hd1910_turn",
    max_iterations=TURN_MAX_ITERATIONS,
)

# Ablation: same final command/reward, no curriculum, same warm start.
MicroduckTurnJumpRlCfg = replace(
    deepcopy(MicroduckHD1910RlCfg),
    experiment_name="microduck_hd1910_forward",
    run_name="hd1910_turn_jump",
    max_iterations=1000,
)
