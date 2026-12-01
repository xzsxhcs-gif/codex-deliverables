# Windows 电脑联动

### 启动和连接

1. 从本项目 Actions 的成功构建下载 Windows x64 产物，解压后双击 `Clawd-Mini.exe`。源码方式：安装 Windows Python 3.11 x64（含 Tcl/Tk 和 py 启动器），解压整个项目，双击根目录 `Start-Clawd.cmd`。首次启动创建独立环境并安装固定版本依赖，需要网络。
2. 用 USB 数据线连接已经烧录本固件的板子。程序会依次监听 Espressif VID 303A 的串口，收到设备周期性发送的 Clawd 标识后开始发送状态。也可打开“USB 串口”下拉框，选定设备管理器中的 COM 号，点击“保存并重新连接”。
3. ComfyUI 默认使用 `http://127.0.0.1:8188`。留空可关闭该适配器。“关注的 .exe”可填写 `Code.exe, blender.exe`，界面显示匹配到的进程名，仅把运行数量交给设备；进程存在不触发 Codex 任务事件。
4. 关窗口会收起到托盘，右键托盘可重新打开或退出。勾选“登录 Windows 后启动到托盘”仅修改当前用户的 Run 项，再取消可撤销。初装默认关闭。
5. 日志和设置位于 `%LOCALAPPDATA%\ClawdMini\`。日志轮转，每份 200 KB，最多两份历史。SQLite 事件邮箱只保存任务来源、状态、进度、时间；新写入时清理一天以前的事件。

CPU/内存使用 psutil，NVIDIA GPU 使用 NVML 读取首张 NVIDIA 适配器的负载、显存占用和温度。不支持的计数器显示为未知。系统每两秒采样，只按名称检测用户指定的程序。锁屏与恢复由 Windows 会话通知驱动，挂起和恢复还处理电源广播。USB 休眠断电会让板子掉电；如果还有供电，失去心跳后转入独立模式。

### Codex

GUI 的四个事件按钮可以直接演示。自动联动采用显式启动的本地命令：包装器发出开始事件，子进程的退出码决定完成或失败。交互式 GUI 中其他已经打开的会话没有可验证的关联，使用手动按钮。正在执行的测试需要通过测试包装器启动。当前版本每个来源跟踪一条活动任务，建议一次包装一个顶层 Codex 作业。

在项目根目录打开 PowerShell，先启动电脑端：

```powershell
.\.venv\Scripts\python.exe -m desktop.adapters.codex exec -- "检查当前工程的构建说明"
.\.venv\Scripts\python.exe -m desktop.adapters.codex test -- python -m unittest discover
.\.venv\Scripts\python.exe -m desktop.adapters.codex completed
```

第一行要求本机已安装并配置 Codex CLI，实际调用 `codex exec`。第二行运行你指定的测试命令。手动事件支持 `running`、`testing`、`completed`、`failed`、`idle`。也可执行 `Clawd-Mini.exe event completed` 发送给已运行的桌面端。适配器不读取或记录 Codex 的输入、输出、对话文件、账户或令牌。[Codex CLI 非交互运行](https://developers.openai.com/codex/noninteractive/)

### ComfyUI 与已有前端

程序只访问本机地址。每三秒 GET `/queue`，按已观察的任务 ID 查询 `/history/{id}` 核对最终结果，同时用独立 WebSocket 监听 `/ws`。不提交、取消或编辑任务。工作流输入、模型名、文件名、预览图片和错误堆栈都不会被写入日志或串口。

- 队列数量包括正在执行与排队项。创建监听前已经结束的任务不补播。
- ComfyUI 经常只向提交任务的客户端推送逐节点事件。独立观察者可以得到队列，却未必收到逐步采样。未取得步数时进度为 `null`。
- **想在自己的 ComfyUI Studio 或浏览器提交任务时也看到采样进度**，把项目的 `integrations/clawd_comfy` 整个文件夹复制到你实际的 `ComfyUI/custom_nodes/` 下，然后重启 ComfyUI。这个可选扩展无第三方依赖，不注册工作流节点。它提供仅限回环访问的只读 GET `/clawd-mini/progress`，从正在执行的节点读取实际计数。桌面端自动探测；移除该文件夹并重启即可卸载。旧 ComfyUI 若缺少进度注册表，继续显示可确认的队列和任务状态。
- “加载模型”表示已进入已知模型加载节点，不推断底层显存何时传输。“采样进度”是当前已识别采样节点的步数比例，多段采样或高清修复可能重新从零开始。自定义节点报告的确定进度按一般执行任务显示。缓存命中或没有进度事件时不会补造百分比。
- 极短的任务可能在两次轮询间完成；若其 WebSocket 消息又只发给原客户端，观察器可能错过这一任务。历史被清理时不宣告成功。

[ComfyUI WebSocket 消息](https://docs.comfy.org/development/comfyui-server/comms_messages) · [上游进度注册表](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_execution/progress.py) · [上游 progress 推送](https://github.com/Comfy-Org/ComfyUI/blob/master/main.py)
