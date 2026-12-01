# replica-duck-training

`duck-robot` 内的参考训练系统工作副本：把参考项目
[`references/microduck-replica/software/training`](../references/microduck-replica/software/training/)
复制到可写目录，保留其 PPO 配方、BAM 执行器、奖励、终止条件、观测布局和任务注册，
并增加一个纯前进的平地行走任务。

> 这不是主训练仓 `duck-robot-training`，也不驱动实物。参考库保持只读；本目录是注明了来源和差异的工作副本。
> 本目录没有训练日志、checkpoint 或 ONNX；不表示已经训练出可用步态。

## 快照与一致性

| 项目 | 值 |
|---|---|
| 参考路径 | [`references/microduck-replica/software/training`](../references/microduck-replica/software/training/) |
| 参考 git HEAD | `21e4aca0f426e2dd09e03e4abbd27ce441c63ba4` |
| 复制日期 | 2026-11-18 |
| 上游导入 | `fanhao375/microduck_rl@d9e1926c5220a0eb79fa5aab9df7b336f8e9a226` |
| Pollen 基线 | `pollen-robotics/microduck_rl@d424a0c899f6b33cbd3daeb279913134349c0b63` |
| Python 包名 | `mjlab_microduck`（保留，便于与参考配置逐项对照） |
| 任务 ID | 参考的 35 个 ID 原样保留；新增 1 个前进行走任务 |

共享版本的源码级审计结果：**227 个文件逐字节相同，29 个有意差异，0 个非预期差异**。
完整差异表和原因见 [SOURCE.md](SOURCE.md)，逐组件对照见 [docs/parity.md](docs/parity.md)。
审计命令：

```bash
python scripts/audit_parity.py
```

## 快速开始

需要 Linux CUDA 机器，或已配置 GPU 的 WSL2；需要 Git 和 [uv](https://docs.astral.sh/uv/)。
Windows 原生环境没有 mjlab/MuJoCo Warp 运行时，只适合阅读和静态审计。

首次检出后，在本目录从仓内参考快照生成本机锁文件，再执行冻结安装。

```bash
python - <<'PY'
from pathlib import Path
source = Path('../references/microduck-replica/software/training/uv.lock').read_bytes()
original = b'name = "mjlab-microduck"'
assert source.count(original) == 1
Path('uv.lock').write_bytes(source.replace(original, b'name = "replica-duck-training"'))
PY
```

```bash
uv sync --frozen --python 3.12
uv run --frozen list-envs

# 64 环境 x 5 轮，只验证加载、步进、保存链路
uv run --frozen train Mjlab-Velocity-Flat-MicroDuck-HD1910 \
  --env.scene.num-envs 64 --agent.max_iterations 5 \
  --agent.logger tensorboard --agent.run-name hd1910_m6_smoke
```

日志默认写到 `logs/rsl_rl/microduck_hd1910_velocity/`，不随源码提交。

## 训练硬件环境（双机 DGX Spark）

双机各使用一块 GB10，以 static torchrun 和四条 RoCE 链路训练。硬件与启动参数见[训练环境](docs/training-environment.md)，前进任务的配置和结果见[训练记录](docs/forward-training.md)。

## 任务入口

| 任务 ID | 执行器 | 说明 |
|---|---|---|
| `Mjlab-Velocity-Flat-MicroDuck-HD1910` | BAM M6 | 当前主线：HD1910 参数 + 本地 Microduck 几何 |
| `Mjlab-Velocity-Rough-MicroDuck-HD1910` | BAM M6 | 同上，粗糙地形 |
| `Mjlab-Forward-Flat-MicroDuck-HD1910` | BAM M6 | 新增纯前进任务：0.05–0.10 m/s，零横向/偏航 |
| `Mjlab-Forward04-Flat-MicroDuck-HD1910` | BAM M6 | 固定 0.40 m/s，从 0.05–0.10 策略 warm-start 续训 |
| `Mjlab-Forward08-Flat-MicroDuck-HD1910` | BAM M6 | 固定 0.80 m/s，从 0.40 m/s 策略 warm-start 续训 |
| `Mjlab-TurnInPlace-Flat-MicroDuck-HD1910` | BAM M6 | 原地转圈：0→0.5 rad/s，逐环境原点 10 cm 半径 |
| `Mjlab-TurnJump-Flat-MicroDuck-HD1910` | BAM M6 | 消融：直接跳变到最终转圈命令，无课程，不用于交付 |
| `Mjlab-Velocity-Flat-MicroDuck` | BAM M6 | 参考的 XL330 原版速度任务 |
| `Mjlab-Velocity-Rough-MicroDuck` | BAM M6 | 参考的 XL330 原版速度任务 |

其余 15 个 `-Backlash-` 变体和 16 个技巧/roller 任务按参考原样注册，ID 未改。
完整列表以 `uv run --frozen list-envs` 为准。

### 前进行走任务

`Mjlab-Forward-Flat-MicroDuck-HD1910` 在 HD1910 BAM 速度任务上只覆盖：

- `lin_vel_x=(0.05, 0.10)` m/s，`lin_vel_y=0`，`ang_vel_z=0`；
- 10% 环境零命令站立；头/身命令全零，保留 4D/6D 观测槽；
- `track_linear_velocity.std=0.30`；新增 `forward_planar_velocity_l1=-2.0`，为高速误差提供非零梯度；
- `max_iterations=3000`，其余 PPO、奖励、终止、61D/76D 观测和 14D 动作不变。

合同测试见 `tests/test_forward_cfg.py`。本轮只使用 BAM，不提供理想 PD 路径。

`Mjlab-Forward04-Flat-MicroDuck-HD1910` 是固定 0.40 m/s 的续训任务：命令 `lin_vel_x=(0.4,0.4)`，`rel_standing_envs=0`，其余奖励/终止/观测不变；用 `--agent.resume` 从 `forward_v2/model_1750.pt` 加载 actor/critic/optimizer/iteration，`max_iterations=2000` 表示为**额外** 2000 轮。实际在 2585 轮提前停止；`model_2500.pt` 固定 0.4 m/s 9×20 s 评估 9/9 无跌倒、实际前速 0.363–0.382 m/s，速度初检通过。

`Mjlab-Forward08-Flat-MicroDuck-HD1910` 继续把命令固定为 `0.80 m/s`，从 `forward04_v1/model_2500.pt` resume；同样 `max_iterations=2000` 为额外轮数，其他契约不变。实际在 3564 轮停止；`model_3500.pt` 固定 0.8 m/s 9×20 s 评估 9/9 无跌倒、实际前速 0.669–0.690 m/s，20% 容差内但约低 15%。

`Mjlab-TurnInPlace-Flat-MicroDuck-HD1910` 从 0.8 m/s 策略 warm start：训练前 800 轮把 `lin_vel_x` 从 0.8 降到 0，把 `ang_vel_z` 从 0 升到 0.5 rad/s，同时把逐环境原点死区从 20 m 收到 0.10 m；之后固定原地转圈。选 `model_4500.pt`：9/9 无跌倒，偏航 0.389–0.522 rad/s，最后 5 s 平均半径 0.019–0.039 m、最大 0.036–0.074 m；半径满足 10 cm，偏航最低一档略低于 0.4 rad/s。

直接跳变消融 `turn_jump_v1/model_4499.pt`：9/9 无跌倒，但偏航只有 0.0005–0.3635 rad/s（均值约 0.29），半径 0.003–0.058 m；说明直接跳变能训出稳定慢速转圈，课程主要提升偏航速度与一致性。

## 执行器

### BAM（默认，参考原样）

| 参数 | HD1910 | 原版 XL330 |
|---|---|---|
| 模型 | LuwuDynamics `1910_m6.json` | BAM 内置 `xl330/m6` |
| `kp_fw` | 5.0 | 200.0 |
| `vin_range` | 7.4–8.0 V | 6.5–8.2 V |
| `vin_min` | 7.0 V | 6.0 V |
| 负载压降增益 | 0.0–0.2 | 0.0–0.2 |
| 指令延迟 | 3–6 步 | 3–6 步 |

BAM 是电压级模型：固件 P 环 → PWM → 电压 → 电流 → 力矩，并叠加库仑、Stribeck、
负载相关和二次摩擦项。默认训练、奖励、DR 和导出路径都以它为准。

## 观测与动作契约

- 控制频率 50 Hz：`sim dt 0.005 s x decimation 4 = 0.02 s`。
- 动作：14 维关节位置目标，`JointPositionActionCfg(scale=1.0)`。
- actor 观测 61 维；critic 76 维（多 `base_lin_vel` 和足端特权项）。
- 关节顺序：左腿 5、颈/头 4、右腿 5；指令块顺序固定为 `[twist(3), head_pose(4), body_pose(6)]`。

| actor 顺序 | 维度 |
|---|---|
| `base_ang_vel` | 3 |
| `projected_gravity` | 3 |
| `joint_pos` | 14 |
| `joint_vel` | 14 |
| `actions` | 14 |
| `command`（twist） | 3 |
| `head_command` | 4 |
| `body_command` | 6 |
| **合计** | **61** |

critic 在此基础上增加 `base_lin_vel`(3)、`foot_height`(2)、`foot_air_time`(2)、
`foot_contact`(2)、`foot_contact_forces`(6)，共 76 维。完整体检见
[docs/parity.md](docs/parity.md)。

## PPO 超参

| 项 | 值 |
|---|---|
| 网络 | actor/critic `(512, 256, 128)`，ELU |
| 观测归一化 | actor/critic 均开启 |
| 分布 | Gaussian，`init_std=1.0`，scalar |
| `num_steps_per_env` | 24 |
| `num_learning_epochs` / `num_mini_batches` | 5 / 4 |
| `learning_rate` / `schedule` | 1e-3 / adaptive |
| `desired_kl` | 0.01 |
| `gamma` / `lam` | 0.99 / 0.95 |
| `clip_param` / `entropy_coef` | 0.2 / 0.01 |
| `value_loss_coef` / `max_grad_norm` | 1.0 / 1.0 |
| `save_interval` / `max_iterations` | 250 / 50000 |
| 对称损失 | 关闭（`ENABLE_SYMMETRY = False`） |

## 奖励与终止（速度任务）

奖励项和权重按参考逐项保留：`track_linear_velocity 2.0`、`track_angular_velocity 2.0`、
`upright 2.0`、`pose 1.0`、`air_time 3.0`、`head_pose_tracking 2.0`、
`body_ang_vel -0.05`、`angular_momentum -0.02`、`dof_pos_limits -1.0`、
`action_rate_l2 -0.1`（课程升到 -1.0）、`foot_clearance -2.0`、
`foot_swing_height -0.25`、`foot_slip -0.1`、`self_collisions -1.0`；
`body_pose_tracking` 与 `head_pose_bias` 初始权重 0，由课程启用。前进任务另加 `forward_planar_velocity_l1=-2.0`，并把 `track_linear_velocity.std` 设为 0.30。

终止项保留 `time_out`、`fell_over`（70°）、`out_of_terrain_bounds` 和 `nan_state`。
`nan_state` 同时检查 `feet_ground_contact` 传感器，避免 NaN 进入观测缓冲。

## 验证

本机（Windows，无 mjlab/CUDA）静态检查已完成：

- `python -m compileall` 通过；
- `uv lock --check` 通过，`pyproject.toml` / `uv.lock` 项目名一致；
- `uv build --wheel` 成功，wheel 名为 `replica_duck_training-0.1.0`，包内模块仍为 `mjlab_microduck`；
- 源码级审计 `227 identical / 29 intentional / 0 unexpected`。

双 Spark 上已执行 64 环境 5 轮 smoke、1024 环境 150 轮检查，以及 4096 环境前进训练；v2 在 1809/3000 停止，`model_1750.pt` 固定命令评估 9/9 无跌倒，但 0.075/0.10 m/s 档实际速度低于命令，速度验收未通过。产物在本地 [`logs/forward-v2/`](logs/forward-v2/)（git 忽略），0.05 m/s 单环境 10 s 视频见 [`forward_005ms_10s.mp4`](logs/forward-v2/forward_005ms_10s.mp4)，未导出 ONNX。

实时网页播放器：rank 0 管理网的 `8080` 端口（Spark1，viser），当前加载原地转圈的 `turn_v6/model_4500.pt`，Checkpoints 标签可切换同 run 的 checkpoint；启动/限制见 [前进训练说明](docs/forward-training.md#网页实时播放器viser)。

训练环境内应运行：

```bash
uv run --frozen --with pytest python -m pytest -q \
  tests/test_replica_contract.py tests/test_forward_cfg.py tests/test_hd1910_cfg.py \
  tests/test_hd1910_rollout.py tests/test_nan_guard.py \
  tests/test_obs_nan_guard.py tests/test_hf_source_snapshot.py
```

其中 `test_hd1910_rollout.py` 需要 CUDA；`test_replica_contract.py` 锁定 PPO、BAM、
奖励、终止、观测维度和任务注册。未在本机执行训练或 rollout，因此不宣称训练链路已在本机通过。

## 目录

| 路径 | 用途 |
|---|---|
| `src/mjlab_microduck/tasks/` | 任务配置与 MDP；`microduck_velocity_env_cfg.py` 是主配方 |
| `src/mjlab_microduck/robot/` | MJCF、HOME、BAM 与 HD1910 参数 |
| `src/mjlab_microduck/actuator/` | BAM 摩擦 DR、飞特目标历史 |
| `tests/test_replica_contract.py` | 本副本新增的合同测试 |
| `scripts/audit_parity.py` | 与参考树的源码级一致性审计 |
| `docs/parity.md` | 逐组件对照和已知差异 |
| `SOURCE.md` | 来源、许可和变更清单 |

## 边界与许可

- 只做仿真学习，不连接、不驱动实物，不把训练结果写成实机验收。
- 参考库 `references/microduck-replica/` 未被修改；本目录是工作副本。
- 代码与配置沿用 Apache-2.0；3D 模型/网格沿用上游 CC BY-NC-SA 声明，不因复制改为 Apache-2.0。
- 参数来源：LuwuDynamics `1910_m6.json`、Pollen Robotics `microduck_rl`、Rhoban BAM。
  详见 [UPSTREAM.md](UPSTREAM.md)、[NOTICE.md](NOTICE.md) 和 [SOURCE.md](SOURCE.md)。
