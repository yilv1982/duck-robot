# 前进行走任务

任务 ID：`Mjlab-Forward-Flat-MicroDuck-HD1910`。纯前进、平地、HD1910 BAM，不提供理想 PD 路径。

## 配置

| 项 | 值 |
|---|---|
| 执行器 | BAM M6，`1910_m6.json`，`kp_fw=5`，7.4–8.0 V |
| 速度命令 | `lin_vel_x=(0.05, 0.10)` m/s，`lin_vel_y=0`，`ang_vel_z=0` |
| 站立 | `rel_standing_envs=0.10` |
| 头/身命令 | 4D/6D 全零，保留观测槽 |
| 线性跟踪 std | 0.30（参考为 `sqrt(0.1)`） |
| 新增平面速度 L1 | `forward_planar_velocity_l1=-2.0` |
| 控制 | 50 Hz，`sim dt=0.005`，decimation 4 |
| 观测/动作 | actor 61D / critic 76D / action 14D |
| PPO | 与 HD1910 速度任务一致，`max_iterations=3000` |

## 为什么单独建任务

- 参考速度任务的 `rel_forward_envs=0.2` 会把 `lin_vel_x` 钳到至少 0.3 m/s，和 0.05–0.10 m/s 不兼容。
- 参考 `track_linear_velocity` 的 `std≈0.316` 在 0.1 m/s 下让站着不动的策略仍得约 0.90；前进任务改用 0.30，并加 `forward_planar_velocity_l1=-2.0` 给大速度误差非零梯度。只用 0.05 高斯会让 0.5 m/s 误差的奖励接近 0，实测策略会高速乱跳。
- 头/身命令课程会把零命令改写，因此删除 `head_pose_range`、`body_pose_range`、`standing_envs` 三个 curriculum。

## 高斯奖励形式

`track_linear_velocity` 用的是 Isaac Lab 系的高斯核 `r = exp(-‖e‖² / std²)`：`e` 是平面速度误差向量（本任务 y 向命令为 0，实际只剩 vx 误差起作用），`std` 是核宽，不是方差。速度任务默认 `std = sqrt(0.1) ≈ 0.316`（配置注释里的 “std²=0.1” 指 `std*std`），前进任务改成 0.30。

记号约定：本节的 `e` 一律指误差；自然常数不单独写成 `e`，指数统一用 `exp(·)`，避免 `2e/σ²` 后面紧跟 `e^{-…}` 时看起来像连写的 `ee`。

[计算] 形状性质：`e=0` 时 `r=1`；`e=std` 时 `r≈0.368`；`e=2·std` 时 0.018；`e=3·std` 时 1.2e-4。梯度 `dr/de = -(2e/std²)·exp(-e²/std²)`，峰值不在 0 而在 `e=std/√2`，峰值斜率 `0.858/std`（梯度是高斯乘线性因子 `e`：奇函数、双瓣、过零，本身不是高斯）。所以 std 决定的是“哪一段误差有学习信号”：

极值推导（令 `x=e/std`）：`r=exp(-x²)`，`dr/dx=-2x·exp(-x²)`；再对 `x` 求导得 `2(2x²-1)·exp(-x²)`，零点在 `x=1/√2`，代回得峰值 `√2/√2.718…≈0.858`，即 `0.858/std`。该点同时也是 `r` 的拐点（`r≈0.607`）。若把奖励写成标准高斯 `exp(-e²/(2s²))`，则 `s=std/√2`，而标准高斯的斜率最陡点正好在 `e=s`。

| 误差 e (m/s) | r, std=0.05 | r, std=0.30 | r, std=0.316 | dr/de, std=0.30 |
|---|---|---|---|---|
| 0.05 | 0.368 | 0.973 | 0.975 | -1.08 |
| 0.10 | 0.018 | 0.895 | 0.905 | -1.99 |
| 0.20 | 1.1e-7 | 0.641 | 0.670 | -2.85 |
| 0.50 | 3.7e-44 | 0.062 | 0.082 | -0.69 |

![高斯奖励核及其斜率](figures/gaussian-reward-slope.png)

图：σ=0.30 m/s 时的归一化核 `r(x)` 与斜率 `dr/dx`（左），以及斜率绝对值（右）。横轴 `x=e/std`，顶部另标对应的 ε；斜率峰在 `x=0.707`，值为 0.858。生成脚本 `scripts/plot_gaussian_reward.py`。

[推导] std=0.05 的梯度峰值只在 3.5 cm/s，误差超过约 0.2 m/s 后奖励和梯度都落到 1e-7 以下。v1 随机初始化策略的误差约 0.48 m/s，该处 r 和梯度实际上都是 0，等于没有跟踪信号；v1 337 轮停在 `error_vel_xy≈0.48`、`track_linear_velocity≈0.02`，与这个判断一致（[实测·仿真]，2026-11-18）。

[计算] 0.30 与参考 0.316 差别很小：0.1 m/s 误差处 0.895 vs 0.905。真正补远端梯度的是 `forward_planar_velocity_l1=-2.0`——L1 无界、梯度恒为 ±2.0，不会在远处饱和。两者分工：L1 把策略从大误差拉回，高斯负责命令附近的精度。高斯本身消除不了“站着也高分”：命令 0.1 时站立奖励 2×0.895−0.2≈1.59，满分 2.0，仍占约 80%。

“只用 0.05 高斯会让策略高速乱跳”是 v1 观察到的现象（[实测·仿真]），其机理（跟踪项无信号后由其他奖励主导）仍是[假设]。

## 启动（双 Spark）

先按[训练环境](training-environment.md)设置 `NODE2`、`MASTER`、`RANK0_HOST`、`WORKSPACE`、`BENCH` 和 `ENV_FILE`。

```bash
bash scripts/spark/launch_forward.sh
```

默认每机 2048 环境、3000 轮、端口 29701、rank0/rank1 seed 42/43。smoke：

```bash
NUM_ENVS=32 MAX_ITERS=5 RUN_NAME=forward_smoke PORT=29702 bash scripts/spark/launch_forward.sh
```

## 验收

9 个固定命令回合（0.05/0.075/0.10 m/s × 3 seed），20 s：

- 9/9 无跌倒；速度误差 ≤ max(0.02 m/s, 20%)。
- 横向 RMS <0.02 m/s，漂移 <0.05 m；航向漂移 <10°。
- 至少 8 对左右交替落脚，足高 ≥5 mm，滑移 RMS <0.03 m/s。
- 视频人工复核连续前进，不是原地抬脚/拖脚。

未通过前不导出 ONNX、不宣称可部署。

## 0.4 m/s 续训

- 任务：`Mjlab-Forward04-Flat-MicroDuck-HD1910`，固定 `lin_vel_x=(0.40,0.40)`，`rel_standing_envs=0.0`，其余奖励/终止/观测不变。
- warm start：`--agent.resume True --agent.load-run 2026-11-18_10-43-28_forward_v2 --agent.load-checkpoint model_1750.pt`；加载 actor/critic/optimizer/iteration，`max_iterations=2000` 是**额外**轮数。
- 双 Spark 4096 环境，端口 29705，run `forward04_v1`；启动后日志从 `Learning iteration 1755/3750` 开始，说明 checkpoint 已加载。
- 2085→2585 轮指标平台，2585 停止（未跑满 3750）。`model_2500.pt` 9×20 s CPU 固定 0.4 m/s 评估：9/9 无跌倒，实际前速 0.363–0.382 m/s（20% 容差内），平均侧速 0.004–0.010 m/s；速度/跌倒/侧速初检通过，视频/交替步态/航向漂移未验收，未导出 ONNX。
- 本地产物：`logs/forward04-v1/model_2500.pt`、`eval_04_2500_9.json`；0.4 m/s viser 播放器已启动在 8080。

## 0.8 m/s 续训

- 任务：`Mjlab-Forward08-Flat-MicroDuck-HD1910`，固定 `0.80 m/s`，`rel_standing_envs=0.0`，奖励/终止/观测不变。
- warm start：`--agent.resume True --agent.load-run 2026-11-18_12-43-27_forward04_v1 --agent.load-checkpoint model_2500.pt`，额外 2000 轮；日志从 2500 附近开始。
- 双 Spark 4096 环境，port 29706，run `forward08_v1`；在 3564/4500 停止。`model_3500.pt` 9×20 s CPU 固定 0.8 m/s 评估：9/9 无跌倒，实际前速 0.669–0.690 m/s（20% 容差内，约低 15%），平均侧速 0.012–0.029 m/s；侧向 RMS/视频/交替步态/航向漂移未验收，未导出 ONNX。
- 本地产物：`logs/forward08-v1/model_3500.pt`、`eval_08_3500_9.json`；0.8 m/s viser 播放器已启动在 8080。

## 原地转圈续训

- 任务：`Mjlab-TurnInPlace-Flat-MicroDuck-HD1910`，从 `forward08_v1/model_3500.pt` warm start。
- 训练课程：前 800 轮把 `lin_vel_x` 从 0.8 线性降到 0，把 `ang_vel_z` 从 0 升到 0.5 rad/s，同时把逐环境原点死区从 20 m 收到 0.10 m；之后固定 `0/0/0.5`。
- 原点使用**每个环境自己的 episode 起点**，而不是世界原点；`turn_origin_radius` 仅在超出 0.10 m 后给 -4 权重惩罚。
- 双 Spark 4096 环境，port 29712，run `turn_v6`；checkpoint 已复制到 spark2 同路径。
- 训练在 5250 后停止，选择 `model_4500.pt`（后续 checkpoint 偏航变慢）。2026-11-19 固定 `ang_vel_z=0.5` 的 9×20 s 评估：9/9 无跌倒，平均偏航 0.389–0.522 rad/s，最后 5 s 平均半径 0.019–0.039 m、最大 0.036–0.074 m，final radius 0.019–0.056 m；平均 |vx|/|vy| ≤0.016 m/s。半径满足 10 cm，偏航最低一档略低于 0.4 rad/s；视频/交替步态未验收，未导出 ONNX。

## 直接跳变 ablation

为了判断课程是不是必需，新增 `Mjlab-TurnJump-Flat-MicroDuck-HD1910`：同 warm start、同最终 `0/0.5` 命令、同 `turn_origin_radius=0.1` 奖励，但**从第 0 步就使用最终命令，没有课程**。

- 训练：`turn_jump_v1`，从 `forward08_v1/model_3500.pt` resume，额外 1000 轮，4096 env。
- 结果 `model_4499.pt`：9/9 无跌倒；平均偏航 **0.0005–0.3635 rad/s**（均值约 0.29），有一个环境几乎不转；最后 5 s 半径 0.003–0.058 m、最大 0.092 m。
- 课程版 `turn_v6/model_4500.pt`：9/9 无跌倒；偏航 **0.389–0.522 rad/s**；半径 0.019–0.039 m 均值、0.036–0.074 m 最大。

结论：直接跳变**能训出稳定慢速转圈**，但 0.5 rad/s 的偏航跟踪明显更差。课程的主要作用是把偏航从“能转”推到“接近 0.5 rad/s”，并减少个别环境不转的情况；早期跳变的崩溃主要是世界原点半径 bug，不应归因于“跳变”本身。

## 网页实时播放器（viser）

`scripts/spark_play.py` 在 Spark 上注册 replica 任务后调用参考 `mjlab.scripts.play` 的 viser 后端。当前容器 `forward-viewer` 在 spark1 运行，访问：

- 管理网：rank 0 管理网的 `8080` 端口
- 直接网：rank 0 互联网络的 `8080` 端口

页面内提供实时 3D 渲染、Play/Pause、Reset、速度命令 GUI，以及 **Checkpoints** 标签页；当前容器加载原地转圈的 `turn_v6/model_4500.pt`，可切换同 run 的 checkpoint，无需重启容器。

启动命令（spark1，NGC 容器、host network）：

```bash
docker rm -f forward-viewer 2>/dev/null || true
docker run -d --name forward-viewer --gpus all --network host --ipc host \
  --device /dev/infiniband --ulimit memlock=-1 --ulimit stack=67108864 \
  --pull never --env-file ${HOME}/dspark/train-gx10/env.sh \
  --env PYTHONPATH=/work/project/replica-duck-training/src \
  -v ${HOME}/dspark/duck-benchmark-20261106:/bench:ro \
  -v ${HOME}/dspark/replica-forward-20261118:/work \
  --workdir /work/project --entrypoint /bench/venv/bin/python \
  nvcr.io/nvidia/pytorch:25.10-py3 \
  /work/project/replica-duck-training/scripts/spark_play.py \
  Mjlab-TurnInPlace-Flat-MicroDuck-HD1910 \
  --checkpoint-file /work/project/logs/rsl_rl/microduck_hd1910_forward/2026-11-19_03-20-22_turn_v6/model_4500.pt \
  --viewer viser --num-envs 1 --device cuda:0
```

`spark_play.py` 只在 viewer 侧把零宽命令范围临时放宽到 0.1，避免 mjlab 1.3.0 的 viser slider 校验报错；训练配置不变。

## 当前状态（2026-11-18）

- 64 环境 5 轮 smoke 通过，无 NaN，model_4 保存。
- 1024 环境 150 轮完成，末轮 mean reward 2.68、episode length 58.98、`track_linear_velocity` 0.0007、`air_time` 0.107，仍未学会前进。
- 4096 环境 3000 轮 v1 于 18:32 启动，337 轮后停止：`error_vel_xy` 约 0.48 m/s、`track_linear_velocity` 约 0.02；0.05 高斯在大误差处无梯度。
- 改为 `std=0.30` 并新增 `forward_planar_velocity_l1=-2.0`，18:42 启动 v2；1809/3000 停止，1000→1800 轮指标平台。
- `model_1750.pt` 固定命令 9×20 s：9/9 无跌倒，实际前速 0.05 档约 0.037–0.051、0.075 档约 0.047–0.059、0.10 档约 0.062–0.082 m/s；0.075/0.10 档低于命令，未通过速度验收。另渲染 0.05 m/s、单环境 10 s 视频（mean vx 0.0496、无跌倒）：`logs/forward-v2/forward_005ms_10s.mp4`；未导出 ONNX。
