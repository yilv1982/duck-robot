# 双机 DGX Spark 训练环境

2026-11-18 的只读采集记录了两台 NVIDIA DGX Spark（各一块 GB10、121 GiB 内存）。镜像为 `nvcr.io/nvidia/pytorch:25.10-py3`，容器内 torch 2.9.0a0、CUDA 13.0、NCCL 2.27.7。双机使用四条 RoCE 链路，16G all_gather 测得总线带宽 22.4 GB/s，TCP 回退测得 1.86 GB/s。地址、账号和私有路径保存在本机环境登记中。

每台机器运行一个 torchrun rank，使用 static 模式。启动器读取 `WORKSPACE`（两台机器上的同名绝对路径）、`BENCH`（含容器 venv 的目录）、`ENV_FILE`（容器通信配置文件）、`MASTER`（rank 0 的互联地址）、`NODE2`（rank 1 的 SSH 目标）和 `RANK0_HOST`（rank 0 的短主机名）。运行前导出以上变量。镜像和依赖需在两个节点上预先就位。命令见[前进策略记录](forward-training.md)。

2026-11-06 的 1000 次更新、262,144,000 个 transition 属于主训练仓。参考副本随后在独立工作区完成双机 smoke 和前进训练，各档速度和验收范围见[项目记录](../../docs/specs/20261118-前进行走策略/spec.md)。
