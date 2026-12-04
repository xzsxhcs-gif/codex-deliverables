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
