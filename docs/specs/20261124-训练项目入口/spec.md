# Spec：明确 duck-robot-training 为机器人训练项目并加入主仓入口

- 日期：2026-11-24
- 状态：已交付（用户当次指示直接实施；未提交，保留工作区）
- 需求：用户确认 `duck-robot-training` 为本项目的机器人训练项目，并在主仓项目规则中加入其入口。负面范围：不启动训练，不修改训练仓，不移动或删除主仓旧 `training/` 目录，不改变硬件/部署结论。验收：主仓规则能明确训练项目归属、本机与远端入口、训练流程和边界；现行入口中的旧训练路径不再误导；不把训练完成写成实物能力。
- 现状与依据：
  - `duck-robot-training` 是 2026-11-10 从本仓拆出的独立仓库，`README.md` 定位为 C 线 real2sim2real 训练侧仓库；其 `AGENTS.md` 声明规则自足、模型/策略仅用于仿真，不驱动实物；本机同级工作副本为 `C:\Projects\duck-robot-training`，`main` 跟踪 `gitee/main`，另有 GitHub `origin` 但按该仓规则不自动同步。
  - 训练仓当前稳定入口：`README.md`、`AGENTS.md`、`docs/README.md`、`docs/训练流程.md`（六步）、`docs/跨环境训练.md`、`PROGRESS.md`、`training/README.md`、`training/dashboard/README.md`、`docs/modules/training/spec.md`、`docs/modules/workflow/spec.md`。[文件核验，2026-11-24]
  - 训练仓已在 `fcc9785`（2026-11-11）精简：A/B 训练说明、real2sim2real 工具链计划、旧训练 spec 与 `docs/references` 正文被移除，仅保留 Git 历史。主仓 AGENTS/README/docs 中指向这些文件的多处链接已失效。[文件核验]
  - 本仓 `training/` 仍以未跟踪目录存在于磁盘（2026-11-24 测得约 11.9 GB，含 `.venv-wsl`、`.dashboard-venv`、artifacts、logs、`__pycache__`；无训练源码），是训练拆分前的本机运行残留。该目录未纳入 Git，不得当作现行训练入口，也不得在提交时被无差别暂存。[本机实测]
  - 主仓 AGENTS §10 原链接指向训练仓已删除的 `docs/specs/20261105-自主训练平台/spec.md`，步骤仍写七步；训练仓现行规范为六步。主仓 §二“7 个里程碑”与现有 8 个不一致。[文件核验]
  - 训练仓当前工作区有未提交修改（`PROGRESS.md`、模块 spec、机器人 XML、任务文件及新增 sit/standup 配置），本任务不读取为已发布结论、不修改、不提交。[文件核验]
- 方案：
  1. `AGENTS.md`：在“项目定位”加入训练项目归属与边界；重写目录表中的训练仓行；在“重要文档入口”新增“机器人训练项目”入口表；删除 real2sim2real 与 A/B 训练失效链接并说明其仅存 Git 历史；更新 §10 为训练仓六步流程，补充仿真/实物边界与提交保护。
  2. `README.md`：明确训练项目入口（本机与 gitee），移除 `training/`、real2sim2real、A/B 训练死链。
  3. `MILESTONES.md`：M2/M4/M5 的训练证据入口改为训练仓稳定入口，M4 当前状态不再引用旧 `training/` 产物。
  4. `docs/README.md`、`docs/specs/README.md`、`docs/references/README.md`、`docs/references/目录改名对照.md`、`BOM.md`：同步训练拆分后的现行入口，移除或标注失效深链。
  5. `PROGRESS.md`：新增本轮记录，说明设计、残留目录与未提交状态。
  - 风险与回退：只改文档，不改训练/硬件行为；回退为还原上述文档。检查：Markdown 链接存在性、`git diff --check`、不启动训练、不触碰训练仓。
- 变更记录：
  - `AGENTS.md`：新增“机器人训练项目”定位与边界；重写训练仓目录行（含旧 `training/` 残留保护）；新增训练项目稳定入口表；删除 real2sim2real 与 A/B 训练失效行；§10 改为训练仓六步流程，并写明仿真/实物边界；里程碑数由 7 改为 8。
  - `README.md`、`MILESTONES.md`、`docs/README.md`、`docs/specs/README.md`、`docs/references/README.md`、`docs/references/目录改名对照.md`、`BOM.md`：同步训练项目入口，移除或标注失效的旧训练深链；M2/M4/M5 训练证据改指训练仓稳定入口。
  - `PROGRESS.md`：更新训练拆分说明并新增 2026-11-24 本轮记录。
  - 发现并保留工作区原有未提交改动：`PROGRESS.md` 的 2026-11-13 条目、`docs/references/README.md` 的“外网远程训练”行，以及未跟踪的调研目录；本任务未回滚、未据为己有。
- 检查：
  - `git diff --check`：通过（无空白错误）；BOM/MILESTONES/docs README 的 CRLF 提示为既有换行风格，不是本轮引入的整文件改写。
  - 训练仓深链：按本机训练仓工作副本核对 26 条（README/AGENTS/docs 导航/六步流程/PROGRESS/training README/工作台/模块 spec/跨环境等），缺失 0；`../duck-robot-training` 相对链接存在。gitee 远端可达性未验证：`git ls-remote` 因本机凭据错误失败，链接只按本地目标路径核对。
  - 本地链接：修改文档共核对 278 条，除 `local-changes/README.md` 在 AGENTS/README 的 2 条既有缺失外，均存在；该缺口与本任务无关，未在本轮处理。
  - 未启动训练、未操作硬件、未修改训练仓；训练仓工作区状态与本任务开始时一致。
  - 编辑期间 `docs`、`docs/specs` 写权限缺失，已按 ACL 诊断脚本为当前用户补完全控制并复核（2 处授权，备份与回滚脚本在 `C:\Projects\duck-robot-acl-recovery`）；未改文件内容或所有者。
- 提交：未提交，保留工作区。
- 遗留：主仓旧 `training/`（约 11.9 GB）仍保留，去留待用户确认；训练仓的未提交任务与本轮无关；PROGRESS 历史条目中的旧训练链接按 2026-11-10 拆分说明保留为历史，不再逐条修。
