# OopsGuard 0.1.0-dev.2 云端交付与本地验收

运行包来自上次云端构建。下载本目录的 Get-OopsGuard.ps1，在新目录用 PowerShell 7 执行 `./Get-OopsGuard.ps1`。脚本会从 GitHub 拼回完整的自包含 Windows x64 ZIP，校验 SHA-256 后输出文件路径。源码 ZIP、BUILD-RECEIPT.json 与 SHA256SUMS.txt 可从同目录下载。运行程序无需安装 SDK。

## 已核实

- 修复提交为 `aeeafbb0d646514bd394e85787e4deb06719a8ee`。源码 ZIP 的 50 个文件与该提交的 OopsGuard 子目录逐一匹配。
- 运行包 82,975,973 字节，487 个文件均通过 CRC。桌面和核心 DLL 的 ProductVersion 均带完整修复提交号。两个 DLL 与其调试符号匹配，符号中的 15 个项目 C# 源文件校验值均与源码相符。
- 保留的独立构建日志记录了 0 警告、0 错误，45/45 核心模拟通过，5 项 PowerShell 参数与退出码检查及 1 项已编译媒体调用检查通过。
- 构建凭据按留存产物重建。独立工作目录复编的两个项目 DLL 和两个 PDB 与交付件的字节不同，调试信息含各自的构建路径。交付件以 SHA256SUMS.txt 为准。Windows UI 和蓝牙驱动行为待实测。

## 本地 Codex 验收

1. 保留 dev.1 的目录和现有测试分支。从托盘正常退出旧进程，备份当前用户的 OopsGuard 设置和恢复账本。请先核对两个 ZIP 的 SHA-256，新目录解压后核对 OopsGuard.dll 哈希与 ProductVersion。
2. 从上方固定提交创建独立测试分支，进入 OopsGuard。用 PowerShell 7 运行 `./scripts/Verify-Windows.ps1`（含 WPF 冒烟）及 `./scripts/Test-VerifyArguments.ps1`，记录退出码与用例数。
3. 1MORE S20PRO 在线时将耳机调至 25%–30%，启用保护，记下启用时的实际电平。确认 Realtek 已静音，将耳机调至 8%，播放低音量测试媒体，再真实关机、重连。待在线稳定至少 3 秒，读取耳机电平，应恢复到启用快照（允许一个百分点硬件量化误差）。至少做两轮，每轮核对仅写回一次。
4. 记录 Realtek 全程静音、媒体暂停与实际播放状态、约两秒瞬态二次断连、Edge 和本机播放器回执耗时。分别核对睡眠唤醒、程序重启及系统重启后的托盘与静音。报告列出每项预期、实测、通过/失败或未测。后续用 Lenovo EH150P、自然断电和外部录音复核。
5. 现场有声试验由用户配合。脱敏后回传测试提交、系统/驱动版本和各项结果。真实设备端点 ID 和原始配置留在本机。

[固定源码的详细交接](https://github.com/xzsxhcs-gif/codex-deliverables/blob/aeeafbb0d646514bd394e85787e4deb06719a8ee/OopsGuard/HANDOFF.md) · [测试计划](../../TEST_PLAN.md) · [变更记录](../../CHANGELOG.md)
