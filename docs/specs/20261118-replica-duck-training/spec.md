# replica-duck-training：参考训练系统工作副本

- 日期：2026-11-18
- 任务类型：功能开发 / 训练系统工程
- 状态：已实现，静态验证完成；双机 Spark 环境已定位；后续部署和运行结果见[前进行走策略](../20261118-前进行走策略/spec.md)
- 用户指示：在 `duck-robot` 内重建参考项目的训练系统，命名 `replica-duck-training`，
  放在当前项目下，PPO 超参、BAM、奖励设计、中止条件、观测维度等尽可能一致。
- 流程说明：本轮按用户直接指示一次性执行，未单独插入方案确认轮次；需求、方案、
  实现和验证均在本 spec 留档，后续偏差回到本文件更新。

## 1. 需求确认

### 目标

- 在 `duck-robot` 下建立可写的 `replica-duck-training/`，作为参考训练系统的完整工作副本。
- 默认训练配方与参考项目 `references/microduck-replica/software/training` 保持一致：
  PPO、BAM、奖励、终止、观测维度、指令/课程/DR、任务 ID。
- 保留来源、许可和逐文件差异记录，参考库保持只读。

### 负面范围

- 不连接、不驱动实物；不把仿真结果写成实机验收。
- 不修改 `references/` 下三个只读参考库。
- 不替代 `duck-robot-training` 主训练仓，不改主训练仓的代码/参数。
- 本轮不启动训练、不产出 checkpoint/ONNX，不宣称步态可用。

### 验收标准

1. `replica-duck-training/` 可独立安装/运行，项目名为 `replica-duck-training`。
2. 默认 BAM 任务的 PPO、奖励、终止、观测维度、任务 ID 与参考一致。
3. 只有 BAM 执行器路径；不提供理想 PD 任务或 BAM-vs-PD 对照。
4. 源码级审计无非预期差异；差异清单有原因。
5. 文档说明来源、许可、差异、运行方式和未验证项。

## 2. 文档确认

已核对：

- [项目规则](../../../AGENTS.md)：参考库只读；工作副本需注明来源；训练只做仿真；默认不自动提交。
- [参考训练工程 README](../../../references/microduck-replica/software/training/README.md)：HD1910 入口、快速开始、测试。
- [参考 UPSTREAM](../../../references/microduck-replica/software/training/UPSTREAM.md)：Pollen / fanhao / LuwuDynamics / BAM 来源与许可。
- [HD1910 基线](../../../references/microduck-replica/software/training/docs/hd1910-baseline.md)：BAM 参数、64 环境 5 轮短训练记录。
- [执行器选型](../../../references/microduck-replica/docs/执行器选型.md)：BAM M6 参数与执行器背景。
- [训练流程](https://gitee.com/yilv1982/duck-robot-training/blob/main/docs/specs/20261105-自主训练平台/spec.md)：本轮只建系统，不启动训练；后续训练需按流程登记。

## 3. 修改方案

1. 复制参考训练树到 `replica-duck-training/`，排除 `logs/`、`__pycache__/`、`.pytest_cache/`、`.venv/`、`.git/`。
2. 保留 Python 包名 `mjlab_microduck` 和全部参考任务 ID；只改发行项目名和 `uv.lock` 根包名。
3. 新增 `microduck_forward_env_cfg.py`：纯前进平地任务，BAM 执行器，覆盖命令/课程/线性跟踪 std。
4. 注册 `Mjlab-Forward-Flat-MicroDuck-HD1910`，保留参考任务 ID。
5. 新增合同测试、源码级审计、来源/差异/逐组件对照文档。
6. 更新主仓 README、AGENTS 导航和 PROGRESS 记录。

## 4. 实现结果

- 新增目录：[`replica-duck-training/`](../../../replica-duck-training/README.md)，256 个文件，约 27.8 MB。
- 默认 BAM 路径未改：`microduck_velocity_env_cfg.py` 的配方、`mdp.py`、`microduck_constants.py`、
  `friction_dr_bam.py`、`feetech_bam.py`、MJCF/STL 全部逐字节保留。
- 新增 `Mjlab-Forward-Flat-MicroDuck-HD1910`：0.05–0.10 m/s，零横向/偏航，10% 站立，BAM。
- 新增 `tests/test_replica_contract.py`、`tests/test_forward_cfg.py`、`scripts/audit_parity.py`、`configs/parity-exceptions.json`。
- 新增 [README](../../../replica-duck-training/README.md)、[SOURCE](../../../replica-duck-training/SOURCE.md)、
  [parity](../../../replica-duck-training/docs/parity.md)、
  [训练硬件环境](../../../replica-duck-training/docs/training-environment.md) 和
  本机环境登记。

## 5. 验证

### 已完成

| 项 | 结果 | 等级 |
|---|---|---|
| Python 语法编译 | `src/`、`scripts/`、`tests/` 通过 | [本机] |
| `pyproject.toml` 解析 | 项目名 `replica-duck-training`，requires-python `>=3.12,<3.13` | [本机] |
| `uv lock --check` | 154 个包解析一致 | [本机] |
| `uv build --wheel` | 成功，wheel 内模块 `mjlab_microduck` | [本机] |
| 双机 Spark 只读复核 | `spark1`/`spark2` 可登录；GB10、121 GiB、训练镜像已就位 | [本机实测] |
| 源码级审计 | 228 identical / 29 intentional / 0 unexpected / 0 stale | [本机] |
| 参考库完整性 | 复制时 `git status` 空；未写参考树 | [本机] |

### 未完成 / 待训练环境执行

- `uv sync --frozen --python 3.12`（需要 Linux/WSL2 CUDA 环境）。
- `uv run --frozen list-envs` 和 64 环境 5 轮 smoke test。
- `tests/test_replica_contract.py`、`test_hd1910_cfg.py`、`test_hd1910_rollout.py` 等。
- 任何训练、ONNX 导出或步态评估。

本机为 Windows，无 mjlab/MuJoCo Warp/CUDA；上述未执行项不能写成通过。

## 6. 未决与后续

- 在 Linux GPU 环境执行 `uv sync`/合同测试/smoke test 后，更新 `PROGRESS.md` 和本 spec 的验证表。
- 最初定位时 `replica-duck-training` 尚未部署到双 Spark；需要独立 venv/安装与 smoke test，不能把主训练仓的正式运行当作本副本通过。
- 若参考树更新，按 `SOURCE.md` 第 6 节刷新快照并重新审计。
- 只有 BAM 执行器；不提供理想 PD 路径，不做 BAM-vs-PD 对照。
- 训练启动前按训练流程另立任务记录，明确任务、预算、产物和验收标准。

## 7. 提交

本轮修改保留在工作区，未 commit/push；用户明确要求时再按项目规则提交。
