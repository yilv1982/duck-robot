"""Forward-only flat walking task for the Feetech HD-1910 replica.

The reference velocity task samples forward/backward, lateral and yaw commands
and uses a loose linear-tracking std tuned for 0.4 m/s. For a dedicated
0.05-0.10 m/s forward gait that recipe has two failure modes:

  - rel_forward_envs is 0.2 by default and clamps vx to at least 0.3 m/s;
  - track_linear_velocity std=sqrt(0.1)~0.316 leaves ~0.90 reward for standing
    still at a 0.1 m/s command.

This task keeps the reference robot, BAM actuator, rewards, terminations and
61D/76D observation layout, but fixes the command distribution and tightens
only the linear-tracking std. Head and body command slots stay in the obs
contract as exact zeros so runtime deployment can keep feeding a 13D command
block without changing the policy input shape.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import torch

from mjlab.envs import ManagerBasedRlEnvCfg
from mjlab.managers import RewardTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg

from .microduck_hd1910_env_cfg import (
    MicroduckHD1910RlCfg,
    make_microduck_hd1910_velocity_env_cfg,
)


FORWARD_SPEED_RANGE = (0.05, 0.10)
FORWARD_STANDING_FRACTION = 0.10
FORWARD_TRACK_STD = 0.30
FORWARD_PLANAR_L1_WEIGHT = -2.0
FORWARD_MAX_ITERATIONS = 3000
FORWARD04_SPEED = 0.40
FORWARD04_MAX_ITERATIONS = 2000
FORWARD08_SPEED = 0.80
FORWARD08_MAX_ITERATIONS = 2000


def _zero_pose_ranges(dim: int) -> tuple[tuple[float, float], ...]:
    return tuple((0.0, 0.0) for _ in range(dim))


def forward_planar_velocity_l1(
    env,
    command_name: str = "twist",
    asset_cfg: SceneEntityCfg = SceneEntityCfg("robot"),
) -> torch.Tensor:
    """Non-negative planar speed error; use with a negative weight."""

    command = env.command_manager.get_command(command_name)
    actual = env.scene[asset_cfg.name].data.root_link_lin_vel_b
    return torch.linalg.vector_norm(command[:, :2] - actual[:, :2], dim=1)


def make_microduck_forward_env_cfg(
    play: bool = False,
    rough: bool = False,
) -> ManagerBasedRlEnvCfg:
    """Create the flat forward-only walking task."""

    cfg = make_microduck_hd1910_velocity_env_cfg(play=play, rough=rough)

    command = cfg.commands["twist"]
    command.ranges.lin_vel_x = FORWARD_SPEED_RANGE
    command.ranges.lin_vel_y = (0.0, 0.0)
    command.ranges.ang_vel_z = (0.0, 0.0)
    command.rel_standing_envs = FORWARD_STANDING_FRACTION
    # The base velocity command forces a 0.2 forward bucket and clamps vx to
    # >=0.3 m/s. That is incompatible with the 0.05-0.10 m/s task.
    command.rel_forward_envs = 0.0
    command.rel_heading_envs = 0.0
    command.rel_world_envs = 0.0
    command.rel_turn_in_place_envs = 0.0
    command.heading_command = False
    # mjlab validates that heading ranges are unset when heading control is off.
    command.ranges.heading = None
    command.init_velocity_prob = 0.0

    # Keep the 4D/6D command slots for the 61D runtime contract, but make them
    # exact zeros. The reference curricula would widen them later; remove those
    # curricula so the slots cannot silently become non-zero during training.
    cfg.commands["head_pose"].ranges = _zero_pose_ranges(4)
    cfg.commands["body_pose"].ranges = _zero_pose_ranges(6)
    for curriculum_name in ("head_pose_range", "body_pose_range", "standing_envs"):
        cfg.curriculum.pop(curriculum_name, None)

    # Reference std is sqrt(0.1)~0.316. A tight 0.05 Gaussian kills the
    # gradient once the random policy is >0.1 m/s off command; 0.30 keeps a
    # usable basin. The extra L1 term gives a non-zero gradient for large
    # speed errors (the Gaussian alone is ~0 at 0.5 m/s error).
    cfg.rewards["track_linear_velocity"].params["std"] = FORWARD_TRACK_STD
    cfg.rewards["forward_planar_velocity_l1"] = RewardTermCfg(
        func=forward_planar_velocity_l1,
        weight=FORWARD_PLANAR_L1_WEIGHT,
        params={
            "command_name": "twist",
            "asset_cfg": SceneEntityCfg("robot"),
        },
    )

    return cfg


MicroduckForwardRlCfg = replace(
    deepcopy(MicroduckHD1910RlCfg),
    experiment_name="microduck_hd1910_forward",
    run_name="hd1910_forward",
    max_iterations=FORWARD_MAX_ITERATIONS,
)


def make_microduck_forward04_env_cfg(
    play: bool = False,
    rough: bool = False,
) -> ManagerBasedRlEnvCfg:
    """Forward task for a fixed 0.40 m/s command, used for warm-start training."""

    cfg = make_microduck_forward_env_cfg(play=play, rough=rough)
    command = cfg.commands["twist"]
    command.ranges.lin_vel_x = (FORWARD04_SPEED, FORWARD04_SPEED)
    # Every env receives the 0.4 m/s command; no standing bucket.
    command.rel_standing_envs = 0.0
    return cfg


MicroduckForward04RlCfg = replace(
    deepcopy(MicroduckHD1910RlCfg),
    experiment_name="microduck_hd1910_forward",
    run_name="hd1910_forward04",
    max_iterations=FORWARD04_MAX_ITERATIONS,
)


def make_microduck_forward08_env_cfg(
    play: bool = False,
    rough: bool = False,
) -> ManagerBasedRlEnvCfg:
    """Forward task for a fixed 0.80 m/s command, used for warm-start training."""

    cfg = make_microduck_forward_env_cfg(play=play, rough=rough)
    command = cfg.commands["twist"]
    command.ranges.lin_vel_x = (FORWARD08_SPEED, FORWARD08_SPEED)
    command.rel_standing_envs = 0.0
    return cfg


MicroduckForward08RlCfg = replace(
    deepcopy(MicroduckHD1910RlCfg),
    experiment_name="microduck_hd1910_forward",
    run_name="hd1910_forward08",
    max_iterations=FORWARD08_MAX_ITERATIONS,
)
