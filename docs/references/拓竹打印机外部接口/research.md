# 拓竹（Bambu Lab）打印机有没有 MCP / 外部接口，能不能直接调用打印

- 记录日期：2026-11-24
- 问题与范围：拓竹打印机是否存在官方 MCP、官方对外 API，以及是否存在可“直接下发打印”的第三方/社区通道；只做接口与授权现状调研，不含本机设备实测，不涉及采购与接线。
- 关联：路线 A 存档里的打印工程为 `microduck3D打印.3mf`（Bambu Studio 02.07.01.62 / P1S 预设），见 [路线 A 基线](../../route-a-baseline-20260928.md)。本专题只回答“接口有没有、怎么调”，不代表本机已有拓竹打印机或已完成打印。

## 结论摘要

1. **官方没有面向个人的 MCP**。截至 2026-11-24 未检索到拓竹官方 MCP 服务；社区项目也直接写明 “No official Bambu MCP exists”［社区自述，未本机验证］。
2. **官方有对外接口，但是企业/集群向的**：**Fleet Hub** 提供标准化 API（本地网络集群管控、对接 MES/ERP/PLM），需要在线申请**开发者授权**、签协议、签发客户端证书后才能拿到 API 文档与示例，商务入口 `devpartner@bambulab.com`［官方页面］。
3. **官方给第三方切片器的通道是 Bambu Connect**（桌面中转程序，接收切片文件），不是无头 API；文件交过去后仍需人在界面上确认打印［官方博客 + 社区项目描述］。
4. **“直接调用打印”在消费级机型上实际靠的是局域网私有协议**：MQTT over TLS 8883（上传/控制）+ 隐式 FTPS 990（文件），命令为 `project_file`（启动打印）/ `gcode_line`（任意 G-code）。这条通道自 2025 年授权控制固件起，**要求打印机处于 LAN Only + Developer Mode**，否则只能读状态、不能下发关键操作［官方博客 + 多个社区项目一致陈述］。
5. 现成可用的 MCP 都是社区实现，成熟度最高的是 npm 包 `bambu-printer-mcp` 与 Python 包 `unofficial-bambu-mcp`，两者都能“上传切片文件并启动打印”，前提同上（LAN Only + 开发者模式）。
6. 代价：开开发者模式会**断开拓竹云与 Bambu Handy**；局域网访问码（access code）是明文凭据；打印机 TLS 证书无法用公共 CA 校验，只适合可信局域网。

## 一、官方侧：有什么、没有什么

### 1.1 官方 MCP

- **没有找到官方 MCP 服务**。检索拓竹官网、Wiki、博客均无“官方 MCP”条目；社区 MCP 项目在 README 中明确写 “No official Bambu MCP exists — this is community tooling on the same local API Home Assistant / OrcaSlicer use”（[Eyalm321/bambu-mcp](https://github.com/Eyalm321/bambu-mcp)）。
- 证据等级：**检索未发现 + 第三方自述**，不等于“永远不会有”。结论按“截至 2026-11-24 无官方 MCP”使用。

### 1.2 Fleet Hub（官方唯一成体系的对外 API）

来源：[Fleet Hub 产品页](https://bambulab.cn/zh-cn/fleet-hub)、[Fleet Hub 开发者中心](https://bambulab.cn/zh-cn/fleet-hub/developer)（2026-11-24 抓取）。

| 项目 | 官方描述要点 |
|---|---|
| 定位 | 基于本地网络的**集群控制**系统，面向企业；离线运行，控制面板/遥测/实时视频限定在本地网络 |
| 集成方式 | “面向工业自动化的标准化 API”，提供即用型代码示例，可嵌入 MES / ERP / PLM |
| 开通方式 | 在线“开发者授权”→ 创建设备激活密钥 → 签发客户端证书 → 获取 API 文档与示例代码；需同意《开发者协议》《隐私声明》 |
| 安全 | 硬件信任根、安全启动、TEE、mTLS 双向加密通道、客户自持私钥 |
| 商务 | `devpartner@bambulab.com`；另有《Fleet Hub 技术白皮书》《安全白皮书》PDF |

**判读**：这是拓竹官方认可的“程序化控制打印机”的正规入口，但它是**企业/农场集成**产品：要申请、签协议、上证书、走商务，不是给个人 DIY 的一条 `pip install` 通道。本轮**未取得 API 正文**（需授权后才能看文档），所以“能不能单机直接下发打印”在 Fleet Hub 语境下仍是**待确认**。

### 1.3 Bambu Connect（面向第三方切片器，不是无头 API）

来源：[官方博客 2025-01-16](https://blog.bambulab.com/firmware-update-introducing-new-authorization-control-system-2/)、Wiki [Bambu Connect (beta)](https://wiki.bambulab.com/en/software/bambu-connect)（Wiki 正文本轮未取到，只有标题与搜索摘要）。

- 官方说法：第三方切片器（如 OrcaSlicer）不再能使用 Bambu Studio 的网络插件 API，改用 Bambu Connect 作为“传文件 + 启动打印”的替代客户端；通过 Wiki 里的 file-transfer / URL Scheme 方式调用。
- 实际形态是**桌面 GUI 程序**：收到的切片文件由人确认 AMS 映射后点“打印”。社区 MCP 的对应描述是 “opens it in Bambu Studio (or Bambu Connect) ready to print: you check the AMS mapping and press Print”（[unofficial-bambu-mcp](https://github.com/danielefinocchiaro/unofficial-bambu-mcp)）。
- 所以：**Bambu Connect 不是“直接调用打印”的自动化接口**，是“把文件送到人面前”的合规中转。是否支持完全无交互的启动，本轮未取证，按**待确认**处理。

### 1.4 授权控制系统与开发者模式（决定“能不能调”的开关）

来源：[官方博客](https://blog.bambulab.com/firmware-update-introducing-new-authorization-control-system-2/)（2025-01-16，含 01-17/01-20 更新）、[启用开发者模式 Wiki](https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode)（正文未取到，页面存在）、[启用 LAN 模式 Wiki](https://wiki.bambulab.com/en/knowledge-sharing/enable-lan-mode)。

官方博客明确列出：

- **需要授权**：绑定/解绑、远程视频、固件升级、**发起打印（局域网或云端）**、运动系统/温度/风扇/AMS/校准等控制。
- **不需要授权**：打印机状态上报（例如 Home Assistant 的 MQTT 状态推送）、**用 SD 卡启动打印**、列表之外的一般操作。
- 首批 X1 系列固件 **01.08.03.00 及以上**；P/A 系列后续推送（社区记录为 2025-06 起）。
- 对第三方软件/配件：升级后“只能监控打印进度与状态”；官方建议不想被限制就**留在旧固件**，或走 Bambu Connect，或联系 `devpartner@bambulab.com`。

后续社区维护的兼容性表把“开发者模式”写成实际逃生通道：

| 能力 | 云端连接 | LAN Mode + Developer Mode |
|---|---|---|
| 读传感器 | ✅ | ✅ |
| 控制（温度、暂停、轴运动等） | ❌ 仅剩腔体灯 | ✅ |
| Bambu Handy / 远程监控 | ✅ | ❌ |

来源：[ha-bambulab README](https://github.com/greghesp/ha-bambulab)（当前版本）；其列出的限制起始固件为 X1C 01.08.05.00、P1 01.08.02.00、A1 01.05.00.00，与官方博客的 01.08.03.00 不完全一致，**具体版本号待确认**（可能是 beta 与正式版差异）。

多个独立项目对“开发者模式会关掉云和 Handy”这一点说法一致（`bambu` CLI FAQ、`unofficial-bambu-mcp`、`ha-bambulab`），但**本轮无本机实测**，按“社区一致陈述”采信。

### 1.5 其他官方软件

- **拓竹农场管家 / Bambu Farm Manager**：官方多机管理（Windows 客户端 + 服务器，同一局域网，客户端仍需联网激活）；PrintStash 的对照文章称其**不需要开发者模式**（[PrintStash，2026-08-03](https://www.printstash.org/zh-cn/blog/bambu-lab-de-zi-tuo-guan-da-yin-nong-chang-guan/)）。它是成品软件，不是给外部程序调的 API。
- **Bambu Cloud**：App/Studio 内部云协议，官方**未公开**个人可用的云 API；社区通过逆向实现（ha-bambulab 的云模式、pybambu 等），稳定性与合规性无保证［推断，依据是官方从未发布该 API 文档］。

## 二、社区侧：协议层与现成 MCP

### 2.1 局域网协议（所有社区工具的共同底座）

| 通道 | 端口/方式 | 用途 | 来源 |
|---|---|---|---|
| MQTT over TLS | 8883，用户名 `bblp`，密码 = 打印机屏幕上的 access code | 状态推送、`project_file` 启动打印、`gcode_line` 任意 G-code、暂停/恢复/取消 | [bambu.local](https://github.com/drkostas/bambu.local)、[bambu CLI](https://voska.github.io/bambu/)、[bambu-printer-mcp](https://github.com/DMontgomery40/bambu-printer-mcp) |
| 隐式 FTPS | 990 | 上传/列举/删除打印机存储上的 `.3mf`、`.gcode.3mf` | 同上 |
| 相机 | P1/A1 系列 TCP 6000（JPEG 流）；X1/H2/P2S/X2D 走 RTSP（需开 “LAN Only Liveview”） | 抓图 | bambu-printer-mcp、ha-bambulab |
| 发现 | SSDP，UDP 2021 | 局域网发现打印机（型号/序列号/IP） | bambu-printer-mcp（`counterpart_discover_printers`） |

安全提示（社区原文）：打印机证书无法用公共 CA 校验，连接只防被动窃听，**必须在可信局域网内使用**（[bambu.local](https://github.com/drkostas/bambu.local)）。

### 2.2 现成 MCP 服务对比

| 项目 | 语言/分发 | 能否直接启动打印 | 备注 |
|---|---|---|---|
| [bambu-printer-mcp](https://github.com/DMontgomery40/bambu-printer-mcp)（DMontgomery40） | TypeScript / npm，stdio + Streamable HTTP | 能：默认 LAN 直连，FTPS 上传 + 按机型选 MQTT 命令；支持暂停/恢复/取消、跳过对象、AMS RFID 自动匹配、腔温/风扇/灯、AMS 烘干、抓图、HMS 诊断、切片（调 BambuStudio/Orca/FULU CLI） | 目前最完整；覆盖 A1/A1 mini/A2L/P1P/P1S/P2S/X1/X1C/X1E/H2 系列/X2D；GPL-2.0 分支 |
| [unofficial-bambu-mcp](https://github.com/danielefinocchiaro/unofficial-bambu-mcp)（danielefinocchiaro） | Python / PyPI（`uvx unofficial-bambu-mcp`），MIT | 能，但**仅在 LAN Only + Developer Mode**；云模式下只读状态 + 交给 Studio/Connect 人工点打印 | 强在“工程文件”侧：建项目、摆放、切割、涂色、校准塔、切片、预览、风险检查（87 个工具）；P1S + 双 AMS 真机验证 |
| [bambu-mcp](https://github.com/Eyalm321/bambu-mcp)（Eyalm321） | TypeScript / npm | 能（`bambu_print_file`，另有 `bambu_gcode` 裸 G-code 逃生口） | 轻量；P2S 的启动载荷“尚未在真机确认”，作者自己标注了风险 |

非 MCP 但同一层的工具：`bambu` CLI（Go，单二进制，含切片/预检/上传/监控，`--confirm` 强制人工确认，[文档](https://voska.github.io/bambu/)）、`bambu.local`（Python 库，最小实现）、[bambuddy](https://github.com/maziggy/bambuddy)（自托管农场管理，AGPL，带队列与调度）。

### 2.3 固件侧的“拒绝”长什么样

`bambu` CLI 把“开发者模式没开”做成了稳定退出码：**6 = forbidden (Developer Mode off)**，并写明“自 2025 年 1 月授权控制固件起，打印机会拒绝未签名的第三方命令”（[FAQ](https://voska.github.io/bambu/)）。这条比“能不能连上”更有用：连得上但下发被拒，就是授权门在挡。

## 三、“直接调用打印”的三条可行路径

| 路径 | 前置条件 | 能做什么 | 代价/限制 |
|---|---|---|---|
| **A. 社区 MCP + 局域网**（推荐自用） | 打印机与运行 MCP 的机器同局域网；打印机开 **LAN Only + Developer Mode**；拿到 IP / 序列号 / access code | 上传切片好的 3MF → 启动打印 → 监控/暂停/取消/跳对象/抓图，可被 AI 或脚本全自动调用 | 断云、断 Handy；access code 明文凭据；固件策略可能再变 |
| **B. 官方 Bambu Connect 中转** | 升级到含授权控制的固件；装 Bambu Connect | 第三方切片器把文件交给 Connect，**人确认后**打印 | 不是无头自动化；需要人工点一下 |
| **C. 官方 Fleet Hub API** | 企业身份、开发者授权、协议、客户端证书、商务对接 | 集群级 API 集成（MES/ERP/PLM），本地网络 | 门槛与成本最高；API 正文需授权后获取；个人用户不适用 |

补充：**不开开发者模式、又要保留云与 Handy** 的话，第三方程序只能读状态（温度、进度、AMS、HMS），打印必须落到 Studio / Handy / Connect / SD 卡——这正是官方博客写的“升级后只能监控”的状态。

## 四、限制与风险清单

1. **固件策略可变**：2025-01 首发 X 系列，2025-06 推到 P/A 系列；官方明说“未来所有机型标配授权控制”。任何“现在能调”的结论都要带固件版本。
2. **开发者模式是全局开关**：开了就没有云、没有 Handy 远程；不适合“既想手机远程看、又想脚本控制”的场景。
3. **凭据与网络**：access code 等同打印机密码；TLS 证书不可公信校验；不要暴露到公网。
4. **无人值守风险**：直接下发打印意味着热床/喷嘴/运动都无人确认；社区工具普遍要求 `--confirm` 或二次确认码，MCP 场景下建议保留人工闸门（尤其首次跑新文件）。
5. **机型差异**：AMS 映射字段、双喷嘴（H2D/H2C/X2D）的外挂料盘编号、相机协议都分机型；A1/P1 与 X1/H2 不是一套。
6. **切片参数漂移**：CLI 切片对预设继承敏感（bambu CLI 与 bambu-printer-mcp 都专门处理了 preset flattening）。本项目的 3MF 自带 P1S 预设，走“项目文件直传”比“STL 重新 CLI 切片”稳。
7. **法律/合规**：2025-2026 年拓竹与 OrcaSlicer 分支、AGPL 的争议仍在演进（[It's FOSS，2026-06-09](https://itsfoss.com/news/bambuddy-self-hosted-bambu-lab-alternative/)）；自用自动化与再分发是两件事。

## 五、与本项目的关系

- 本项目路线 A 存档的打印工程是 **Bambu Studio 02.07.01.62 / P1S / 0.4 mm / PLA**（见 [路线 A 基线](../../route-a-baseline-20260928.md)）。若将来要用“自动下发打印”，最稳的是**保留 3MF 内嵌预设直传**，而不是拿 STL 重新 CLI 切片。
- 目前**没有证据表明本机已有拓竹打印机**，也没有任何打印机网络/固件信息；本专题不构成“可自动打印鸭子零件”的结论，只回答接口存在性。
- 若只是委托代打印，本专题无关；若要自建“改色 → 切片 → 自动打印”的闭环，路径 A 是唯一对个人可行的自动化路线，且必须以 LAN Only + 开发者模式为前提。

## 六、未解决 / 待确认

1. **待确认**：Bambu Connect 的 URL Scheme 是否支持“无交互直接开打”（本轮只确认了“送到界面待确认”）。
2. **待确认**：授权控制固件的准确起始版本（官方 01.08.03.00 vs 社区表 01.08.05.00 的差异）。
3. **待确认**：Fleet Hub API 是否覆盖单机打印下发、是否有个人/小规模档位（需授权后看文档）。
4. **未取证**：拓竹 Wiki 的 third-party-integration / Bambu Connect / Developer Mode 三页正文本轮只拿到标题（页面为前端渲染），结论依赖官方博客 + 社区一致陈述。
5. **未实测**：本轮没有任何打印机在手上，全部为文档与社区证据，无本机验证。

## 七、来源

官方：

- [Firmware Update Introducing New Authorization Control System（2025-01-16）](https://blog.bambulab.com/firmware-update-introducing-new-authorization-control-system-2/)
- [Third-party Integration with Bambu Lab Products（Wiki）](https://wiki.bambulab.com/en/software/third-party-integration)
- [Bambu Connect (beta)（Wiki）](https://wiki.bambulab.com/en/software/bambu-connect)
- [How to enable Developer Mode（Wiki）](https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode)
- [How to enable LAN Mode（Wiki）](https://wiki.bambulab.com/en/knowledge-sharing/enable-lan-mode)
- [拓竹 Fleet Hub 产品页](https://bambulab.cn/zh-cn/fleet-hub) / [开发者中心](https://bambulab.cn/zh-cn/fleet-hub/developer)
- [Bambu Farm Manager（Wiki）](https://wiki.bambulab.com/en/software/bambu-farm-manager)

社区：

- [DMontgomery40/bambu-printer-mcp](https://github.com/DMontgomery40/bambu-printer-mcp)
- [danielefinocchiaro/unofficial-bambu-mcp](https://github.com/danielefinocchiaro/unofficial-bambu-mcp)
- [Eyalm321/bambu-mcp](https://github.com/Eyalm321/bambu-mcp)
- [drkostas/bambu.local](https://github.com/drkostas/bambu.local)
- [voska/bambu CLI 文档](https://voska.github.io/bambu/)
- [greghesp/ha-bambulab](https://github.com/greghesp/ha-bambulab)
- [maziggy/bambuddy](https://github.com/maziggy/bambuddy)
- [PrintStash：Bambu Lab 的自托管打印农场管理（2026-08-03）](https://www.printstash.org/zh-cn/blog/bambu-lab-de-zi-tuo-guan-da-yin-nong-chang-guan/)
- [It's FOSS：Bambu Lab Keeps Locking Down（2026-06-09）](https://itsfoss.com/news/bambuddy-self-hosted-bambu-lab-alternative/)
