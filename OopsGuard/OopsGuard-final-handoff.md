# OopsGuard 最终开发交接报告

**交付版本 0.1.0-dev.1 · Windows 11 x64 · 2026-12-04**

云端 Linux 已成功交叉编译 Windows Release 程序，构建记录为 **0 警告、0 错误**。本次交接在交付源码解压目录再次运行核心测试，结果为 **29/29 通过**。Windows 原生窗口、蓝牙断连瞬间的声音和热点实际用量仍待本地 DS Codex 测量。当前为开发预览。

| 状态 | 已取得的证据 |
| --- | --- |
| 已实现 | AudioGuard、TrafficGuard、中文桌面外壳及本机状态恢复代码已提交。 |
| 已编译 | Core、WPF 桌面项目、测试程序均以 Release 构建。已发布自包含 win-x64，压缩包 CRC 通过。 |
| 已自动化测试 | Linux 上使用模拟端点、注入的时间和计数器，以及真实临时 JSON 文件执行 29 项策略测试。 |
| 待 Windows 实机验证 | WPF 冒烟、托盘/自启动、实际音频和网络 API、两款耳机、VPN、驱动与系统重启行为。 |

## 1. 仓库与提交

| 项目 | 地址或标识 |
| --- | --- |
| 宿主仓库 | [xzsxhcs-gif/codex-deliverables](https://github.com/xzsxhcs-gif/codex-deliverables) |
| 云端开发 | [oopsguard/dev](https://github.com/xzsxhcs-gif/codex-deliverables/tree/oopsguard/dev/OopsGuard) |
| 本地部署、测试与修复 | [oopsguard/local-test](https://github.com/xzsxhcs-gif/codex-deliverables/tree/oopsguard/local-test/OopsGuard) |
| 项目目录 | [OopsGuard/ · 固定版本](https://github.com/xzsxhcs-gif/codex-deliverables/tree/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard) |
| 最新提交 | [d063ad8df1599565939ed36007d6d948baf28045](https://github.com/xzsxhcs-gif/codex-deliverables/commit/d063ad8df1599565939ed36007d6d948baf28045)，完善音频恢复、模块隔离和实机验收文档 |
| 前一提交 | [aed5f236cf053bc2d9fd5c0e13692c661a88553f](https://github.com/xzsxhcs-gif/codex-deliverables/commit/aed5f236cf053bc2d9fd5c0e13692c661a88553f)，引入两个守卫、WPF 界面、测试及 CI 配置 |

交接时重新读取了两个远端分支引用，开发和本地测试均指向上表最新提交。此阶段仓库变更为 OopsGuard/ 下新增 43 个文件。

## 2. 完整源码与运行包

| 下载 | 压缩大小 | SHA-256 |
| --- | ---: | --- |
| [完整源码 ZIP](https://chatgpt.com/library?file_id=libfile_0a14358fbef48191828e59886fc88ba9&account_id=personal) | 59,318 字节，43 个文件 | `acf4130f52894f44d3376a0e6caa0a33fc5c8e34f5d0ed4b4f641a545b692519` |
| [Windows x64 自包含 ZIP](https://chatgpt.com/library?file_id=libfile_c64040799f508191b67d595d88b4f2a3&account_id=personal) | 80,287,453 字节，485 个文件 | `cb6fe5a852729b038537e916c8bbb13d895861a5587249fb9a03350435648401` |

源码 ZIP 可独立构建，包含项目文件、依赖锁、许可证、CI 配置、脚本、测试与开发文档。自包含 ZIP 内置运行时，适合尚未安装 .NET SDK 的本机先做部署验收。从有 GitHub 访问权限的本地 Agent 接手代码，也可以直接使用附录中的 Git 检出命令。

## 3. 已实际实现

| 组件 | 代码提供的行为 |
| --- | --- |
| AudioGuard 设备识别 | 枚举 Windows 音频输出端点，显示在线、默认、蓝牙总线提示。保存指定耳机的端点 ID，允许选择多个受保护扬声器。监听设备及默认输出变化。 |
| AudioGuard 预防与响应 | 启用时先持久化每个扬声器的原静音位，再设置并读回静音。监听端点音量变化；发现外部解除静音后重新执行保护。耳机断开时仅对报告为播放中的系统媒体会话请求暂停并记录结果。 |
| AudioGuard 回切与恢复 | 默认跟随 Windows。可选实验性回切在耳机此前是多媒体默认输出、重连且当前输出仍是受保护端点时尝试恢复该角色。用户可关闭监听并保留静音，或明确确认后逐端点恢复原静音位。离线端点的记录保留供重试。 |
| TrafficGuard 计量 | 匹配精确 SSID 与活动 WLAN 的适配器 GUID，每 5 秒对选定接口取收发字节差分。统计观测会话、日和月；网络切换、重连或计数器重置时重新建立基线。 |
| TrafficGuard 提醒 | 自定会话/日/月阈值及速率阈值，连续两个区间超速时提醒；支持去重、持久化和已读确认。可按需向 Windows 查询本次连接的应用归因。不阻断连接、不写防火墙。 |
| 中文外壳与框架 | 防护概览、音频、流量、事件、全局设置五页；系统/浅色/深色主题；托盘、登录自启动、独立启停、普通用户权限、离线配置、滚动日志及常规托管异常隔离。 |

其他十个候选模块在路线图中，尚无可执行功能。

## 4. 29 项云端自动化测试

下表按测试程序的实际执行顺序列出断言。音频端点和网络输入来自测试夹具；磁盘恢复用例使用临时文件。第 4、5、6 项测量策略是否发出暂停意图，第 13–15 项测量是否请求回切，实际 Windows 播放器和 COM 切换分别由本地验收。第 25 项直接断言的是重启后的字节总量和会话基线，未单独断言重启后通知条数。

| # | 用例与断言 | 结果 |
| ---: | --- | --- |
| 1 | 耳机在线时，两个扬声器均进入静音；原本已静音的设备不重复写入。 | PASS |
| 2 | 执行模拟静音写入前，恢复文件中已经能读到对应端点记录。 | PASS |
| 3 | 外部取消扬声器静音后，再次检查会重新静音。 | PASS |
| 4 | 一次断连产生一次暂停意图；重复离线事件不重复触发，重连后扬声器仍静音。 | PASS |
| 5 | 快速断开再连接，即使最终快照在线，仍处理一次已收到的断连事件。 | PASS |
| 6 | 首次启动时耳机已经离线，策略不请求暂停。 | PASS |
| 7 | 用户未确认或守卫仍启用时，恢复请求被拒绝，扬声器维持静音。 | PASS |
| 8 | 重建策略实例模拟崩溃重启，从同一恢复文件还原一台原本有声和一台原本静音的设备，成功后清空记录。 | PASS |
| 9 | 部分恢复时保留缺席端点；设备回来后可再次恢复并清除剩余记录。 | PASS |
| 10 | 首个扬声器访问失败，后一台仍被静音，模块状态显示警告。 | PASS |
| 11 | 恢复 JSON 损坏时，静音写入次数为零，损坏文件得以保留。 | PASS |
| 12 | 将目标耳机同时选为受保护扬声器会被拒绝，端点写入次数为零。 | PASS |
| 13 | 实验性回切关闭时，初始在线、断连和重连均不产生切换请求。 | PASS |
| 14 | 开启回切后，原默认耳机断开、回退到受保护设备再重连，只请求一次恢复多媒体默认角色。 | PASS |
| 15 | 重连时默认输出是另选的 HDMI，策略不请求抢回输出。 | PASS |
| 16 | 首次计数仅建基线；下载增量 10 字节加上传增量 30 字节，共计 40 字节，重复读数不再累计。 | PASS |
| 17 | 接收计数回落时重建基线，后续只计新的 35 字节。 | PASS |
| 18 | 网络变化使观察区间失效，跨空洞的字节被舍弃，两段有效增量共 120 字节。 | PASS |
| 19 | 重连后的会话计 40 字节，持久日账合计保留前后两段的 90 字节。 | PASS |
| 20 | 更换 SSID 或网卡时使用不同基线；两个 SSID 分账，同一热点换卡后历史用量保留。 | PASS |
| 21 | 61 秒空洞和时钟倒退均重建基线；只计有效区间内的 8 字节。 | PASS |
| 22 | 100 字节的采样区间跨越本地日界和月界，在注入的 UTC 时区按时长分为 40/60 字节。 | PASS |
| 23 | 到达会话、日、月阈值时产生 3 条提醒，随后不重复提醒；确认后 3 条均记为已读。 | PASS |
| 24 | 速率连续两个区间达标才告警，持续超速期间去重，降速后再次连续超速可重新告警。 | PASS |
| 25 | 重启并看到大幅增长的首次计数时，之前的日账仍为 1 MiB，新会话为 0 字节。 | PASS |
| 26 | 阈值为零时在采样前拒绝，连接状态未被开启。 | PASS |
| 27 | 同步音频处理抛出异常后，音频状态变成异常，流量模块仍能更新为正常。 | PASS |
| 28 | 异步处理任务失败后，宿主捕获错误并更新对应模块状态。 | PASS |
| 29 | 存在残留且损坏的 .tmp 文件时，读取正式恢复文件仍得到两条完整记录。 | PASS |

**合计 29/29**，包括 15 项音频与路由、11 项流量、3 项通用行为。[逐项原始输出](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/test-results/core-simulation.txt) · [测试代码](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/tests/OopsGuard.Tests/Program.cs)

## 5. SDK 与依赖

| 项目 | 本版要求或锁定值 |
| --- | --- |
| 本地运行 | Windows 11 x64，自包含包内含 .NET 和 Windows Desktop Runtime 10.0.15。 |
| 源码构建 | .NET 10 SDK x64。云端实用 10.0.404；global.json 以 10.0.100 为基线，rollForward 为 latestFeature，禁用预览版 SDK。 |
| 框架与目标 | C#、WPF、WinForms 托盘；桌面目标 net10.0-windows10.0.19041.0，运行标识 win-x64。 |
| NuGet | 直接依赖 NAudio.Wasapi 2.2.1，传递依赖 NAudio.Core 2.2.1。采用已提交的 packages.lock.json。 |
| SDK 自动还原 | WindowsDesktop 引用及运行包、Windows SDK .NET 投影和 WinRT 互操作组件。首次还原需 NuGet 访问或完整缓存。 |

本机已有 Git、VS C++、MSBuild 和 Windows SDK。需要编译时补装 .NET 10 SDK x64 即可继续；直接试运行自包含包可以先做。授权说明随源码和发布包提供。[构建说明](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/BUILD.md) · [第三方授权](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/THIRD_PARTY_NOTICES.md)

## 6. Windows 本地运行、编译与打包

**直接试运行**。在两个 ZIP 的下载目录打开 PowerShell，先对照第 2 节的 SHA-256；将运行包解压到新的固定目录。

```powershell
Get-FileHash -Algorithm SHA256 .\OopsGuard-0.1.0-dev.1-source.zip
Get-FileHash -Algorithm SHA256 .\OopsGuard-0.1.0-dev.1-win-x64.zip
Expand-Archive .\OopsGuard-0.1.0-dev.1-win-x64.zip -DestinationPath .\OopsGuard-preview
Start-Process .\OopsGuard-preview\OopsGuard.exe
```

**从源码一键验证**。按附录克隆，或解压源码 ZIP 后进入含 OopsGuard.slnx 的目录。确认 SDK 已安装后执行。脚本会依次还原、构建、运行 29 项模拟、发布，并用临时配置启动 WPF，检查五页导航、三种主题和首次启动状态。

```powershell
dotnet --list-sdks
# 如缺少 .NET 10 SDK，且准备进行源码编译
# winget install --id Microsoft.DotNet.SDK.10 -e
.\scripts\Verify-Windows.ps1
```

**手工构建、打包与启动**。下列命令与脚本是两种入口。请在同一项目目录执行；在干净的发布目录生成本地包。模拟测试通过 `dotnet run` 执行，返回非零退出码表示失败。压缩命令生成的本地 ZIP 应记录自己的哈希，交付 ZIP 的哈希仅用于核对下载件。

```powershell
dotnet restore OopsGuard.slnx --locked-mode -m:1
dotnet build OopsGuard.slnx -c Release --no-restore -m:1
dotnet run --project tests/OopsGuard.Tests -c Release --no-build
dotnet publish src/OopsGuard.Desktop -c Release -r win-x64 --self-contained true -o .\artifacts\win-x64

$package = ".\artifacts\OopsGuard-local-win-x64-$(Get-Date -Format yyyyMMdd-HHmmss).zip"
Compress-Archive -Path .\artifacts\win-x64\* -DestinationPath $package
Get-FileHash -Algorithm SHA256 $package
Start-Process .\artifacts\win-x64\OopsGuard.exe
```

## 7. HANDOFF.md 的路径与原文

仓库及源码 ZIP 内的路径均为 `OopsGuard/HANDOFF.md`。若已进入项目目录，路径为 `.\HANDOFF.md`。本报告末尾附逐字原文，已核对源码 ZIP 与固定提交内容一致。[GitHub 固定版本](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/HANDOFF.md)

## 8. 已知限制与尚待本地验收的功能

| 范围 | 已知边界 | 本地应取得的证据 |
| --- | --- | --- |
| Windows 和桌面 UI | 云端成功生成 PE AMD64 程序。宿主仓库的项目子目录内保留 CI 配置，当前没有 OopsGuard 的 Windows runner 成绩；本次只读核对仓库。 | 在报告的 Win11 26H2 Build 26300.9974 上，从未安装 .NET SDK 的环境冷启动。执行 WPF 冒烟，验证托盘、自启动、休眠唤醒及异常显示。 |
| 耳机断连与回切 | 预静音覆盖已选且可访问的端点。纯软件静音可能被独占流绕过；新 HDMI、驱动复位、固定音频路由和外部取消静音也会留下窗口。实验性 PolicyConfig 的系统兼容性待测。 | 1MORE S20PRO 在线时先确认 Realtek 已静音，再断开；用外部录音评估漏音次数及持续时间。重复 Lenovo EH150P、HDMI 和 VB-Audio，另记暂停回执与实际播放状态。 |
| 声音恢复 | 程序保存原静音位，音量滑块由用户保留控制。离线或不可读端点恢复依赖后续重试。 | 验证取消确认、关闭守卫、进程终止、系统重启；一台原有声、一台原静音，对照恢复前后实际状态。 |
| 热点与 VPN | 精确 SSID 无法区分同名手机。统计仅覆盖守卫运行且能确认接口的区间，含局域网和 VPN 封装流量；跨午夜短区间按比例分摊。 | 在目标热点上传输小文件，分别在 VPN 开/关、切换普通 Wi-Fi、睡眠重连时与同一物理 WLAN 的收发增量对照。记录采样间隔和误差。 |
| 应用归因 | Windows 可返回空集、拒绝或延迟的应用统计。ETW Provider 可用来自本地环境调查，当前产品未启用 ETW 逐进程计量。 | 单独记录按应用查询的结果、窗口与错误码，同时确认总量和提醒仍继续工作。 |

本地 Agent 已报告 Core Audio 枚举和默认端点读取正常、网卡计数与相关 ETW Provider 可用。上述内容是系统能力调查，产品实测项仍为空。请在 `oopsguard/local-test` 提交脱敏的实际结果和修复，并写明测试 commit、系统和驱动版本、设备类别及测量方法。[完整实机矩阵](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/TEST_PLAN.md) · [阶段测试报告](https://github.com/xzsxhcs-gif/codex-deliverables/blob/d063ad8df1599565939ed36007d6d948baf28045/OopsGuard/TEST_REPORT.md)

---

## 附录 · HANDOFF.md 原文

# 给本地 DS Codex 的交接

接手版本为 **OopsGuard 0.1.0-dev.1，Windows 11 x64 开发预览**。请先验证自包含包，然后按需安装 SDK 编译。在当前宿主仓库内，仅处理 OopsGuard/ 子目录。

## 获取代码

[云端开发分支](https://github.com/xzsxhcs-gif/codex-deliverables/tree/oopsguard/dev/OopsGuard) · [本地测试分支](https://github.com/xzsxhcs-gif/codex-deliverables/tree/oopsguard/local-test/OopsGuard)

在新的本地目录执行以下指令即可稀疏检出项目：

```powershell
git clone --filter=blob:none --sparse --single-branch --branch oopsguard/local-test https://github.com/xzsxhcs-gif/codex-deliverables.git OopsGuard-work
Set-Location OopsGuard-work
git sparse-checkout set OopsGuard
git log -1 --oneline
Set-Location OopsGuard
```

如使用源码 ZIP，解压后进入含 OopsGuard.slnx 的 OopsGuard 目录即可编译。需要回传修复时使用上述 Git 工作副本。

## 第一轮优先任务

1. 核对 TEST_REPORT.md 中运行包 SHA-256，可用 `Get-FileHash -Algorithm SHA256 .\OopsGuard-0.1.0-dev.1-win-x64.zip`。完整解压，从 OopsGuard.exe 冷启动，此步无需 SDK。确认五页可打开、两个守卫初始关闭。
2. 在 1MORE S20PRO 在线时启用 Realtek 预静音。在 Windows 混音器验证**断连之前**已经静音；用测试音、外部录音查验断开瞬间。重复 Lenovo EH150P、HDMI 和 VB-Audio 路由。先按默认设置走一遍，再单独测试实验性多媒体回切。
3. 存好已静音/未静音的对照状态。检查取消确认、恢复、失败重试、进程终止和重启。只有本地用户确认后才能还原扬声器原静音位。
4. 在指定手机热点上用小型受控传输对照物理 WLAN 的收发字节。分别启用和关闭 VPN，检查不会把虚拟网卡的增量计入第二次。另行记录应用明细是成功、空结果、拒绝还是超时。首轮无需开启 ETW。
5. 需要源码验证时安装 .NET 10 SDK x64（云端为 10.0.404）。按 BUILD.md 运行 `./scripts/Verify-Windows.ps1`，保存构建结果、29 项模拟结果和 UI 冒烟退出码，再填 TEST_PLAN.md 的实机矩阵。
6. 在 oopsguard/local-test 提交 OopsGuard/ 内的修复、最小复现和脱敏报告。把测试 commit、实际声学结果、复现条件及待解决项回传。独立仓库迁移留给后续指示。

## 已知边界

- 预静音仅覆盖所选可访问端点。独占软件音量旁路、新接入输出、驱动复位、应用固定路由和用户外部解除静音均需实测。静音/音量滑块分别处理。
- 默认跟随 Windows 的耳机路由。可选重连回切使用未公开的 PolicyConfig，仅尝试恢复原多媒体角色。耳机回归后不会自动启动已暂停的媒体。
- 热点识别使用精确 SSID。首版观测的是软件运行时物理 WLAN 上的流量，含本地网段及 VPN 封装。网络切换空洞采取保守舍弃策略；跨午夜短窗口按比例分摊。
- 应用归因的能力与策略限制可能导致空集或拒绝。可用的 ETW Provider 只说明有后续调查方向。
- 工作流位于 OopsGuard/.github/workflows/。当前宿主分支仅存放项目文件，独立迁移后工作流才位于仓库根目录。眼下 Windows 验证的执行入口是 scripts/Verify-Windows.ps1。

## 故障定位

音频先看防护记录及当前 Windows 默认多媒体输出，再看本机 mute-recovery.json 是否保有端点原值。账本损坏或端点离线时不要手造原值。流量先确认 SSID 与活动 WLAN、网络变化时间、VPN 物理外层收发和采样间隔，再查 WinRT 归因。设备私有 ID、SSID、账户名和完整本机路径请保留在本机。
