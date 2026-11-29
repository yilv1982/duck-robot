# Blender 控制通道（本机桥接）

用一条本机 TCP 通道把 Blender 变成可被外部程序**持续驱动**的会话：发一条 JSON 指令、在 Blender 主线程执行 Python、取回 stdout / 结果 / 渲染图。适合自动化建模、批量渲染、按脚本检查模型。

## 目标与边界

- 只服务**本机自动化**：服务端监听 `127.0.0.1`，不对外网开放。
- 通道能执行任意 Python，等价于本机代码执行权限；不要在对不可信网络暴露的环境里开。
- 本目录是通道实现与使用说明，不是 Blender 安装包；Blender 本体装在 `%LOCALAPPDATA%\Programs\Blender\5.3.0`。

## 结构

| 文件 | 作用 |
|---|---|
| `bridge.py` | 在 Blender 内运行的服务端：socket 线程 + 主线程作业队列 + 指令实现 |
| `boot.py` | 通过 `--python` 注入的启动脚本，解析 `--port/--token/--cycles-gpu`，GUI/headless 分流 |
| `blender-cli.py` | 外部客户端，命令行发指令（系统 Python 3.13 运行） |
| `launch-gui.cmd` | 启动 GUI Blender 并开通道 |
| `serve-headless.cmd` | 启动无界面 Blender 并开通道（阻塞，直到 `quit`） |
| `install-shortcuts.ps1` | 重建开始菜单/桌面快捷方式（快捷方式已带通道参数） |

## 快速使用

```powershell
# 1) 启动带通道的 GUI（或直接双击桌面 "Blender 5.3"）
C:\Projects\duck-robot\software\blender-bridge\launch-gui.cmd

# 2) 探测
python software\blender-bridge\blender-cli.py ping

# 3) 执行任意 bpy 代码，取回 stdout 和 result
python software\blender-bridge\blender-cli.py exec "import bpy; print(len(bpy.data.objects)); result = bpy.app.version_string"

# 4) 跑脚本文件
python software\blender-bridge\blender-cli.py run .\scene_setup.py

# 5) 渲染并落盘（Cycles GPU 已由启动参数打开）
python software\blender-bridge\blender-cli.py render C:\temp\out.png --res 1280x720 --engine CYCLES --samples 64

# 6) 打开/保存工程
python software\blender-bridge\blender-cli.py open .\duck.blend
python software\blender-bridge\blender-cli.py save .\duck.blend

# 7) 关闭会话
python software\blender-bridge\blender-cli.py quit
```

无界面模式（适合批量任务，不弹窗）：

```powershell
software\blender-bridge\serve-headless.cmd            # 前台阻塞，另开终端发指令
```

## 协议

一行一个 JSON，请求 → 响应，串行执行（同一时刻只有一个作业在主线程跑，`bpy` 操作符行为与 Python 控制台一致）。

请求字段：

| 字段 | 说明 |
|---|---|
| `id` | 任意字符串，原样回传 |
| `op` | `ping` / `info` / `exec` / `eval` / `exec_file` / `render` / `open` / `save` / `quit` |
| `args` | 指令参数，见下 |
| `token` | 仅当服务端设了 token 时需要 |
| `timeout` | 客户端等待秒数（默认 1800） |

响应字段：`ok`、`result`、`stdout`、`stderr`、`error`、`duration_ms`。

`render` 参数：`filepath`（必填）、`resolution`（如 `[1280,720]`）、`percentage`、`engine`、`samples`、`camera`、`frame`、`format`。`quit` 支持 `force`（默认 true）与 `delay`。

## 已验证（本机实测，2026-11-24）

- **[实测]** 版本与通道：Blender 5.3.0；headless 与 GUI 两种模式均能 `ping`/`exec`/`render`/`quit`，跨指令状态保持（上一指令建的物体下一指令仍在）。
- **[实测]** 渲染：EEVEE 640×360 出图 9.12 s（含着色器编译）；Cycles OptiX 480×270 / 32 spp 出图 0.55 s。
- **[实测]** GPU：`gpu.platform` 报告 Vulkan 后端，`NVIDIA GeForce RTX 5090 Laptop GPU` + `AMD Radeon(TM) 890M Graphics`；Cycles 设备列表把 NVIDIA 设备列了两次（未核实是否为多后端重复项）。
- **[实测]** 退出：GUI 强制退出后进程消失、端口释放；headless 退出后任务正常结束（exit 0）。

## 已知限制 / 待确认

- **[实测]** `info` 返回的 `engine` 枚举只列出 `BLENDER_EEVEE`，但设 `engine=CYCLES` 可正常渲染——Cycles 是插件引擎，不进入该枚举。取引擎列表时别把该枚举当全集。
- **[实测]** headless `serve-headless.cmd` 用 `--factory-startup`，因此不加载用户偏好；Cycles 计算设备默认 `NONE`，必须靠 `--cycles-gpu` 打开 GPU，否则走 CPU。
- **[实测]** GUI 的 `quit` 默认 `force=true`，直接终止进程，**未保存修改会丢失**。要保留先 `save`，或用 `--force false` 触发正常的退出流程（可能弹保存对话框）。
- **[推断]** 通道只绑回环地址；若本机装了会转发端口的代理或远程桌面工具，仍需自行确认暴露面。未做 token 鉴权时，任何本机进程都可连。
- 端口默认 9876；多实例用 `BRIDGE_PORT` 环境变量或 `--port` 区分，端口被占用时启动失败并写日志。

日志：`%TEMP%\blender-bridge.log`（不写入版本库）。

## 重新生成快捷方式

仓库路径变化后，快捷方式里的 `--python` 参数会失效，重跑：

```powershell
powershell -ExecutionPolicy Bypass -File software\blender-bridge\install-shortcuts.ps1
```
