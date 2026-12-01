# 参考训练系统逐组件对照

本文件把本副本与参考树 `references/microduck-replica/software/training/` 的关键配置逐项列出，
用于人工复核和后续更新。默认以参考的 HD1910 速度任务为准；前进行走是本副本新增的任务。

## 0. 快照与审计

- 参考 git HEAD：`21e4aca0f426e2dd09e03e4abbd27ce441c63ba4`。
- 复制日期：2026-11-18。
- 文件级审计：`python scripts/audit_parity.py`；共享版本中 227 个参考文件逐字节相同。
- 允许差异：见 [SOURCE.md](../SOURCE.md) 和 `configs/parity-exceptions.json`。

## 1. PPO

参考实现：[`microduck_velocity_env_cfg.py`](../src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py)
第 912–948 行（`MicroduckRlCfg`）。

| 项 | 值 |
|---|---|
| actor / critic | `(512, 256, 128)`，`elu` |
| 观测归一化 | 两边都 `obs_normalization=True` |
| 动作分布 | `GaussianDistribution`，`init_std=1.0`，`std_type="scalar"` |
| `num_steps_per_env` | 24 |
| `num_learning_epochs` / `num_mini_batches` | 5 / 4 |
| `learning_rate` / `schedule` | `1.0e-3` / `adaptive` |
| `desired_kl` | 0.01 |
| `gamma` / `lam` | 0.99 / 0.95 |
| `clip_param` | 0.2 |
| `entropy_coef` | 0.01 |
| `value_loss_coef` / `use_clipped_value_loss` | 1.0 / True |
| `max_grad_norm` | 1.0 |
| `save_interval` / `max_iterations` | 250 / 50000 |
| 对称损失 | `ENABLE_SYMMETRY=False`，`symmetry_cfg=None` |
| 日志 | HD1910：`experiment_name="microduck_hd1910_velocity"`，`logger="tensorboard"` |

## 2. 观测与动作

- 控制频率 50 Hz：`decimation=4`，`sim.mujoco.timestep=0.005`，合计 0.02 s。
- 动作：`JointPositionActionCfg`，`scale=1.0`，14 维。
- actor 61 维，critic 76 维；关节顺序左腿 5、颈/头 4、右腿 5。
- 加速度计替代：`USE_PROJECTED_GRAVITY=True`，使用 `projected_gravity`。

actor 顺序（`microduck_velocity_env_cfg.py` 第 680–700 行附近）：

| # | term | 维度 | 说明 |
|---|---|---|---|
| 1 | `base_ang_vel` | 3 | 噪声 ±0.03，延迟 0–1 步，64 步更新周期 |
| 2 | `projected_gravity` | 3 | 噪声 ±0.01，延迟 0–1 步 |
| 3 | `joint_pos` | 14 | 噪声 ±0.001；actor 读编码器偏置 |
| 4 | `joint_vel` | 14 | 噪声 ±0.25；固定 1 控制步延迟 |
| 5 | `actions` | 14 | 上一步动作 |
| 6 | `command` | 3 | twist：`vx, vy, wz` |
| 7 | `head_command` | 4 | `neck_pitch, head_pitch, head_yaw, head_roll` |
| 8 | `body_command` | 6 | `x, y, z, roll, pitch, yaw` |
| | **合计** | **61** | |

critic 在 actor 基础上增加：`base_lin_vel`(3)、`foot_height`(2)、`foot_air_time`(2)、
`foot_contact`(2)、`foot_contact_forces`(6)，共 76 维。

注意：`body_command` 在速度任务里权重为 0，但观测槽保留并采样小范围，避免输入神经元成为死权重。

## 3. 奖励（速度任务）

参考实现：`microduck_velocity_env_cfg.py` 第 280–350、710–730 行；
自定义函数在 `tasks/mdp.py`（本副本未改）。

| term | 权重 | 关键参数 |
|---|---|---|
| `track_linear_velocity` | 2.0 | `std=sqrt(0.1)` |
| `track_angular_velocity` | 2.0 | `std=sqrt(0.5)` |
| `upright` | 2.0 | `std=sqrt(0.05)` |
| `pose` | 1.0 | 站立/行走 std 表；只对腿关节；`walking_threshold=0.01` |
| `body_ang_vel` | -0.05 | `trunk_base` |
| `angular_momentum` | -0.02 | `root_angmom` |
| `dof_pos_limits` | -1.0 | 基础模板 |
| `action_rate_l2` | -0.1 → -1.0 | 课程在 500/750/1000/1250/1500 iter 升档 |
| `air_time` | 3.0 | 0.125–0.300 s，`command_threshold=0.01` |
| `foot_clearance` | -2.0 | `target_height=0.02` |
| `foot_swing_height` | -0.25 | `target_height=0.02` |
| `foot_slip` | -0.1 | 故意较弱；`command_threshold=0.01` |
| `self_collisions` | -1.0 | `self_collision` 传感器 |
| `head_pose_tracking` | 2.0 | `std=0.5`，4 关节高斯均值 |
| `body_pose_tracking` | 0.0 | `nominal_height=0.095`，`xy_std=0.05`，`z_std=0.02`，`angle_std=15°` |
| `head_pose_bias` | 0.0 → 3.0 | L1 on 1 s EMA；600 iter 起 1.0，1000 起 2.0，1500 起 3.0 |

`soft_landing` 在速度任务中被移除。奖励权重有正负号约定：mjlab 基础代价函数返回 ≥0，
因此权重为负；microduck 自定义函数若自带负号，权重必须为正。

## 4. 终止条件

| term | 条件 | time_out |
|---|---|---|
| `time_out` | 回合时限 | True |
| `fell_over` | `bad_orientation`，`limit_angle=70°` | False |
| `out_of_terrain_bounds` | 基础模板；平地不触发 | True |
| `nan_state` | `robot_state_is_nan`，同时检查 `feet_ground_contact` | False |

`nan_state` 是为了在 NaN 进入观测缓冲前重置环境；它只检查关节/根状态和足端接触，
critic 的足端观测另有 `_safe` 版本（`foot_contact_forces_safe`、`foot_height_safe`、
`foot_air_time_safe`）。

## 5. BAM 执行器

参考实现：`robot/microduck_constants.py` 第 120–131 行；HD1910 覆盖在
`tasks/microduck_hd1910_env_cfg.py` 第 20–42 行。

| 参数 | HD1910 | 原版 XL330 |
|---|---|---|
| 模型 | `1910_m6.json`（LuwuDynamics） | `bam` 内置 `xl330/m6` |
| `kp_fw` | 5.0 | 200.0 |
| `vin_range` | (7.4, 8.0) | (6.5, 8.2) |
| `vin_drop_gain_range` | (0.0, 0.2) | (0.0, 0.2) |
| `vin_min` | 7.0 | 6.0 |
| `delay_min_lag` / `delay_max_lag` | 3 / 6 | 3 / 6 |
| 目标正则 | `^(?!passive_).*` | `^(?!passive_).*` |

两类 BAM 都走 `FrictionDRBamActuator`（每个环境一个 `friction_scale`，只缩放与速度无关的
摩擦预算）和 `expand_bam_friction_fields` 启动事件。HD1910 额外用 `FeetechBamActuator`
初始化/重置 `q_target_smooth`，修复固定 BAM 版本只在读辨识日志时创建该状态的问题。

## 6. 前进行走任务（本副本新增）

| 项 | 值 |
|---|---|
| 任务 ID | `Mjlab-Forward-Flat-MicroDuck-HD1910` |
| 执行器 | HD1910 BAM M6（不提供 PD 路径） |
| 速度范围 | `lin_vel_x=(0.05, 0.10)` m/s，横向/偏航为 0 |
| 站立比例 | `rel_standing_envs=0.10` |
| 头部/身体命令 | 全零，保留 4D/6D 观测槽 |
| 线性跟踪 std | 0.30（参考为 `sqrt(0.1)`） |
| 新增平面速度 L1 | `forward_planar_velocity_l1=-2.0`，给大速度误差非零梯度 |
| PPO | 与 HD1910 速度任务一致，`max_iterations=3000` |

`Mjlab-Forward04-Flat-MicroDuck-HD1910` 是同一配方的 0.40 m/s 续训变体：`lin_vel_x=(0.4,0.4)`、`rel_standing_envs=0`，奖励/终止/观测不变；用 `--agent.resume` 从 0.05–0.10 策略 warm start，`max_iterations=2000` 为额外轮数。

前向桶 `rel_forward_envs` 显式置 0，避免基类把前进命令钳到至少 0.3 m/s；头部/身体命令
curriculum 被删除，防止训练中把零命令改写。除上述覆盖外，机器人、BAM、奖励、终止、
61D/76D 观测和 14D 动作均沿用 HD1910 速度任务。

## 7. 指令、课程与域随机化

- twist 重采样 `(3.0, 8.0)` s；`rel_standing_envs=0.02`、`rel_heading_envs=0.0`、
  `rel_turn_in_place_envs=0.15`。
- 固定范围：`lin_vel_x=(-0.4, 0.4)`、`lin_vel_y=(-0.3, 0.3)`、`ang_vel_z=(-1.0, 1.0)`。
- head pose 重采样 `(2.0, 5.0)` s，初始范围 `(-0.05,0.05)`、`(-0.05,0.05)`、
  `(-0.07,0.07)`、`(-0.015,0.015)`，课程在 500/1000/1500/2000 iter 扩到
  `±1.10/±1.10/±1.40/±0.31`。
- body pose 重采样 `(2.0, 5.0)` s，速度任务保持小范围；站立任务会覆盖。
- 站立 env 课程：0.02 → 0.05 → 0.10 → 0.15 → 0.20 → 0.25（500/750/1000/1500/2000 iter）。
- 躯干 CoM：±3 mm → ±15 mm；头部 CoM：±3 mm → ±10 mm。
- 质量/惯量：启动时 ±5%；关节 armature：每回合 ±10%；关节摩擦：0.9–1.1。
- 脚底摩擦：0.7–1.3；推力：每 3–6 s，速度 ±0.3 m/s。
- IMU 安装误差：±6°（零中心随机轴）；编码器偏置：±0.015 rad，actor 可见，critic 不可见。
- 动作平滑课程：`-0.1 → -1.0`，在 1500 iter 完成。

## 8. 与参考的已知差异

1. 项目名 `replica-duck-training`，Python 包名仍是 `mjlab_microduck`。
2. 新增 `Mjlab-Forward-Flat-MicroDuck-HD1910` 前进行走任务；参考任务 ID 全部保留。
3. 新增 `tests/test_replica_contract.py`、`scripts/audit_parity.py`、本文件和 `SOURCE.md`。
4. 参考的 `AGENTS.md`/`CLAUDE.md` 原文移到 `docs/reference/`，本目录使用新的工作规则。
5. 没有复制参考的 `logs/`、`.pytest_cache/`、`__pycache__/`；参考的本地 checkpoint 不在副本中。
除上述差异外，训练逻辑、奖励、终止、观测、BAM、MJCF、STL 和依赖锁文件均按参考保留。

## 9. 复核命令

```bash
python scripts/audit_parity.py --show-all

# 训练环境内
uv run --frozen --with pytest python -m pytest -q \
  tests/test_replica_contract.py tests/test_forward_cfg.py tests/test_hd1910_cfg.py \
  tests/test_hd1910_rollout.py tests/test_nan_guard.py \
  tests/test_obs_nan_guard.py tests/test_hf_source_snapshot.py
```
