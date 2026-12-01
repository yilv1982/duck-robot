# 双机 Spark 训练环境定位

- 采集日期为 2026-11-18，范围为训练硬件、通信条件和容器环境。来源为本机 `dgxspark-deploy` 项目的机器档案、2026-11-05 的双机 NCCL/RoCE 通信实测、2026-11-06 的机器人训练入口检查，以及对两个节点的只读 SSH 采集。
- [实测] 每台机器配备 GB10 和 121 GiB 内存，使用 static torchrun、NGC PyTorch 容器和四条 RoCE 链路。16G all_gather 总线带宽测得 22.4 GB/s，TCP 回退为 1.86 GB/s。
- [实测] 环境定位后，参考副本在独立工作区完成双机 smoke 与前进策略训练。各档速度与步态验收情况见[前进行走策略 spec](../../specs/20261118-前进行走策略/spec.md)。
- 镜像、rank 分配和启动参数见[训练环境说明](../../../replica-duck-training/docs/training-environment.md)。记录反映采集时的条件，地址、账号和当前状态在本机登记中维护。
