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
