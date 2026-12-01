"""Fixed-command evaluation for the forward walking policy.

This is intentionally small: it loads a training checkpoint, disables the
randomization/push events, holds a fixed forward command, and records root
velocity/height plus available foot-contact signals. It does not export ONNX.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

import torch

import mjlab_microduck.tasks  # noqa: F401
from mjlab.envs import ManagerBasedRlEnv
from mjlab.rl import RslRlVecEnvWrapper
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls
from mjlab.utils.wrappers import VideoRecorder


TASK = "Mjlab-Forward-Flat-MicroDuck-HD1910"
DISABLE_EVENTS = (
    "push_robot",
    "randomize_com",
    "randomize_head_com",
    "randomize_joint_friction",
    "randomize_armature",
    "randomize_mass_inertia",
    "foot_friction",
    "encoder_bias",
    "base_com",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default=TASK)
    parser.add_argument("--checkpoint-file", required=True)
    parser.add_argument("--out", default="eval/forward_v1.json")
    parser.add_argument("--commands", default="0.05,0.075,0.10")
    parser.add_argument(
        "--command-axis",
        choices=("vx", "wz"),
        default="vx",
        help="Assign each command to forward velocity or yaw rate.",
    )
    parser.add_argument("--num-envs", type=int, default=0)
    parser.add_argument("--duration", type=float, default=20.0)
    parser.add_argument("--device", default="cuda:0")
    parser.add_argument("--video", action="store_true")
    parser.add_argument("--video-length", type=int, default=1000)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    commands = [float(x) for x in args.commands.split(",") if x.strip()]
    if not commands:
        raise ValueError("no commands")

    num_envs = args.num_envs or len(commands) * 3
    env_cfg = load_env_cfg(args.task, play=True)
    env_cfg.scene.num_envs = num_envs
    env_cfg.episode_length_s = args.duration
    env_cfg.seed = 0
    env_cfg.commands["twist"].resampling_time_range = (1000.0, 1000.0)
    env_cfg.observations["actor"].enable_corruption = False
    for name in DISABLE_EVENTS:
        env_cfg.events.pop(name, None)
    # Curricula can reference the events/rewards removed above; use fixed
    # nominal values for a deterministic evaluation.
    env_cfg.curriculum.clear()

    agent_cfg = load_rl_cfg(args.task)
    runner_cls = load_runner_cls(args.task)
    if runner_cls is None:
        from rsl_rl.runners import OnPolicyRunner as runner_cls

    render_mode = "rgb_array" if args.video else None
    env = ManagerBasedRlEnv(cfg=env_cfg, device=args.device, render_mode=render_mode)
    if args.video:
        env = VideoRecorder(
            env,
            video_folder=Path(args.out).parent / "videos",
            step_trigger=lambda step: step == 0,
            video_length=args.video_length,
            disable_logger=True,
        )
    env = RslRlVecEnvWrapper(env, clip_actions=agent_cfg.clip_actions)
    runner = runner_cls(env, asdict(agent_cfg), device=args.device)
    runner.load(args.checkpoint_file, map_location=args.device)
    policy = runner.get_inference_policy(device=args.device)

    command_term = env.unwrapped.command_manager.get_term("twist")
    robot = env.unwrapped.scene["robot"]
    try:
        sensor = env.unwrapped.scene["feet_ground_contact"]
    except (KeyError, TypeError):
        sensor = None

    obs, _ = env.reset()
    num_envs = env.num_envs
    cmd_tensor = torch.tensor(
        [commands[i % len(commands)] for i in range(num_envs)],
        device=env.device,
    )
    origin_xy = robot.data.root_link_pos_w[:, :2].clone()

    step_dt = env_cfg.decimation * env_cfg.sim.mujoco.timestep
    max_steps = int(round(args.duration / step_dt))
    tail_start = max_steps - int(round(5.0 / step_dt))
    records = []
    active = torch.ones(num_envs, dtype=torch.bool, device=env.device)
    episode_lengths = torch.zeros(num_envs, device=env.device)
    sum_vx = torch.zeros(num_envs, device=env.device)
    sum_vy = torch.zeros(num_envs, device=env.device)
    sum_wz = torch.zeros(num_envs, device=env.device)
    sum_radius = torch.zeros(num_envs, device=env.device)
    radius_tail_sum = torch.zeros(num_envs, device=env.device)
    radius_tail_count = torch.zeros(num_envs, device=env.device)
    max_radius_tail = torch.zeros(num_envs, device=env.device)
    last_radius = torch.zeros(num_envs, device=env.device)
    count = torch.zeros(num_envs, device=env.device)
    min_height = torch.full((num_envs,), float("inf"), device=env.device)
    start_y = None
    end_y = torch.zeros(num_envs, device=env.device)
    contact_counts = torch.zeros(num_envs, device=env.device)
    fell = torch.zeros(num_envs, dtype=torch.bool, device=env.device)

    for step in range(max_steps):
        ep_len_before = env.unwrapped.episode_length_buf.clone()
        command_term.vel_command_b[:, 0] = 0.0
        command_term.vel_command_b[:, 1] = 0.0
        command_term.vel_command_b[:, 2] = 0.0
        if args.command_axis == "wz":
            command_term.vel_command_b[:, 2] = cmd_tensor
        else:
            command_term.vel_command_b[:, 0] = cmd_tensor
        command_term.is_standing_env[:] = False
        actions = policy(obs)
        obs, _, dones, _ = env.step(actions)
        done = dones.bool()
        pos = robot.data.root_link_pos_w
        vel = robot.data.root_link_lin_vel_b
        ang = robot.data.root_link_ang_vel_b
        if start_y is None:
            start_y = pos[:, 1].clone()
        height = pos[:, 2]
        radius = torch.linalg.vector_norm(pos[:, :2] - origin_xy, dim=1)
        # A timeout step auto-resets the env, so its post-step position is the
        # new episode origin, not the end of the measured episode.
        valid = active & ~done
        if valid.any():
            sum_vx[valid] += vel[valid, 0]
            sum_vy[valid] += vel[valid, 1]
            sum_wz[valid] += ang[valid, 2]
            sum_radius[valid] += radius[valid]
            count[valid] += 1
            min_height[valid] = torch.minimum(min_height[valid], height[valid])
            end_y[valid] = pos[valid, 1]
            last_radius[valid] = radius[valid]
            if step >= tail_start:
                radius_tail_sum[valid] += radius[valid]
                radius_tail_count[valid] += 1
                max_radius_tail[valid] = torch.maximum(
                    max_radius_tail[valid], radius[valid]
                )
            if sensor is not None:
                found = sensor.data.found
                if found is not None and found.shape[0] == num_envs:
                    contact_counts[valid] += found[valid].sum(dim=-1)
        if done.any():
            episode_lengths[done] = ep_len_before[done].float()
            fell[done] = (height[done] < 0.08) | (episode_lengths[done] < max_steps - 1)
            active[done] = False
            origin_xy[done] = pos[done, :2]
        if not active.any():
            break

    for i in range(num_envs):
        n = int(count[i].item())
        tail_n = int(radius_tail_count[i].item())
        command_vx = float(cmd_tensor[i].item()) if args.command_axis == "vx" else 0.0
        command_wz = float(cmd_tensor[i].item()) if args.command_axis == "wz" else 0.0
        records.append({
            "env": i,
            "command_vx": command_vx,
            "command_wz": command_wz,
            "steps": n,
            "mean_vx": float(sum_vx[i].item() / n) if n else 0.0,
            "mean_vy": float(sum_vy[i].item() / n) if n else 0.0,
            "mean_wz": float(sum_wz[i].item() / n) if n else 0.0,
            "mean_radius": float(sum_radius[i].item() / n) if n else 0.0,
            "mean_radius_last_5s": (
                float(radius_tail_sum[i].item() / tail_n) if tail_n else 0.0
            ),
            "max_radius_last_5s": (
                float(max_radius_tail[i].item()) if tail_n else 0.0
            ),
            "final_radius": float(last_radius[i].item()) if n else 0.0,
            "min_height": float(min_height[i].item()) if n else 0.0,
            "y_drift": float((end_y[i] - start_y[i]).item()) if n and start_y is not None else 0.0,
            "fell": bool(fell[i].item()),
            "mean_contact_found": float(contact_counts[i].item() / n) if n else 0.0,
        })

    summary = {
        "task": args.task,
        "checkpoint": str(Path(args.checkpoint_file)),
        "commands": commands,
        "duration_s": args.duration,
        "records": records,
        "fell_count": sum(1 for r in records if r["fell"]),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    env.close()


if __name__ == "__main__":
    main()
