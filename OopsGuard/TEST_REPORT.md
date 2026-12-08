# OopsGuard 0.1.0-dev.3 自动化与验收状态

基准提交为 aeeafbb0d646514bd394e85787e4deb06719a8ee。变更与旧版差异见 CHANGELOG.md。构建目标为 Windows x64 自包含 Release。开发验证环境为 Debian 13 x64、.NET SDK 10.0.404。对应源码提交由发布 DLL 的 ProductVersion 和独立构建凭据标明。

| 项目 | 本轮实测 |
| --- | --- |
| 锁定还原及 Release | 通过，0 警告、0 错误 |
| 策略、持久化及分类 | 61/61，原 45 项全部执行；新增 16 项。逐项输出见 test-results/dev3-core.txt |
| TrafficGuard | 原套件中的收发计量、会话切换、阈值、跨日、离线间隔及去重均通过 |
| Verify-Windows.ps1 | Linux 使用 -SkipUiSmoke，通过还原、构建、测试和 win-x64 自包含发布 |
| Test-VerifyArguments.ps1 | 独立 PowerShell 7.6.9，正常链路及四个失败出口均通过。早先使用 dotnet-tool 版 pwsh 时子进程误启 dotnet；换用原生 PowerShell 后在相同脚本上重跑成功 |
| 编译后媒体 API | 确认 TryPauseAsync 存在，无 TryPlayAsync 或 TryTogglePlayPauseAsync 引用 |
| Windows CI、完整 Windows 脚本、WPF 冒烟 | 本报告没有这三项的 Windows 执行证据。宿主分支只在 OopsGuard 子目录维护项目工作流 |
| Windows 真机 | 未执行。请按 HANDOFF.md 从完整性与旧版交接开始，逐项记录证据 |

## 验证边界和已知风险

- 新增用例使用报告中的总线形态和形态码，走产品身份校验、真实 JSON 存取和重连状态机。NAudio 属性读取、PnP 父链、驱动和声学输出需真机检验。
- 属性缺失、类型异常、虚拟设备或新端点 ID 可导致拒绝恢复。未知设备不要按显示名称配对。快速断开如没有实际离线观测，不授权写回。
- 3 秒稳定期后重新打开指定端点。硬件仍可在驱动操作中断开；单次写回可能部分生效。无成功读回不主动解除静音，同周期不重试。
- 真实耳机快照、断电与重连、Realtek 独立保护、媒体暂停、睡眠/系统重启、热点/VPN、资源占用及长期稳定性均待验收。dev.2 的 152.4 MiB / 15 秒基线不作为本版结果。
