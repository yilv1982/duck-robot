# replica-duck-training 工作规则

本目录是参考训练系统的工作副本，不是 `duck-robot-training` 主训练仓，也不驱动实物。
参考库 `references/microduck-replica/` 只读；本目录的代码、配置和文档可以修改。

## 第一原则：保持可核对的一致性

- 默认训练路径（BAM）、PPO、奖励、终止、观测、课程和任务 ID 必须与参考一致。
- 任何有意差异都要写进 `configs/parity-exceptions.json` 和 `SOURCE.md`，并说明原因。
- 改完运行 `python scripts/audit_parity.py`；出现非预期差异先停下来核对，不要用 `--json` 或白名单掩盖。
- 新增/更新参考树快照时，同时更新 `README.md`、`SOURCE.md`、`docs/parity.md` 的日期和 HEAD。

## 命令

```bash
python scripts/audit_parity.py          # 源码级一致性，Windows 可运行
uv sync --frozen --python 3.12          # Linux/WSL2 CUDA 环境
uv run --frozen list-envs
uv run --frozen train <TASK_ID> --env.scene.num-envs 64 --agent.max_iterations 5
uv run --frozen --with pytest python -m pytest -q tests/test_replica_contract.py tests/test_hd1910_cfg.py
```

## 不可破坏的约定

- actor 观测 61 维、critic 76 维；指令块顺序 `[twist(3), head_pose(4), body_pose(6)]`，
  未使用的槽位保留，不能删除；前进行走任务用零头/身命令，其他任务保持各自采样。
- 14 个舵机关节顺序：左腿 5、颈/头 4、右腿 5；被动关节统一 `passive_*`，执行器正则
  `^(?!passive_).*`。
- 唯一执行器是 BAM；不提供理想 PD 路径，也不做 BAM-vs-PD 对照。
- 观测归一化开启；导出 ONNX 必须走 `scripts/export.py`，不能手工转换 checkpoint。
- 保持 50 Hz：`sim dt 0.005 x decimation 4`。
- 奖励符号约定：基础代价函数 ≥0 用负权重；自带负号的自定义惩罚用正权重。
- 域随机化不能跨 reset 累积；BAM 摩擦 DR 走 `friction_scale`，不要改 `dof_frictionloss`。
- 不要在训练时加动作低通滤波；部署端没有对应开关会破坏迁移。

## 目录

| 路径 | 用途 |
|---|---|
| `src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py` | 主速度配方 |
| `src/mjlab_microduck/tasks/microduck_forward_env_cfg.py` | 纯前进平地任务 |
| `src/mjlab_microduck/tasks/mdp.py` | 奖励/观测/终止函数，默认不改 |
| `src/mjlab_microduck/robot/microduck_constants.py` | BAM、HOME、碰撞配置 |
| `tests/test_replica_contract.py` | PPO/BAM/奖励/终止/观测合同 |
| `scripts/audit_parity.py` | 与参考树的逐文件审计 |
| `docs/parity.md` | 逐组件对照 |

## 文档语言与证据

- 与用户沟通、文档和提交摘要使用简体中文；代码标识符和协议名保留原文。
- 区分实测/推断/假设；已有双 Spark 训练/评估记录，但本机 Windows 无 GPU；训练结束不等于行为验收，不能写“训练通过”或“步态可用”。
- 参考项目的上游训练结果不等于本副本在本机的验证结果。

## 提交

- 默认不自动 commit/push；用户明确要求时才提交，默认远端为 `gitee`。
- 提交前检查 `git status`、`git diff`、审计结果和未跟踪的日志/checkpoint。
