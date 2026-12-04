# 测试报告 · 0.1.0-dev.2

云端 Linux x64，.NET SDK 10.0.404、PowerShell 7.6.9。开发候选交叉编译 Release 0 警告 / 0 错误。最终干净提交构建的时间、提交及产物校验见交付目录的 BUILD-RECEIPT.json、SHA256SUMS.txt 和 FINAL-REPORT.md。

| 测试 | 实际结果 | 范围 |
| --- | --- | --- |
| 核心策略与持久化 | 45/45 PASS（原 29 项断言保留，新增 16 项） | 模拟蓝牙端点与流量；使用真实临时 JSON 文件。 |
| PowerShell 原生参数/非零退出 | 5/5 PASS | 7.6.9 Linux 原生进程记录 argv。成功路径检查 restore/build 的 -m:1；分别在还原、编译、测试、发布注入退出码 47，确认终止。 |
| 桌面程序集 GSMTC 引用 | 1/1 PASS | 读取已编译元数据，确认有 TryPauseAsync，且无 TryPlayAsync 或 TryTogglePlayPauseAsync。 |
| 真实 dotnet 链路 | PASS | Linux 同版本 PowerShell 实际执行还原、编译、运行测试及自包含发布；WPF 仅在 Windows 可执行。 |
| Windows dev.2 | 未执行 | 启动、驱动音量步进、耳机身份判定、稳定时间、瞬态原因和声学漏音均待本地实机。 |

[45 项测试名称与结果](test-results/dev2-core.txt) · [6 项接口回归](test-results/dev2-integration.txt)。云端本轮无失败用例。dev.1 实机曾成功暂停本机播放器及 Edge，Realtek 仍静音，默认输出能回切；当时 29.9% → 8% → 重连 40.2% 是本轮回归基线。dev.1 手工等价构建与 WPF 冒烟已通过，原脚本在 Windows 出现 MSB1008。下面保留上一版云端报告的原始状态。

---

# 测试报告 · 0.1.0-dev.1

2026-12-04。云端 Linux x64，.NET SDK 10.0.404，目标 Windows x64，.NET / Windows Desktop runtime 10.0.15。本次没有连接本地 Windows 硬件。

| 范围 | 已实现 | 已编译 | 已自动化测试 | 待实机验证 |
| --- | --- | --- | --- | --- |
| AudioGuard | 端点枚举、多端点预静音、回调重置、暂停、可选回切、确认恢复 | Release 通过 | 15 项音频与路由策略用例通过，另有通用存储与故障用例 | 两款耳机、多个输出、独占、真实外放窗口、媒体和驱动表现 |
| TrafficGuard | SSID / WLAN GUID 匹配，单接口差分，会话/日/月、告警、确认、系统应用明细 | Release 通过 | 11 项流量用例通过 | VPN、多网络切换、计数对照、WinRT 应用归因权限和覆盖率 |
| 外壳与通用框架 | 中文五页、三主题、托盘、自启动、独立启停、本机日志 | WPF/XAML 与两个项目引用通过编译 | 3 项异常隔离与存储用例通过；Windows UI 冒烟脚本已编写、未运行 | Windows 窗口实际呈现、托盘、登录、挂起与权限 |
| 自包含包 | win-x64 目录发布 | 生成 OopsGuard.exe 和运行时 DLL | ZIP CRC 全部通过，启动器 PE 架构 AMD64，核心依赖和运行时许可存在 | 在未装 SDK/运行时的目标机启动 |
| GitHub Actions | 已写入项目子目录，含还原、构建、模拟、UI 冒烟、产物上传 | 配置已随源交付 | 宿主仓库没有激活此项目工作流；无 Windows CI 通过记录 | 独立迁移并激活后记录工作流链接与结果 |

## 实际执行记录

- `dotnet restore OopsGuard.slnx --locked-mode -m:1` 成功。
- `dotnet build OopsGuard.slnx -c Release --no-restore -m:1` 成功，0 warnings / 0 errors。
- `dotnet run --project tests/OopsGuard.Tests -c Release --no-build` 实际输出 **29/29 passed**。逐项输出见 [Core 模拟结果](test-results/core-simulation.txt)。
- `dotnet publish src/OopsGuard.Desktop -c Release -r win-x64 --self-contained true` 成功。交付压缩包 80,287,453 字节，485 个文件，SHA-256 为 `cb6fe5a852729b038537e916c8bbb13d895861a5587249fb9a03350435648401`。
- 自包含包中的 OopsGuard.dll SHA-256 为 `ca0e26d733dac95ccca69fc7af8554d9945d22b5a118991f6a8afe7caee0c0dc`。

## 本地调查与产品验收

本地 Agent 已报告 Win11 26H2 Build 26300.9974、Core Audio 枚举与默认端点读取、网卡计数以及 ETW Provider 可用。上述结果来自环境调查。OopsGuard 在目标系统的运行记录、可闻漏音时间、应用归因成功率和 VPN 计量误差均待提供。TEST_PLAN.md 中 W1 至 F1 待本地执行；当前没有稳定版本。
