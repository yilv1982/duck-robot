# 前进行走策略训练任务

- 日期：2026-11-18
- 状态：smoke/1024/主训练完成；1750 checkpoint 已评估，速度验收未通过
- 用户指示：训练一个往前行走的动作；去掉理想 PD，直接使用 BAM 模型。

## ① 策略需求

- 平地、纯前进、HD1910 BAM，速度 0.05–0.10 m/s，横向/偏航为 0。
- 10% 零命令站立；头部/身体命令保持零，但保留 61D 观测槽。
- 不提供理想 PD 路径，不做 BAM-vs-PD 对照。

## ② 任务与验收

- 任务：`Mjlab-Forward-Flat-MicroDuck-HD1910`。
- 观测 61D actor / 76D critic，动作 14D，控制 50 Hz。
- 验收：9/9 回合无跌倒；速度误差 ≤ max(0.02 m/s, 20%)；横向 RMS <0.02 m/s、漂移 <0.05 m；航向漂移 <10°；至少 8 对交替落脚、足高 ≥5 mm、滑移 RMS <0.03 m/s；视频复核通过。

## ③ 训练环境

- 双 DGX Spark：`spark1` rank0，`spark2` rank1；GB10、121 GiB、`pytorch:25.10-py3`。
- 复用 `/bench/venv`（mjlab 1.3.0、BAM 1.0.1、mujoco 3.10.0、warp 1.12.0）和 `train-gx10/env.sh`。
- 独立工作区 `${HOME}/dspark/replica-forward-20261118/`；不覆盖 `duck-training-formal-20261106`。

## ④ 训练方案

- BAM，4096 全局环境（2048/机），3000 轮，rollout 24，save 250，tensorboard。
- rank0/rank1 seed 42/43；static torchrun，master `${MASTER}:29701`。
- 先 64 环境 5 轮 smoke，再 1024 环境 150 轮规模检查，最后 4096 环境 3000 轮。

## ⑤ 执行与 ⑥ 评估

- 2026-11-18 已完成 64 环境 5 轮 smoke：61D/76D/14D、16 项奖励、4 项终止正常，无 NaN，model_4 保存。
- 1024 环境 150 轮完成：末轮 mean reward 2.68、episode length 58.98、`track_linear_velocity` 0.0007、`air_time` 0.107，仍未学会前进；不能作为策略验收。
- 4096 环境/3000 轮 v1 于 18:32 启动，337 轮后停止：`error_vel_xy` 约 0.48 m/s、`track_linear_velocity` 约 0.02；0.05 高斯在大误差处无梯度。
- 改为 `track_linear_velocity.std=0.30` 并新增 `forward_planar_velocity_l1=-2.0`，18:42 启动 v2；1809/3000 停止，1000→1800 轮指标平台（track 约 1.6、L1 约 -0.22、error_vel_xy 约 0.28），不再烧预算。
- `model_1750.pt` CPU 固定命令 9×20 s 评估：9/9 无跌倒、最低高度约 0.114 m；实际前速 0.05 档 0.0365/0.0506/0.0503，0.075 档 0.0472/0.0587/0.0548，0.10 档 0.0781/0.0821/0.0618 m/s；0.075/0.10 档不达标，另渲染 0.05 m/s、单环境 10 s 视频：mean vx 0.0496 m/s、无跌倒，视频在 `replica-duck-training/logs/forward-v2/forward_005ms_10s.mp4`；仍只有单环境/单速度，未做交替步态量化，未导出 ONNX。
- `duck-evaluation-lab-*` 停止后已不存在（原为 --rm，不能 docker start），需由原工作台重新拉起；训练容器已退出。
- 2026-11-18 对 v2 `model_500.pt` 做 CPU 固定命令评估：9/9 无跌倒，实际速度 0.05 档约 0.026–0.049、0.075 档约 0.027–0.048、0.10 档约 0.040–0.081 m/s，仍低于命令；未验收。
- 训练后固定命令评估、视频和指标；未通过不导出。

## 0.4 m/s 续训（2026-11-18）

- 任务：`Mjlab-Forward04-Flat-MicroDuck-HD1910`，固定 `0.40 m/s`，`rel_standing_envs=0`，其余奖励/终止/观测不变。
- 初始化：从 `forward_v2/model_1750.pt` warm start，`--agent.resume True` 加载 actor/critic/optimizer/iteration；`max_iterations=2000` 为额外 2000 轮，日志应从 1755 开始。
- 环境：双 Spark，4096 全局环境，port 29705，run `forward04_v1`；checkpoint 已复制到 spark2 同路径，避免 rank1 找不到文件。
- 2085→2585 轮指标平台，2585 停止（未跑满 3750）。`model_2500.pt` 9 回合×20 s 评估：9/9 无跌倒，实际前速 0.363–0.382 m/s（20% 容差内），平均侧速 0.004–0.010 m/s；速度/跌倒/侧速初检通过，视频/交替步态/航向漂移未验收，未导出 ONNX。

## 0.8 m/s 续训（2026-11-18）

- 任务：`Mjlab-Forward08-Flat-MicroDuck-HD1910`，固定 `0.80 m/s`，`rel_standing_envs=0`，奖励/终止/观测不变。
- 初始化：从 `forward04_v1/model_2500.pt` warm start，`--agent.resume True` 加载 actor/critic/optimizer/iteration；`max_iterations=2000` 为额外轮数。
- 环境：双 Spark 4096 环境，port 29706，run `forward08_v1`；checkpoint 已复制到 spark2 同路径。
- 在 3564/4500 停止（速度趋平）。`model_3500.pt` 9 回合×20 s 评估：9/9 无跌倒，实际前速 0.669–0.690 m/s（20% 容差内，约低 15%），平均侧速 0.012–0.029 m/s；侧向 RMS/视频/交替步态/航向漂移未验收，未导出 ONNX。

## 原地转圈续训（2026-11-19）

- 任务：`Mjlab-TurnInPlace-Flat-MicroDuck-HD1910`，从 0.8 m/s 的 `forward08_v1/model_3500.pt` warm start。
- 课程：前 800 轮 `lin_vel_x` 0.8→0、`ang_vel_z` 0→0.5 rad/s、逐环境原点死区 20→0.10 m；之后固定。
- 奖励：`turn_origin_radius=-4.0`，只对超出 0.10 m 的部分惩罚；原点取每个 env 的 episode 起点，避免把 terrain/env spacing 当成漂移。
- 环境：双 Spark 4096，port 29712，run `turn_v6`；在 5250 后停止，选 `model_4500.pt`（后续偏航变慢）。9×20 s 评估：9/9 无跌倒、偏航 0.389–0.522 rad/s、最后 5 s 平均半径 0.019–0.039 m、最大 0.036–0.074 m、final radius 0.019–0.056 m；平均 |vx|/|vy| ≤0.016 m/s。半径满足 10 cm，偏航最低一档略低于 0.4 rad/s。
- 验收：9/9 无跌倒；偏航 0.4–0.6 rad/s；最后 5 s 平均半径 ≤0.10 m；视频/交替步态待补；未导出 ONNX。

## 直接跳变 ablation（2026-11-19）

- 任务：`Mjlab-TurnJump-Flat-MicroDuck-HD1910`，同 warm start、同最终 `0/0.5` 命令、同 `turn_origin_radius=0.1`，无课程；额外 1000 轮。
- `turn_jump_v1/model_4499.pt`：9/9 无跌倒；偏航 0.0005–0.3635 rad/s（均值约 0.29，一环境几乎不转）；最后 5 s 半径 0.003–0.058 m、最大 0.092 m。
- 对照 `turn_v6/model_4500.pt`：9/9 无跌倒；偏航 0.389–0.522 rad/s；半径 0.019–0.039 m 均值、0.036–0.074 m 最大。
- 结论：直接跳变能恢复成稳定慢速转圈，但 0.5 rad/s 跟踪更差；课程主要提高偏航速度/一致性。早期崩溃主要是世界原点半径 bug，不是跳变本身。

## 网页实时播放器（2026-11-18）

- 需求：在浏览器实时播放/渲染当前 checkpoint，可切换同 run 的 checkpoint。
- 实现：`replica-duck-training/scripts/spark_play.py` 注册 replica 任务后调用参考 `mjlab.scripts.play` 的 `--viewer viser`；spark1 容器 `forward-viewer` 使用 host network，端口 8080。
- 入口：rank 0 管理网的 `8080` 端口；Windows 侧 HTTP 200 [实测]，Checkpoints 标签列出 `model_0…1750`，支持 Play/Pause/Reset 和命令 GUI。
- 兼容修正：mjlab 1.3.0 对零宽命令范围创建 viser slider 会报初始值越界；wrapper 只在 GUI 创建期间把范围临时放宽到 0.1，训练/采样配置不变。
- 限制：播放器是可视化工具，不是行为验收；实时渲染的流畅度取决于网络和浏览器 WebGL。

## ⑦ 交付

- 通过后保存 checkpoint、ONNX（normalizer 烘焙）、评估 JSON/视频和运行记录。
- 本轮只做仿真，不连接实物。
