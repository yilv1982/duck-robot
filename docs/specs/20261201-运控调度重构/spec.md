# Spec：运控调度重构三件套（仿真底座 / 新调度 / Studio 映射）

- 日期：2026-12-01
- 状态：编码中（阶段 4/5）——A1 完成，A2 进行中
- 关联调研：[飞特策略模型上机核对 research.md](../../references/飞特策略模型上机核对/research.md)（2026-12-01 各节：替换路径核对、robotd 仿真可行性、三件套现状盘点）

## 需求（2026-12-01 用户确认："按推荐来"）

三件事：

1. 用本地收录的动作重新编写运控调度逻辑；
2. Studio 改造，控制器按钮与动作自定义映射；
3. 仿真环境支持跑模拟运控。

已确认的决策：

| 决策点 | 结论 |
|---|---|
| 实现层 | 仿真原型起步（训练仓 Python 调度骨架），设计冻结后按 robotd-recovery 补丁模式移植 robotd（阶段 D 另行授权） |
| 第一版动作集 | 前进倒车联合转向 `fa4bfa/model_250`、变速踏步 `05763c/model_849`、独立起身 `3f457e/model_100`、起身踏步收脚 `716b7d/model_0`、两轮坐站 `02578f/model_7199` |
| 仿真路径 | 调度逻辑进仿真（训练仓 MuJoCo，808g+BAM 物理配置）；不跑 robotd 二进制；robotd 直连仿真留作二期可选 |
| 顺序 | ③→①→②：A 仿真底座 → B 新调度 → C Studio 映射 → D 真机移植（另行授权） |

### 负面范围

- 不改 `references/` 只读库；不修改 robotd-recovery 已部署补丁的行为；不替换板上现有模型。
- 阶段 A/B/C 全部在仿真与本机软件进行：不上电、不动板侧服务、不刷写、不部署。
- 不重训或微调权重：使用已收录 checkpoint 原样；联调暴露动作缺陷时回训练流程另立任务。
- 第一版不纳入前进阶梯、低头踏步等其余收录策略（动作注册表留扩位）。
- Studio 映射第一版限网页端（虚拟手柄/按钮），实体手柄 padd 适配后议。

### 验收标准（草案，方案阶段细化）

- **A 仿真底座**：调度骨架 + 动作注册表 + 观测适配层在训练仓 MuJoCo（808g+BAM）运行；至少一个收录动作被加载、切换、执行；观测向量与训练侧逐维比对一致并记录。
- **B 新调度**：第一版动作集全部接入；仿真内跑通典型序列（躺→起身→行走→坐→站）；安全语义清单（起步判据、失败回退、急停/卸力）与现行 robotd 调度逐项对照无缺失项。
- **C Studio 映射**：改配置不改代码即可重绑按钮/动作；一键恢复默认；非法映射有明确拒绝规则；不降低现有急停通道的优先级。
- **D 真机移植**：不在本 spec 授权范围内，届时另行立项确认。

## 现状与依据（文档确认，2026-12-01）

### 现行入口与证据

| 依据 | 内容 | 证据等级 |
|---|---|---|
| robotd-recovery 补丁与部署清单 | 现行部署 `control.47+duck-recovery.1`；恢复入口 SHA 硬校验；假 IO 集成测试形态 | 源码核验 + 实测部署回读 |
| research.md 2026-12-01 各节 | 板上模型机制（Studio 导入/native_preflight 61/14/obs、robotd.toml 六槽）、本地策略替换路径、robotd 无仿真后端但 IO 层可注入 | 源码核验/实测记录交叉 |
| 训练仓 docs/modules/training/spec.md | 九类已收录动作及验收记录；观测维度表（61/65/66/75 不等）；808g/BAM/机械行程适配权重 | 训练仓实测（仿真） |
| studio.patch（5 文件）与 pad.js 快照 | Studio 结构、ACT/padActivity 活动检测、pad_drive.py 绑定链 | 源码核验 |
| 训练仓 AGENTS.md / 跨环境文档 | 训练仓流程（五阶段）、运行台账进 Git、新目录/文档种类须用户确认 | 项目规则 |

### 关键约束（已核实）

1. **观测适配层是第一工作量大头**：robotd 固定 61 维观测，各收录动作策略维度不等（固定速度系 65/66、StandUp-Fall 75）。逐维语义与构造代码尚未核对，是阶段 A 核心内容。
2. 起身入口 SHA 硬校验：换任何新模型后现行网页"躺姿起身"入口自动失效；新调度（阶段 B）在仿真中自行实现起身入口语义，不依赖现行补丁。
3. 动作集各 checkpoint 仅有仿真验收，无实物数据——阶段 D 前一切"能走/能起"结论限仿真。

### 受影响现行入口（提交阶段更新并互链）

- 主仓：`docs/specs/README.md`（本 spec 登记）、`PROGRESS.md`、`docs/references/飞特策略模型上机核对/research.md`（互链，已记需求盘点）。
- 训练仓：`PROGRESS.md`、`docs/README.md` 导航（若新增模块文档）、`training/` 下新代码目录。
- 板侧：无（阶段 A–C 不动板）。

### 待确认项（方案阶段逐项解决后再批准）

1. 训练仓新增"模拟运控运行时"的代码目录与文档结构——按训练仓规则须用户确认具体清单。
2. 各动作观测向量的逐维核对结果（阶段 A 产出）。
3. Studio 映射配置存放位置（Studio state 即时生效 vs 配置文件重启生效）。
4. 动作切换语义细则（如行走中触发坐站：先停再坐/直接切/拒绝）与映射冲突规则。

## 方案（阶段 3，2026-12-01 草案，待用户批准）

### 总体结构

一个**调度内核**（纯 Python，不依赖 MuJoCo），三种宿主：仿真（训练仓 MuJoCo 环境作为"模拟运控"的机体）、工作台（网页操作面板）、将来 robotd（阶段 D 移植参考）。观测适配不写进调度内核，而是由各动作的**任务环境**提供——这是复用训练仓现有资产的关键决定：

- 训练仓 Play 时策略的观测本来就是由**任务环境**（ManagerBasedRlEnv 的观测组）构造的，`play.py` 只做"obs → actor → action → env.step"。新运行时沿用同一条链路：每个收录动作 = 任务 ID + checkpoint + 该任务环境的观测构造。这样观测构造天然与训练时逐维一致（同一个环境配置工厂），**不存在 61/66/75 维手工适配层**——文档确认阶段写的"观测适配层是工作量大头"这一判断据此修正为：主要工作量转为"状态机 + 多环境/多策略并存"。
- robotd 侧 61 维构造只在阶段 D 移植时才需要适配，不在本 spec 的 A–C 范围。

### 动作注册表（数据，非代码）

`training/mjlab_duck/tasks/motion_registry.json`（新增）——每个动作一条：`name`、`task_id`、`checkpoint`（相对 artifacts/runs）、`obs_dim`、`action_dim=14`、`entry_condition`（起步判据）、`exit_behavior`（完成/失败后去向）、`family`（walk/sitstand/standup）。首版五条：

| 动作 | task_id | checkpoint | obs |
|---|---|---|---|
| `walk_bidir` | Mjlab-Bidirectional-Turn-Flat-MicroDuck-HD1910 | fa4bfa/model_250 | 以 describe 实测为准 |
| `march_speed` | Mjlab-March-Speed-Flat-MicroDuck-HD1910 | 05763c/model_849 | 同上 |
| `standup` | Mjlab-Standup-Flat-MicroDuck-HD1910 | 3f457e/model_100 | 同上 |
| `standup_step` | Mjlab-Standup-Step-Flat-MicroDuck-HD1910 | 716b7d/model_0 | 同上 |
| `sitstand` | Mjlab-SitStand-Flat-MicroDuck-HD1910 | 02578f/model_7199 | 同上 |

checkpoint 的 obs_dim 在阶段 A 用 `python -m mjlab_duck.describe --dims` 实测填入，不手抄。

### 代码改动清单

**训练仓（阶段 A+B，新增文件为主）**

| 文件 | 新增/修改 | 作用 |
|---|---|---|
| `training/mjlab_duck/tasks/motion_registry.json` | 新增 | 动作注册表 |
| `training/mjlab_duck/motion/__init__.py` | 新增 | 模拟运控运行时包 |
| `training/mjlab_duck/motion/registry.py` | 新增 | 读取/校验注册表，加载 checkpoint（复用 `tasks/__init__.py` 现有 `_load_with_*_inputs` 钩子，不重写加载逻辑） |
| `training/mjlab_duck/motion/dispatcher.py` | 新增 | **调度内核**：状态机（IDLE→HOMED→ACTION→HOLD/FAULT）、动作请求队列、切换语义、失败回退、急停/卸力语义；纯逻辑，可单元测试 |
| `training/mjlab_duck/motion/sim_host.py` | 新增 | 仿真宿主：**统一使用 `standup_spec()`（全碰撞模型）构建单一 MuJoCo 世界**；切换动作=切换策略+观测组（关节空间/执行器/质量属性两模型一致，已实测），不重建世界；执行 dispatcher 决策，回传完成/失败事件 |
| `training/mjlab_duck/motion/cli.py` | 新增 | 命令行：`python -m mjlab_duck.motion --scenario <json>` 跑操作序列并输出事件日志 |
| `training/tests/test_motion_dispatcher.py` | 新增 | 调度内核单元测试（切换语义、回退、急停优先级） |
| `training/mjlab_duck/describe.py` | 修改 | 增加 `--motion` 开关输出注册表各动作实测 obs_dim |

**Studio 侧（阶段 C，主仓补丁体系）**

| 文件 | 作用 |
|---|---|
| `software/robotd-motion-mapping/`（新增目录，参照 robotd-recovery 结构） | SOURCE.md、patches/studio-mapping.patch、README、测试 |
| Studio `studio/pad_mapping.py`（补丁新增） | 读取 `state/mapping.json`，校验（动作名须在注册表、急停键不可绑、一个动作可多键但一键一动作），提供默认映射回退 |
| Studio `studio/pad.py`/`pad_drive.py`（补丁修改） | 按映射表分发按钮 op，而非现有硬编码绑定 |
| Studio `web/pad.js`（补丁修改） | 映射编辑 UI（按钮↔动作下拉），写回 mapping.json 即时生效 |

**不动**：`references/`、robotd 二进制与 robotd-recovery 补丁、板上任何文件、训练仓现有任务环境配置与权重。

### 调度语义（阶段 B 实现依据）

- 状态：`IDLE`（卸力）→ `HOMED`（上力到 HOME，站好）→ `ACTION`（执行某动作）→ `HOLD`（动作完成保持，可接受下一请求）→ `FAULT`（失败，回退）。任一状态收到 `stop`（停下不卸力）→ 冻结当前策略零速度；`relax`（卸力）→ 立即卸力，优先级最高，不可被映射覆盖。
- 起步判据（`IDLE/HOLD → walk`）：倾角≤10°、关节接近 HOME（沿用现行 robotd 的 5°/10° 口径）。
- 行走中触发坐站：**先停再坐**（速度归零并等 0.5 s 稳定后切 sitstand）；行走中触发起身：**拒绝**（已站立）；躺姿触发行走：**拒绝**（不满足起步判据）。
- 起身超时 8 s 未进入 HOLD → FAULT 卸力（对齐现行恢复入口的 8 s 口径，仅参数口径对齐，代码独立）。
- 失败回退：FAULT 一律卸力回到 IDLE，不做自动重试。
- 起身→行走交接：起身 HOLD 满足起步判据后直接切 walk 策略，无需再经 HOME。
- 可参数化项（起步倾角/关节阈、起身超时、坐下前稳定时间）集中在 `dispatcher.py` 顶部常量，后续可调。

### 接口/数据变化

- 训练仓新增 `mjlab_duck.motion` 包与 `motion_registry.json`；`describe.py` 新增 `--motion`。
- Studio 新增 `state/mapping.json` 与 `pad_mapping.py`；`pad.op` 的 `op` 名集合扩为"注册表动作名 ∪ 固定 op"。
- 不改 robotd 协议、不改 `pad.op` 现有 op 语义。

### 实现步骤

1. **A1** 注册表 + `describe --motion` 实测五个动作 obs/action 维度与输入名，结果写回注册表并记入 spec。
2. **A2** `registry.py` 加载：每个动作 checkpoint 能经现有钩子加载到对应任务环境，单动作 Play 等价验证（同 seed 同初态，输出与 `play.py` 一致）。
3. **A3** `sim_host.py`：同一 MuJoCo 世界切换策略与观测组；跑通"standup → HOLD → walk"最短链。
4. **B1** `dispatcher.py` 状态机 + 单元测试。
4. **B2** 典型序列：躺→起身→行走→坐→站；失败用例（起步判据拒绝、起身超时、行走中起身拒绝）。
5. **C1** Studio 映射后端（`pad_mapping.py` + mapping.json）。
6. **C2** 网页映射编辑 UI + 恢复默认。
7. **C3** 本地 Studio 测试（复用 robotd-recovery 的 Studio 后端测试框架，`test_pad_recovery.py` 同款）。

### 风险与回退

**用户决定（2026-12-01）：仿真宿主统一使用全碰撞网格模型 `robot_allcollisions.xml`。** 不再有"共享世界 vs 重建世界"的分叉——所有动作在同一 MuJoCo 世界里切换策略与观测组。

[实测·MuJoCo 编译对比，2026-12-01] 两模型骨架完全一致：`robot_walk.xml` 与 `robot_allcollisions.xml` 均 15 关节同顺序、16 body、14 执行器、总质量 808.0 g；差异仅在碰撞几何——行走模型 7 个碰撞体（左右脚 + 左右坐姿外壳 + 3 个匿名自碰撞核），全碰撞模型 11 个（左右脚 + 躯干/头/腿/脚完整外壳 mesh + 匿名核）。因此关节空间、执行器、质量属性可直接共用，**切换动作不需要重建世界**。

由此产生的**主要风险转移**：行走/踏步/坐站策略是在行走模型（无躯干/头/腿外壳碰撞）下训练的，在全碰撞模型下它们的身体外壳会参与接触——这是训练时未见的物理。起身策略本身就在全碰撞下训练，不受影响。

| 风险 | 应对 |
|---|---|
| **行走/踏步/坐站在全碰撞模型下行为改变**（如腿间自碰撞、踏步时外壳触地导致绊倒） | A3 增加检查项：四个行走系动作（walk_bidir、march_speed、sitstand）在全碰撞模型下各跑一次收录时的标准评估（同 seed/初态/判据），与收录记录逐例比对。**行为保持** → 直接采用；**行为退化** → 如实记录退化程度，调度仍用全碰撞模型，但该动作在注册表标 `sim_fidelity: degraded`，其仿真验证结论打折，并在 spec 记录"若需保真须在全碰撞模型下重训"（重训不在本 spec，另走训练流程） |
| `_load_with_*` 钩子对 Play 路径的覆盖不完整 | A2 逐动作做 Play 等价验证，失败的动作降级为"仅仿真回放、不进调度"并记录 |
| Studio 补丁对上游 pad.js 的侵入面 | 映射层只做"op 名→动作"查表，不重写绑定链；UI 独立区块 |
| 调度语义与现行 robotd 有未列出的隐含规则 | 阶段 B 以 research.md 已核对的 robotd 卸力/起步逻辑为对照清单，逐项核对并补齐 |
| 阶段 D 移植时 61 维构造差异 | 不在本 spec；D 立项时处理 |

回退：训练仓新增文件直接删除即回退，现有代码零改动（`describe.py` 加开关除外）；Studio 补丁未部署前无板侧影响。

### 检查项（按测试价值原则）

- A2：每动作 Play 等价（一次，有数据即记录）。
- **A3 新增：行走系动作在全碰撞模型下的行为保持比对**（四动作各一次标准评估，结果写回注册表 `sim_fidelity` 字段）。这是本轮用户决定引入的核心检查。
- B1：调度单元测试（纯逻辑，必做）。
- B2：典型序列一次完整跑通 + 三个失败用例。
- C3：Studio 后端测试（纯软件，必做）；网页 UI 浏览器逻辑测试沿用现有 mjs 框架。
- 不做：实物测试（阶段 D 另行授权）、robotd 二进制改动、长时仿真耐久测试、全碰撞模型下的重训。

## 变更记录

- 2026-12-01：需求确认通过（用户"按推荐来"）；文档确认材料落盘本文件。
- 2026-12-01：文档确认通过（用户"确认"）。方案阶段核实后**修正一处文档确认阶段的判断**：原文"观测适配层是工作量大头（61/66/75 维手工适配）"不成立——训练仓 Play 路径的观测由任务环境自身构造，新运行时复用该链路即与训练时逐维一致，无需手工适配；主要工作量转为调度状态机与多策略并存切换。61 维适配仅阶段 D 移植 robotd 时才需要。
- 2026-12-01：修改方案落盘，待用户批准。
- 2026-12-01：用户决定仿真宿主统一使用全碰撞网格模型。实测两模型骨架一致（15 关节/16 body/14 执行器/808.0 g），仅碰撞几何不同（7 vs 11 个碰撞体），切换无需重建世界。风险由"能否共享世界"转为"行走系策略在全碰撞模型下的行为保持"，A3 增加四动作行为比对检查项与注册表 `sim_fidelity` 字段。
- 2026-12-01：用户"有问题再讨论，继续"——方案批准，进入编码。
- 2026-12-01 **A1 完成**。[实测] `python -m mjlab_duck.describe --motion`（WSL 登记解释器，CPU 构建单环境）五动作维度：walk_bidir obs 66 / march_speed 72 / standup 63 / standup_step 73 / sitstand 63，action 均 14；五个 checkpoint 均存在于 `training/checkpoints/accepted/<task_id>/<run>/`（进 Git，与 artifacts/runs 分离）。**两处修正训练仓文档表**：当前收录 `Mjlab-Standup-Flat` 为 63 维（文档表的 75 维属旧 StandUp-Fall 任务）；`Mjlab-Standup-Step` 73 维文档表未列。注册表 `obs_dim/action_dim` 已按实测填写。新增文件：`tasks/motion_registry.json`；修改：`describe.py` 加 `--motion`、`tasks/__init__.py` 加三个路径常量（该文件另有他人未提交的前滚翻注册改动，提交时须按 hunk 分离）。
- 2026-12-01 **A2 完成，无降级项**。[实测] `python -m mjlab_duck.motion.verify_equivalence --steps 50`（CPU，seed 42）：五动作经 `registry.load_actor`（复刻 mjlab Play 链路：`load_env_cfg(play=True)` → `RslRlVecEnvWrapper` → `runner_cls(env, asdict(agent_cfg))` → `load(load_cfg={"actor":True}, strict=True)` → `get_inference_policy`）加载全部成功；环境 actor 观测 = 注册表 = actor 首层 in_features 三方一致；与标准链路 50 步动作/观测逐元素最大差 0.00，全部有限。担心的"加载钩子对 Play 路径覆盖不全"**未发生**：`get_warm_start()` 未设置时为 None，构造 runner 不触发 warm-start 钩子；`ForwardTurnRunner.load` 等任务专属 load 正常生效。新增 `motion/registry.py`、`motion/__init__.py`、`motion/verify_equivalence.py`。
- 2026-12-01 **收录策略重新核对（用户指示：忽略已归档）**。权威依据：运行台账 `checkpoint_marks.accepted`（15 条）× `training/artifacts/task-states.json` 的 `archived_utc`（22 个任务已归档）。**已归档任务的 5 条收录不再现行**：`d187b0/399`（Forward-Ramp）、`ecb3cc/200`（Forward-Turn）、`ff371f/600`（Reverse-Turn）、`3f457e/100`（**Standup 四向起身——整个任务已归档**）、`df945d/574`（Standup-Release）。**现行任务 5 个、收录 10 条、本机文件全部存在**，每任务各有原代与 11-30 适配代一条；适配代 notes 明确在 808 g / Studio 机械行程 / BAM 限幅本体下验收，与仿真宿主物理配置一致。**倒地起身的现行收录 = `Standup-Step` 任务 `716b7d/model_0`（用户 2026-12-01 确认）**；本机工作台 2026-12-01 10:34 曾以 73 维 actor 成功 Play 该权重（players/20261201-103428-fd9856）。注册表 A1 版中 `standup` 槽（`3f457e/100`）属已归档任务，必须移除。
  - 现行收录（任务 → 原代 / 11-30 适配代）：SitStand → `02578f/7199` / `ec5d20/300`；March-Speed → `570bd0/1400` / `05763c/849`；Bidirectional-Turn → `fa4bfa/250` / `5084b1/150`；Standup-Step → `123ecb/700` / `716b7d/0`；March → （原代 `0749de` 未收录）/ `84ea4c/199`；March-LowHead → （原代 `be21f4` 未收录）/ `07ce14/0`。
  - 先前"本机缺 5 个适配权重"的说法据本次核对**修正**：`a1e6e4/199` 与 `12401e/0` 所属 Standup / Standup-Release 任务均已归档且台账未标记，不属现行收录；`75ace9/398`、`46f6b1/100`、`dde552/0` 所属 Forward-Ramp / Forward-Turn / Reverse-Turn 亦已归档。现行 10 条本机全部有文件。
- 2026-12-01 **用户确认筛选规则与第一版动作集**："未归档的收录策略才是备选上机的策略，是需要进注册表的"。规则已写入训练仓 [跨环境训练](../../../duck-robot-training/docs/跨环境训练.md)（收录表格之后）。**第一版动作集定稿为 6 条 11-30 适配代**：`5084b1/model_150`（前进倒车转向）、`05763c/model_849`（变速踏步）、`ec5d20/model_300`（坐站）、`716b7d/model_0`（倒地起身，用户确认）、`84ea4c/model_199`（抬头踏步）、`07ce14/model_0`（低头踏步）；原代 4 条（`fa4bfa/250`、`570bd0/1400`、`02578f/7199`、`123ecb/700`）不进注册表。注册表按此重写，`standup` 槽（已归档 `3f457e/100`）移除。
- 2026-12-01 **用户改为增量交付**："一个一个来，先上前进倒车转向 `5084b1/model_150` 和倒地起身，不要一下子全上，然后自测，最后我在仿真运控环境里确认。完成后再决定下一个"。注册表加 `enabled`/`batch` 字段：批次 1 = `walk_bidir` + `standup` 启用，其余 4 条保留但 `enabled: false`；`load_registry()` 默认只返回启用项。
- 2026-12-01 **A3 完成（起身失败根因是宿主 bug，已修）**。[实测] `716b7d/model_0` 之前 0/4 起身失败的真因：`ActionRuntime` 构建 `RslRlVecEnvWrapper` 时硬编码 `clip_actions=False`，而任务 RL 配置为 `clip_actions=3.0`；mjlab 把 `False` 视为不做动作变换，策略输出被跳过，`joint_pos_target` 恒等于 HOME——机器人以 HOME 关节姿态平躺不动。改为读 `load_rl_cfg(task_id).clip_actions`（与 mjlab Play 一致）后 **6/6 起身成功**（72–120 步，末态倾角 1.1–2.8°）。另两处修正：`cfg.auto_reset=False`（调度须自己判定摔倒并卸力，不能让环境原地重置掩盖失败）；`write_state` 补齐 `step()` 同款刷新链（`sim.forward` → `command_manager.compute` → `sim.sense` → `observation_manager.compute`），否则切换后倾角/观测是上一环境残留。[实测] **起身→行走交接通过**：起身 99 步站起（倾角 1.4°）→ 迁移差 0 → walk 零命令保持 100 步不摔、倾角最大 9.47°。A2 等价在 CPU 逐元素差 0；GPU 上非零（0.09/0.47）是 GPU 非确定性 + 独立 reset 抽到不同倒姿，非加载差异。起身策略并非所有倒姿都能起（验收边界：自然推倒 99/100、三档摩擦 168–177/192），HOLD 判据需容忍起身踏步后关节不精确回 HOME。
- 2026-12-01 **B1 完成**。新增 `motion/dispatcher.py`：纯逻辑状态机（IDLE→ACTION→HOLD/FAULT），不依赖 MuJoCo/torch；`relax` 优先级最高、`stop` 零命令不卸力、FAULT 一律卸力且仅 `relax` 可复位、起身 8 s 超时、HOLD 失稳 1 s 判 FAULT、起步判据倾角≤10°/关节≤5°、进入帧即检查终止。单元测试 `tests/test_motion_dispatcher.py` **8/8 通过**（本机 python 直接运行）。
- 2026-12-01 **B2 完成（首批两动作自测通过）**。新增 `motion/sim_runner.py`（调度器×宿主连接；命令锁定：钉住 `time_left`、只写 `target_speed/target_yaw_rate` 让训练时的加减速斜坡自然生效）、`motion/cli.py` + `__main__.py`（场景驱动）。三处实测修正：① `reset_fallen` 不做"零动作沉降"——沉降 25 步会把倒姿推出训练分布，起身 8/8→6/8；② 交接后 `rebase_episode_reference()` 把新环境的回合参考航向/位置/速度重设到迁移后的机身状态——否则 `ForwardTurnCommand` 的参考航向仍指向新环境 reset 时的 yaw，策略一接到速度就把方位误判为路径偏差猛纠，26 步内摔倒；③ CLI `until` 先推进一帧再判状态。[实测·GPU] 典型序列 `batch1`：躺→起身（161 步 HOLD，倾角 1.43°）→切行走（HOLD，0.49°）→前进 0.4 m/s×150 步（倾角 max 5.95°）→转向 0.8 rad/s×100 步（max 7.05°）→倒车 −0.2×100 步（max 6.09°）→停×50 步→`relax` 卸力，全程无 FAULT。失败用例：直立请求起身→`reject: 起身需要倒地姿态`（3/3）；躺姿请求行走→`reject: 起步需要直立且关节接近 HOME`；终止→FAULT 卸力→`relax` 复位。起身宿主内 **20/20**（103–246 步，中位 142）。日志 `training/logs/motion-batch1.jsonl`（本机，不入 Git）。**待用户在仿真运控环境确认首批两动作后再决定下一个。**
- 2026-12-01 **仿真运控 Viser 应用就绪，交用户确认**。新增 `motion/viser_app.py`：独立 Viser 服务，场景按全碰撞模型一次性搭建（70 个视觉 geom），每周期同步 `xpos/xquat`，与当前是哪个任务环境无关；GUI：躺姿重置 / 躺姿起身 / 开始走 / 停下 / 卸力 按钮 + 前速（−0.4~1.2）/ 转向（±2.0）滑块，实时显示状态、当前策略、事件、倾角、实际前速。[实测] GUI 路径端到端：起身 HOLD（倾角 2.53°）→ 切 walk → 0.4 m/s 前进 2 s（倾角 3.1°，GUI 实际速度 0.398）→ relax 回 idle。启动命令 `python -m mjlab_duck.motion.viser_app --device cuda:0 --port 8090`（WSL 登记解释器，需保持 wsl.exe 前台否则后台进程被回收）；本机已启动，Windows 浏览器 `http://127.0.0.1:8090` HTTP 200。
- 2026-12-01 **用户报告场景空白/不对 → 按用户要求补做自测**（"你需要有自测的步骤"）。用户截图已归档 `docs/photos/motion-viser-scene-bug-20261201.png`。三轮修复：① 启动时未加载环境导致页面空白 → 构造时预加载起身环境并摆场景；② 手搓 mesh 场景三处错（网格平面 `xz` 竖直、geom 局部偏移被 body 世界位置覆盖导致部件散落、`sim.mj_data` 是静态 CPU 模板）→ **整体替换为 mjlab 官方 `ViserMujocoScene(server, mj_model, num_envs).update(sim.data)`**，与 `mjlab_duck.play` 同一份代码，不再自维护；③ `on_click` 回调里重置 `row.value` 触发递归 → 回调内不再写 value。**自测方法**：浏览器自动化真实点击按钮 + 截图目检 + 服务端核对数值。[实测] 由此发现并修复两个真实调度 bug：(a) 起身任务以 `standup_success`（站起保持 1 s）终止回合，调度器误判为摔倒 FAULT → 新增 `success` 终止语义进 HOLD；(b) 起身 HOLD 判据要求关节回 HOME，但起身踏步策略站起后关节常停在非 HOME 位形（home_err 20°+），导致永远卡到 8 s 超时 → 起身 HOLD 与行走起步判据均改为"直立（倾角≤10°）且静止（joint_speed<0.5）"，不再要求 HOME。新增 `hold_policy`：进 HOLD 后自动交接 `walk_bidir`（起身回合结束后不能再 step，站稳由行走策略零命令承担）。[实测·GPU 无头 ×5] 起身→HOLD→自动交接→walk HOLD→0.4 m/s 前进 2.5 s：**5/5**，机身前速 0.25–0.47 m/s，倾角 0.3–5.6°。[实测·浏览器] 真实点击"躺姿起身"14 s 后截图：状态 `hold`、策略 `walk_bidir`、倾角 2.14°、站立姿态正确。已知：HOLD→切换 walk 需约 3 s 构建新环境（CUDA 编译），用户会感知短暂停顿；Playwright 的 `fill+Enter` 不触发 Viser 滑块事件（服务端 `set_speed` 路径已单独验证正常），真人拖动不受影响。单元测试 **9/9**。
- 2026-12-01 **用户问："FAULT 后机器人动作为什么会停住"→ 发现并修复卸力语义缺口**。原实现 FAULT/relax 时 `host.close()` 关闭整个仿真环境，之后不再推进物理——机器人在失稳瞬间**定格**，不是倒下。真机 robotd 的卸力是 `torque_off`，机器人应物理瘫倒，这是有物理后果的动作，仿真里被我用"关环境"代替了。修法 [实测]：BAM 执行器无扭矩开关，但 `sim.wp_model.actuator_gear` 可在运行时置零（`warp` 数组 `assign(zeros)`），电机力矩 = gear × ctrl = 0，`qfrc_actuator` 立即归零（0.15→0.000），物理照常推进。新增 `ActionRuntime.torque_off()/torque_on()/limp_step()`；`limp_step` 绕过 `env.step()` 直接推 `sim.step()+scene.update()`（卸力后机器人倒地会触发 `fell_over` 终止，`auto_reset=False` 下再 step 会抛 RuntimeError）。`sim_runner` 区分两种无策略态：`_limp=True`（relax/FAULT 后，断扭矩推进物理）与 `_limp=False`（`reset_fallen` 后，保持姿态库初态不动）。[实测·GPU 无头] relax 后瘫倒曲线：0.1 s 倾角 6.6° → 0.5 s 81.5° → 1.5 s 90.6° 静止；行走中 1.2 m/s + 2 rad/s 极限转向 8.4 s 触发 `HOLD 失稳持续 1 s` FAULT → 0.1 s 33° → 0.5 s 76° → 1.5 s 静止 77.6°，环境保持加载；之后 `reset_fallen` 姿态保持不动、再次起身 0.47° 站稳。[实测·浏览器] 真实点击"卸力"2.5 s 后截图：状态 `idle`、倾角 82.85°、鸭子侧躺于地面。FAULT 后仍需点"卸力"复位才能发起新请求。
- 2026-12-01 **用户要求交互重构（v2，摇杆驱动，连续流程）**："进入界面默认站姿；最大速度（−0.4, 1.2）与最大转向（−2, 2）可调、初始 0；加摇杆控制方向与速度、不超过设定；倒了自动起身回到站姿、回到站姿后才能进入可移动状态；去掉 躺姿重置/躺姿起身/开始走/停下/卸力 五个按钮"。实现：`dispatcher.py` 重写为 `STAND ⇄ MOVE`（**同一行走策略，站姿 = 零命令保持，站↔走不切换环境**）+ `RECOVERING`（倒地自动起身）+ `FAULT`；`sim_runner.py` v2 启动即加载行走环境到 HOME；`viser_app.py` v2 两个上限滑块 + 两轴摇杆 + 单个"卸力 / 复位"按钮。摇杆→速度：前推满 = |max_vx|，后拉满 = |max_vx|×(0.4/1.2)（倒车按行走策略验收范围等比缩小），上限 0 时摇杆无效。[实测·GPU 无头] `joystick` 场景：站→走 0.6（0.74 m/s）→回零 133 步回站→倒车 −0.27→回站→走+转→回站，全程单环境；`fall_recover`：强制摔倒 85°→1 帧检测→95 步自动起身回站 1.22°→摇杆再推 0.69 m/s→回站；`relax_reset`：瘫倒 93°→复位→站姿 2.2°；40 s 连续运行跨 20 s 回合边界两次无异常。单元测试 8/8。**自测抓到三个真 bug**：(a) 倒地阈值初设 40° 把起步前倾 14° 误判为倒地 → 对齐训练 `fell_over=bad_orientation(70°)`；(b) `recover_from_fault` 走 `_load` 同名早退、环境未重建 → 区分 migrate 语义；(c) **行走环境回合 20 s（1000 步）`time_out` 终止被当作倒地**，起身后 20 s 再终止，`walk⇄standup` 无限乒乓、每轮重建环境 3 s 阻塞 GUI——无头短测从未跑满 20 s 故未暴露；修法：宿主在 `time_out` 时把 `episode_length_buf` 清零滚动续期，runner 只把非 time_out 终止当异常。[实测·浏览器] 连接 26 s 后截图：站姿 1.88°、状态 `stand`、面板含两个上限滑块（初始 0）、两轴摇杆、单个卸力按钮。已知：摇杆回零后行走策略按训练斜坡约 2 s 减速停稳再回 `stand`；in-app browser 截图表面偶发空白（DOM/离屏渲染均正常）。
- 2026-12-01 **用户要求摇杆做成手游摇杆模式**（参考图已归档 `docs/photos/joystick-reference-20261201.png`；用户澄清：不是要红色，是手游常见的二维摇杆交互）。[实测·Viser 1.0.30 能力边界] ① `add_vector2` 只是两个数字输入框、无拖动区，不是摇杆；② `add_html` **不执行 `<script>`**（探针：注入 `<script>` 后 `window.__PROBE_OK__` 未置位、文本未变），故无法在面板里嵌入可交互控件；③ 服务端无 `on_message` 类浏览器→服务端自由消息通道（`ViserServer` 公开 API 仅 `on_client_connect/disconnect`）。结论：**Viser 面板内做不了手游摇杆**。待用户决定：独立网页摇杆（WebSocket 回传，与 Viser 并排）或其他方案。
- 2026-12-01 **用户决定弃用 Viser，改为 three.js 独立网页操作台**。用户问"能不用 viser 么 / viser 有啥用"、"three.js 能正确表现 mujoco 仿真过程么"，答复：Viser 在此只做一件事——把 `sim.data` 的 `xpos/xquat` 渲染成 3D 画面，其前端本身就是 three.js；three.js 直接渲染与 Viser 同源同法，表现相同且少一层中转、渲染帧率与 50 Hz 仿真解耦。物理永远在 MuJoCo，渲染器只负责画。已知三个坑（均已踩过）：读 `sim.data` 不读 `sim.mj_data`（静态模板）；mesh 挂刚体节点保留局部偏移、每帧只更新刚体位姿；body 索引 `0=world,1=terrain,2=trunk_base` 按名查。three.js 特有：MuJoCo Z 向上、three.js 默认 Y 向上，设 `camera.up=(0,0,1)` 或整体绕 X 轴转 −90°。目标：**单页面**操作台 = three.js 画面 + 手游摇杆（按住拖动/松手回中/触屏）+ 两个上限滑块 + 卸力/复位 + 状态显示；Python 服务端 WebSocket 推送每帧 17 刚体位姿（119 浮点）。Viser 代码保留（`viser_app.py`，训练仓 Play 仍用 Viser），运控操作台不再依赖。
- 2026-12-01 **three.js 独立操作台完成并自测通过**。新增：`motion/export_glb.py`（全碰撞模型 → GLB：按 MuJoCo 刚体树建 node，body 节点扁平挂根**不写 body 间偏移**、geom 子节点保留局部偏移，网页每帧用 `xpos/xquat` 写 body 节点；38 个 mesh 共享、16 种材质、10.4 MB）；`motion/console.py`（标准库 HTTP 服务 `web/` + `websockets` 双向通道 + 50 Hz 仿真线程）；`motion/web/index.html`（three.js 0.160 CDN，`camera.up=(0,0,1)` 适配 MuJoCo Z 向上，GridHelper 绕 X 转 90°；手游摇杆用 Pointer Events：按住拖动、到边界停、松手回中、支持触屏；两个上限滑块；卸力/复位；状态面板）。协议：服务端 60 Hz 推 `{bodies:[name,x,y,z,qx,qy,qz,qw]×15, state, policy, tilt, speed, reason}`，网页发 `{joy|x,y}`/`{limits}`/`{relax}`；**最后一个客户端断开时摇杆自动归零**（断线=松手）。[实测] 自测抓到并修复：① 推送的 body 名带 mjlab 运行时 `robot/` 命名空间而 GLB 没有 → 服务端去前缀；② `snapshot()` 持锁与仿真线程抢锁，WebSocket 推送跌到 0.7 Hz → 改无锁读 + 两次批量 `cpu()` 拷贝 → 53 Hz；③ **仿真 tick 实测 78 ms（≈13 Hz）**：分解为 4×裸 `sim.step` 3.9 ms、`scene.update`×4 12 ms、**reward_manager 20 ms**、obs 9 ms、sense 3 ms 等——单环境 mujoco_warp 的 kernel 启动开销主导；调度不算奖励，运行时把 `reward_manager.compute` 置 no-op → 31 ms，服务端实测 **35–46 Hz**（目标 50，仿真时间流速约 0.7–0.9×，已知限制）；④ glTF 材质须挂在 mesh primitive 而非 node（首次导出全灰）→ 按 (mesh, material) 组合建 primitive；⑤ GridHelper 默认 Y 向上会竖着 → 绕 X 转 90°。[实测·浏览器] WebGL 画布导出：站姿、配色正确（白头壳/黄喙/黄脚/深灰关节）、地面水平；模拟摇杆推 80% 向前 4 s：圆点上移、`stand→move`、前速 0.532 m/s；松手圆点回中。in-app browser 对 WebGL 页面截图超时，故用页面内 `__snapshot()`（`preserveDrawingBuffer` + 缩放 JPEG）导出画面。入口 `python -m mjlab_duck.motion.console --port 8091`，页面 `http://127.0.0.1:8091`。
- 2026-12-01 **用户反馈："面板功能丢了、镜头没跟机器人、摇杆没反应"→ 修复并加日志**。根因 [实测]：行走任务的 `reset_base` 带训练用随机位置扰动，机器人启动在 **(4.2, 2.0)** 等离原点数米处，而相机固定在原点 → 打开页面画面就是空的；推摇杆后机器人在远处走（服务端日志确认 `joy` 消息到达、状态 `stand→move`、前速 0.53→0.81 m/s），用户看不到，表现为"没反应"。修法：① `_all_collision_cfg` 把 `reset_base` 的 `pose_range` x/y/yaw 清零，启动位置固定在原点 [实测 (0,0,0.123)]；② 新增**镜头跟随**（`updateFollow`：相机与 `controls.target` 随机身平移，保留用户旋转/缩放；面板"镜头：跟随/自由"切换按钮）[实测 按住行走 6 s 机器人走 1.03 m，`target` 距机器人 XY 0.000]；③ 服务端加节流输入日志 `DUCK_INPUT joy/limits/relax` 便于排障。Viser 自带的 Dev Settings / Scene tree / Save Canvas 等调试面板为 Viser 内置功能，操作台不复制（three.js 页面保留拖动旋转、滚轮缩放）。已知：视角为侧向平移跟随，非第三人称尾随。
- 2026-12-01 **用户要求地表无限大**。实现：弃用 `GridHelper`，改为一块 2000×2000 的 `PlaneGeometry`（XY，Z 向上）+ `MeshStandardMaterial.onBeforeCompile` 注入片元着色器：按**世界坐标**画两级格线（5 cm 细格、25 cm 主格，`fract` 到最近格线距离 + `smoothstep` 抗锯齿），按到相机的水平距离 10→25 m 淡出；每帧把平面平移到相机 XY 正下方。因格线以世界坐标计算，平面随相机移动时格线"钉"在原处，视觉上无边界；保留光照与接收阴影。[实测·WebGL 画布导出] 网格延伸至画面尽头、远端平滑淡出、无边界线、亮度均匀。注意：注入 `#include <common>` 的 JS 字符串必须用转义 `
`（单引号串不能跨行），heredoc 写入时会被展开成真换行导致语法错误——已用 Edit 工具修正。
- 2026-12-01 **用户反馈"设了上限摇杆也没用、镜头没把机器人放中间"→ 两个真 bug + 一个交互问题**（截图归档 `docs/photos/console-no-joystick-20261201.png`、`console-limits-set-no-move-20261201.png`）。(a) **页面 JS 语法错误**：我上一轮改 render loop 时重复声明了 `const _clock`，整个 module script 中断，页面不连 WebSocket（状态显示 `—`）——改网页后没做 JS 语法检查就交付，是本轮"没反应"的直接原因；已修并把 `node --check` 加入自测。(b) **镜头跟随用增量逻辑追不上远处的机器人**：首帧数据未到时 `robotPos=(0,0,0)` 就把 anchor 定在原点，之后机器人实际在 22 m 外（服务端长跑、之前摇杆推出去的），增量跟随永远追不上；改为**绝对位置平滑追踪**（`target += (robotPos − target) × k`，时间常数 0.17 s），并以 `_robotSeen` 门控真实数据到达后才启动。(c) **服务端长跑后机器人在天边**：最后一个客户端断开时自动 `recover_from_fault()` 复位到原点站姿。[实测·GPU/WS] 摇杆推满 5 s：`states=[stand,move]`、从原点到 (0.99,0.95)、速度 0.98 m/s；断线复位日志 `robot reset to origin` 后位置 (0.00,0.00)；页面内推摇杆：`stand→move`、前速 0.37、机器人 (0.15,−0.01)、target (0.12,−0.01)、滞后 0.027 m；导出画面机器人居中、迈步中。交互说明：上限初始 0 时摇杆无效（用户要求），按钮文案改为"镜头：跟随中（点击切自由）"/"镜头：自由（点击回机器人）"，初始绿色=跟随中。
- 2026-12-01 **用户在 Chrome 仍报"不能动、镜头没跟"，并点破根因："多窗口连同一后端，是不是只有一个生效"**（截图归档 `docs/photos/console-chrome-stand-20261201.png`）。[实测] 服务端只有一个机器人/调度器；多个 WebSocket 客户端时**摇杆消息谁后发谁覆盖**（`self.joy = …` 直接赋值），状态广播给所有窗口——我在 in-app browser 测试时推摇杆，用户的 Chrome 就"自己动了"；用户推时我的窗口若在发，就被覆盖；且我的 probe 连接断开时误触发"最后客户端离开→复位"（判断时 `self.clients` 时序不准），把用户的上限清成 (0,0)、机器人拉回原点。另 [源码核验] 用户日志里摇杆推法为 `(0.15, 0.99)`（主要想转向）而转向上限为 0，前进分量 0.15×0.6=0.09 m/s 几乎不动——属设计（上限独立）。修法：**单操作者语义**——每个连接分配控制权，最后连接者接管；非操作者窗口只读（画面/状态可看，摇杆/滑块/按钮禁用并显示"另一窗口正在操作"），其输入被拒并回 `error`；操作者离开时控制权交给剩余窗口中最早连的（`hello controller=true`），避免"只剩一个窗口却只读"；真正无客户端时才复位。[实测·双客户端协议测试] A 连=操作者；B 连后 A 变只读、B 接管；A 发摇杆→`另一窗口正在操作，本窗口只读`；B 推→`stand→move`；B 离开后 A 收到 `controller=true`，推摇杆 `stand→move`、0.67 m/s。顺带修复 broadcaster 残留的 `data` 未定义（NameError 致服务退出）。
- 2026-12-01 **用户仍报"机器人没在镜头中间"→ 真因是画布 CSS 尺寸**。只读用户标签（不接管、不发输入）：`target=(1.751,0.008)` 与 `robot=(1.751,0.008)` XY 完全重合，跟随逻辑正确；但 `canvas CSS=[2132,1852]` 而 `innerWidth/Height=[1066,926]`、`dpr=2`——`renderer.setSize(w,h,false)` 不更新 canvas 的 CSS 宽高，`#view` 只设了 `inset:0` 没设 `width/height:100%`，canvas 以像素尺寸（×dpr）当 CSS 尺寸，在 dpr=2 的屏上**画布是窗口的 2 倍大，右下 3/4 被裁掉**：机器人在真实视口中心，但在用户看到的窗口里偏向右下——与截图一致。此前自测环境 dpr=1 故未暴露。修法：`#view { width:100%; height:100% }`，CSS 尺寸始终跟视口。[实测] 修后 `canvas CSS=[1280,720]=inner`（dpr=1 环境）；高分屏需用户刷新确认。注意：`claimTab` 用户标签后 `close` 会关掉用户页面，已改为重新打开并 `markDeliverable`。
- 2026-12-01 **用户报"推摇杆机器人不动、画面不刷新、过一会闪到位置"**。排查 [实测]：服务端仿真 24 Hz 稳定、`state=move`、摇杆消息到达；页面用 `dispatchEvent` 按住 6 s 机器人平滑前进 0.125→0.936 m、跟随滞后 0.04 m，60 fps、位置更新 200 次/6 s——**自动化路径下复现不了卡顿**。真实鼠标（`cua.drag`）那次只推了 250 ms 就松手，行走策略斜坡未起，位置 0.00→0.01 属正常。未排除：(a) 仿真 24 Hz ≈ 真实时间 0.5×，用户体感"没动"；(b) 真人鼠标按住期间浏览器进入原生选择/拖拽态阻塞重绘（自动化不触发）。已做防御：全局 `user-select:none / -webkit-user-drag:none / -webkit-touch-callout:none`，`document` 级 `dragstart/drop/contextmenu` 阻止，摇杆 `pointerdown/move` 加 `preventDefault`，`lostpointercapture` 与 `window` 级兜底跟随；摇杆 pointer 事件环 `window.__joyEvents` 供排障。**面板新增"画面 fps"与"数据 Hz"实时显示**——卡顿时可直接看出是渲染层还是数据层停了。跟随时间常数 0.17→0.08 s。待用户复现时读这两个数。
- 2026-12-01 **用户指示"你得想办法自己在客户端采集到数据"**（此前靠自动化模拟复现不了真人操作的问题）。实现**客户端诊断记录器 → 服务端落盘**：网页每 100 ms 采一行（渲染 fps、收到状态帧 hz、帧间最大抖动、端到端延迟、机器人/相机位置、knob、状态），整页所有 pointer 事件（down/move/up/cancel/capture，含 pointerType 与目标元素）原样记录，`window.error` 记录；每秒批量 `{type:'diag'}` 回传，服务端追加写 `training/logs/console-diag.jsonl`（任何窗口可发，只读窗口也记）。服务端状态帧带 `srv_t` 供客户端算端到端延迟。[实测·链路自检] 落盘正常（23 批 29 行，UA/dpr/视口随批记录）；**已抓到线索：某秒 `hz=24`、帧间最大间隔 573 ms**（其余秒 20 ms 左右）——WebSocket 推送存在间歇性半秒级停顿，与用户描述"画面不刷新、过一会闪到位置"一致；待用户在真实鼠标下操作后读该文件定位。
- 2026-12-01 **用户真实操作后诊断数据（`console-diag.jsonl`，1473 行/100 s，鼠标）定性两个问题**。(1) **卡顿 = 数据帧停顿而非渲染停顿**：操作期间 fps 恒 59–61，但 hz 从 50 跌到 18–40、帧间最大间隔 20→130–240 ms，且**只在推摇杆时**发生。根因：摇杆 `pointermove` 每条都 `ws.send`（鼠标拖动每秒上百条）挤占服务端 asyncio 事件循环，60 Hz 广播被拖慢。修法：摇杆发送节流 ≤30 Hz（尾值定时补发）。(2) **"操作方向和移动方向是反的"**——拆成两个真因：① 转向符号错：`Joystick.y` 文档"+右转"但直接乘成 wyaw，而正偏航率是逆时针（左转），推右实际左转；`_scale` 对 y 取负修正 [无头实测 从 yaw=0 推右 Δyaw=−74.9°、推左 +74.2°]；② **相机是斜 45° 调试视角**（(0.55,−0.55)），机器人沿机身 +x 前进时在画面里斜着走，体感"推上却往右上"；改为**第三人称尾随**：相机在机器人正后方 (−0.70, 0, 0.36)。另发现：**行走策略不原地转**（`target_speed==0` 时 yaw 被强制 0），纯转向输入等于无输入——需边走边转；转向灵敏度偏高（wyaw 1.5 rad/s 时约 40°/s）。单元测试断言随符号更新，8/8。
- 2026-12-01 **A3 部分完成**。[实测] 宿主机制本身通过：五动作在全碰撞模型下全部构建并推理（sitstand 的 `seat_ground_contact` 传感器改按 subtree 匹配 `upper_leg_*`，因 `hip_seat_collision_*` 只在行走模型存在；该传感器只喂奖励）；跨环境状态迁移关节/速度/根位姿/根速度四项差全 0（需 `write_data_to_sim` → `sim.forward()` → `robot.update(0)` 刷新缓冲）。**但 `3f457e/model_100` 在宿主内 CPU/GPU 各 0/4 起身失败**（原生 Play 配置零修改同样 0/4，排除宿主改坏）——现据上一条核对，该权重属**已归档的 Standup 任务**，失败原因不是宿主问题。注册表 A1 版三个槽（`standup`/`walk_bidir`/`sitstand`）错选为原代权重，待按确认后的清单重写。

## 提交

- 2026-12-01 用户要求"提交"。训练仓 `b66067e`（feat: 模拟运控操作台——收录策略的摇杆驱动调度与 three.js 可视化），只含本任务 20 个文件；工作区另有前滚翻等他人改动未纳入。主仓本次提交 spec、索引、调研节与 5 张截图登记。推送状态见收尾报告。

## 后续批次：其余四个收录动作的全碰撞 A/B（2026-12-01）

用户要求"继续增加其它的动作"。上机前对注册表中禁用的 4 条做 A/B：同一 Play 配方、同一权重，仅机器人模型不同（原始行走模型 vs 宿主的 `standup_spec` 全碰撞），各跑 5 s。[实测·GPU 无头，单次]

| 动作 | 原始模型 | 全碰撞宿主 | 结论 |
|---|---|---|---|
| `sitstand` 坐站 `ec5d20/300` | `set_target(1)` 3 s 后倾角 **0.0°**（坐稳，root z 11.5→6.6 cm）；`set_target(0)` 回起 29.9° 未摔 | 倾角 **73°，95 步 `fell_over`** | ✗ 全碰撞下不可用 |
| `march_speed` 变速踏步 `05763c/849` | 命令 +0.6 m/s，5 s **+1.39 m**，倾角≤4.2° | 同命令 **−0.45 m**（后退），倾角≤3.9° | ✗ 方向反，待查 |
| `march` 抬头踏步 `84ea4c/199` | 原地，倾角≤17.7° | 原地，倾角≤16.8° | ✓ 可用 |
| `march_lowhead` 低头踏步 `07ce14/0` | 原地，倾角≤13.4° | 原地，倾角≤15.8° | ✓ 基本可用 |

[源码核验] sitstand 接口：`SitStandCommand` Play 配置 `manual=True`，`set_target(0=HOME, 1=SIT)` 直接写 `_command`，`_update_command` 在 manual 下不跑课程。验收记录（`ec5d20/seat-300-full-42.json`：3300 tick 三周期 passed）用的是原始模型，与 A/B 一致。

[推断] 这是方案阶段预判的"行走系策略在全碰撞模型下行为改变"风险的实测结果：坐站的坐下序列依赖训练时"仅 `hip_seat_collision_*` 大腿外壳着地"的接触几何，换成全碰撞后躯干/腿外壳全部参与接触，几何不同导致前倾摔倒。两个原地踏步动作不依赖地面接触面变化，所以不受影响。

### 用户纠正方向：切换不能重建环境（2026-12-01）

用户指出："不能换 mujoco 环境，这个在真机不可能实现，现在的目标是做模拟运控的逻辑，后面需要迁移这个逻辑去真机"；"如果策略端网络不支持切换，就用运控层的逻辑想办法，如果没有办法，必须调整策略，就提出策略端调整的需求给我"。此前"关环境→建新环境→迁移状态"（约 3 s）是仿真特例，无真机对应物，**方向性错误**。

**最初的运控层实验（后续已接入操作台，见交付结果）**：单一物理世界 = 宿主 env（行走任务配置）把**所有策略**的 actor 观测组、私有命令项（按 `<策略>__<原名>` 命名空间化，解决 march 的 `twist`=TurnInPlaceVelocity 与 walk 的 `twist`=BidirectionalTurn 同名异义）、私有奖励配置并入同一 env_cfg；events 不并入（standup 的 `set_ground_state` 会把 reset 变躺姿，实测 tilt 91°）。每策略的动作处理器（`JointPositionAction` / march 的 `PostureReferenceAction`）用宿主 env 实例化；`switch()` 把 action_manager 里 `joint_pos` 项的 `process_actions/apply_actions` 重定向到新策略处理器、共享 `_raw_actions`（供 `last_action` 观测）、`episode_length_buf` 清零一帧（触发各观测项的回合起点参考重置）、`env_origins` 平移到当前位置（`march_planar_state` 相对原点）、处理器与私有命令项 `reset()`。[实测] 一个 env 同时持有 4 套观测组（walk 66 / standup 73 / march 65 / lowhead 61）、13 个命令项并存，构建 6.3 s；切换本身零物理成本。

**初次直接切换（历史样本）**。早期报告列出五个方向，次数分别为 3/6、4/6、2/5、1/1、0/1。各策略关节姿态样例有差异，早期报告将 actor 原始动作解释成实际目标角，并把重训写成必要条件。实际动作解释、全六方向数据和操作台复测见[交接评审](交接评审.md)。

**当前进展**。训练仓工作区的操作台已采用单世界交接，原三套直立策略权重冻结。六方向统一按限时交权、接管五秒、倾角和可执行关节目标变化验收。逐方向状态见[交接评审](交接评审.md)。坐站和变速方向另见[需求单](retrain-brief.md)。

行走和两种踏步沿用单世界全碰撞方案。坐站全碰撞和变速踏步方向属于独立任务，其状态见[需求单](retrain-brief.md)。
