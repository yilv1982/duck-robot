# 来源、快照与差异

本文件记录 `replica-duck-training/` 的来源、复制方式、有意差异和许可边界。
目标是最小化差异，而不是重新实现训练逻辑。

## 1. 快照

| 项 | 值 |
|---|---|
| 参考树 | `references/microduck-replica/software/training/` |
| 参考 git HEAD | `21e4aca0f426e2dd09e03e4abbd27ce441c63ba4` |
| 复制时间 | 2026-11-18（Asia/Shanghai） |
| 复制方式 | `robocopy /E`，排除 `logs/`、`.pytest_cache/`、`__pycache__/`、`.venv/`、`.git/`、`*.pyc` |
| 参考树状态 | 复制时 `git status --short` 为空 |
| 副本文件数 | 256 个文件，约 27.8 MB（不含日志与缓存） |

参考树本身来自：

- Pollen Robotics `microduck_rl` 基线：`d424a0c899f6b33cbd3daeb279913134349c0b63`
- `fanhao375/microduck_rl` HD1910 导入：`d9e1926c5220a0eb79fa5aab9df7b336f8e9a226`
- LuwuDynamics `xgoduck_rl` 的 `1910_m6.json`：`326d77a1122870bdefa2c36403937502c958e69c`
- BAM 执行器：`Rhoban/bam`，锁文件固定 `62bd8ce12154340be97e06f7f41a0ca8f116d967`

这些上游版本和许可细节保留在 [UPSTREAM.md](UPSTREAM.md)；上游 README 原文保留在
[README.upstream.md](README.upstream.md)。

训练硬件环境来源：`dgxspark-deploy/` 的 `README.md`、`machines/spark1.md`、
`machines/spark2.md`、`logs/2026-11-05-双机训练环境部署.md`、
`logs/2026-11-05-双机NCCL-RoCE通信实测.md`、`logs/2026-11-06-机器人训练入口检查.md`、
`logs/2026-11-06-机器人训练对照测速.md`，以及 2026-11-18 对两机的只读 SSH 复核。

## 2. 保持不变的部分

以下内容与参考树逐字节相同（由 `scripts/audit_parity.py` 校验）：

- `src/mjlab_microduck/tasks/mdp.py`：全部奖励、观测、事件、课程和终止函数；
- `src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py` 的全部速度配方；
- `src/mjlab_microduck/robot/microduck_constants.py`：HOME、BAM 参数、碰撞配置；
- `src/mjlab_microduck/actuator/friction_dr_bam.py`、`feetech_bam.py`：BAM 摩擦 DR 和飞特目标历史；
- `src/mjlab_microduck/robot/microduck/` 的 MJCF、STL、关节参数和场景；
- 其余 16 个技巧/roller 任务、15 个 Backlash 变体和参考任务 ID；
- `uv.lock` 的全部依赖版本与哈希（只改根包名）。

## 3. 有意差异

| 路径 | 变更 | 原因 |
|---|---|---|
| `pyproject.toml` | 项目名改为 `replica-duck-training`，描述更新 | 目录/项目命名；包名、依赖、入口点不变 |
| `uv.lock` | 根包名同步改为 `replica-duck-training` | 与 `pyproject.toml` 一致；其余解析结果不变 |
| `README.md` | 重写为本副本入口 | 说明来源、快速开始、任务和验证状态 |
| `NOTICE.md` | 新增副本级许可说明 | 指向参考 NOTICE，列出代码/网格/参数许可 |
| `UPSTREAM.md` | 仅把 `../../NOTICE.md` 改为 `NOTICE.md` | 修复副本内相对链接；来源文字未改 |
| `AGENTS.md` | 重写为本副本工作规则 | 避免把参考目录的路径/命令当成副本现状 |
| `CLAUDE.md` | 移至 `docs/reference/CLAUDE.reference.md` | 保留原文，避免重复入口 |
| `docs/reference/AGENTS.reference.md` | 参考 `AGENTS.md` 原文移入 | 保留参考工作规则，不丢内容 |
| `docs/hd1910-baseline.md` | 顶部加副本路径说明 | 参考原文仍按参考路径叙述 |
| `src/mjlab_microduck/tasks/microduck_forward_env_cfg.py` | 新增纯前进平地任务 | 命令/课程/线性跟踪覆盖；BAM 执行器 |
| `src/mjlab_microduck/tasks/microduck_turn_env_cfg.py` | 新增原地转圈任务 | 0.8→0 线速度/0→0.5 rad/s 偏航课程；逐环境原点半径惩罚 |
| `src/mjlab_microduck/tasks/__init__.py` | 注册 `Mjlab-Forward-Flat-MicroDuck-HD1910` | 参考 35 个任务 ID 保持不变 |
| `tests/test_replica_contract.py` | 新增 BAM 合同测试 | 锁定 PPO/BAM/奖励/终止/观测/任务 |
| `tests/test_forward_cfg.py` | 新增前进任务合同测试 | 命令范围、零头/身命令、std、观测/动作 |
| `scripts/spark_train.py` | 新增 Spark 训练 wrapper | 不安装包也能注册任务 |
| `scripts/spark_play.py` | 新增 viser 实时播放 wrapper | 不安装包也能注册任务；仅修正零宽命令 slider |
| `scripts/spark/run_replica_rank.sh` | 新增单 rank 容器启动器 | 复用 bench venv 和 train-gx10 env |
| `scripts/eval_forward.py` | 新增固定命令评估器 | 关闭 DR/push，记录速度/高度/接触 |
| `scripts/plot_gaussian_reward.py` | 新增高斯奖励图生成脚本 | 生成 docs/figures/gaussian-reward-slope.png |
| `docs/figures/gaussian-reward-slope.png` | 新增奖励形式说明图 | 仅文档，不参与训练 |
| `scripts/audit_parity.py` | 新增源码级审计 | 发现非预期漂移 |
| `configs/parity-exceptions.json` | 新增差异清单 | 审计白名单和原因记录 |
| `docs/parity.md` | 新增逐组件对照 | 便于人工复核 |
| `docs/training-environment.md` | 新增双机 Spark 训练环境定位 | 记录机器、网络、镜像、目录和当前占用 |
| 本机环境登记 | rank、地址与机器路径留在本机，公共启动器接收环境变量 | 可复用信息见 `docs/training-environment.md` |

没有修改 `references/` 下的任何参考库内容。

## 4. 复制后验证

- `python -m compileall`：`src/`、`scripts/`、`tests/` 全部通过（本机 Python 3.11 仅做语法编译，项目运行时要求 3.12）。
- `pyproject.toml` 可用 `tomllib` 解析，项目名与 `uv.lock` 根包一致；`uv lock --check` 通过。
- `uv build --wheel` 成功，产物 `replica_duck_training-0.1.0-py3-none-any.whl`，包内模块名为 `mjlab_microduck`。
- 源码级审计：228 个参考文件逐字节相同，29 个有意差异；所有非相同路径均在 `configs/parity-exceptions.json` 中列明；0 个非预期差异。
- 2026-11-18 只读 SSH 复核：`spark1`/`spark2` 均可登录，GB10、121 GiB、镜像已就位；训练前两机有 `duck-evaluation-lab` 容器，训练时已停止（原为 --rm，停止后容器已不存在）。
- 双 Spark 已执行 64 环境 5 轮 smoke、1024 环境 150 轮检查和 4096 环境前进训练；v2 在 1809/3000 停止，`model_1750.pt` 固定命令 9×20 s 评估 9/9 无跌倒，但 0.075/0.10 m/s 档速度低于命令，验收未通过；未导出 ONNX。
- 未在本机执行 `uv sync` 或 GPU 训练；本机 Windows 无 mjlab/CUDA。训练环境内的验证命令见 README。

## 5. 许可

| 内容 | 许可 |
|---|---|
| 训练代码、配置、参数和本副本新增文档 | Apache-2.0（见 [LICENSE](LICENSE)） |
| Microduck 3D 模型与网格 | 上游 CC BY-NC-SA 声明；见 [UPSTREAM.md](UPSTREAM.md) 和参考根目录 [NOTICE.md](../references/microduck-replica/NOTICE.md) |
| LuwuDynamics `1910_m6.json` | Apache-2.0，原文件未改；见 `src/mjlab_microduck/robot/hd1910/LICENSE` |
| Rhoban BAM | Apache-2.0，作为依赖安装，不复制源码 |

复制不改变任何第三方许可，也不把 CC BY-NC-SA 的网格改为 Apache-2.0。

## 6. 刷新流程

参考树更新后：

1. 记录新的参考 git HEAD 和上游版本；
2. 重新复制（继续排除日志/缓存），或用审计脚本逐个文件核对；
3. 只对确实需要的文件做修改，并更新 `configs/parity-exceptions.json` 的原因；
4. 运行 `python scripts/audit_parity.py`，必须为 0 个非预期差异；
5. 在训练环境中运行 `tests/test_replica_contract.py` 和参考回归测试；
6. 更新本文件、`README.md` 和 `docs/parity.md` 的快照日期/HEAD。
