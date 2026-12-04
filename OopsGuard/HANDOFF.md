# OopsGuard 0.1.0-dev.2 本地验收交接

本轮是针对 dev.1 实机缺陷的开发预览。仓库 xzsxhcs-gif/codex-deliverables，项目位于 OopsGuard/。云端修复源在 oopsguard/dev；交付附件与构建凭据在 oopsguard/delivery/dev.2 分支的 OopsGuard/releases/0.1.0-dev.2/。从交付的 BUILD-RECEIPT.json 取完整 commit。保留原 oopsguard/local-test 和原运行目录。

## 先核对，再启动

1. 将两个 ZIP、BUILD-RECEIPT.json、SHA256SUMS.txt 下载至新的目录。用 Get-FileHash -Algorithm SHA256 对比两个 ZIP。完整解压 Windows ZIP 到新目录，对照第三行校验 OopsGuard.dll；核对 DLL 的 ProductVersion 精确等于 0.1.0-dev.2+构建提交全长 SHA。
2. 从固定提交新建本地分支。在含 OopsGuard.slnx 的目录运行 ./scripts/Verify-Windows.ps1（Windows 此轮不传 SkipUiSmoke），再运行 ./scripts/Test-VerifyArguments.ps1。将测试数量、退出码、WPF 冒烟记录写入你的报告。目标机 SDK 10.0.404、PowerShell 7.6.9。
3. 测试程序互斥且共用当前用户的设置。先从托盘正常退出 dev.1，保留其静音保护，备份 %LOCALAPPDATA%\OopsGuard，然后运行新目录的 OopsGuard.exe。若沿用旧配置，耳机在线时点击“启用所选防护”建立新快照。不要覆盖原运行目录或先删除恢复账本。

```powershell
$receipt = Get-Content .\BUILD-RECEIPT.json -Raw | ConvertFrom-Json
Get-FileHash .\OopsGuard-0.1.0-dev.2-win-x64.zip, .\OopsGuard-0.1.0-dev.2-source.zip
Expand-Archive .\OopsGuard-0.1.0-dev.2-win-x64.zip -DestinationPath .\dev2-test
Get-FileHash .\dev2-test\OopsGuard.dll
if ([Diagnostics.FileVersionInfo]::GetVersionInfo((Resolve-Path .\dev2-test\OopsGuard.dll).Path).ProductVersion -cne "0.1.0-dev.2+$($receipt.commit)") { throw 'DLL version mismatch' }
git clone --filter=blob:none --sparse -b oopsguard/dev https://github.com/xzsxhcs-gif/codex-deliverables.git OopsGuard-dev2-src
Set-Location OopsGuard-dev2-src
git sparse-checkout set OopsGuard
git switch -c oopsguard/local-accept-dev2 $receipt.commit
Set-Location OopsGuard
./scripts/Verify-Windows.ps1
./scripts/Test-VerifyArguments.ps1
```

## 验收顺序

- 1MORE S20PRO 在线，音量设 25%–30%。选该耳机与 Realtek，启用后在日志核对快照标量、静音位、时间，并先检查 Realtek 已静音。将耳机降至 8%，快照应仍是启用值。
- 播放低音量测试媒体，真实关闭耳机后再开机。记录离线与连接时间、3 秒稳定窗口、实际写回次数、Windows 读回音量、Realtek 静音和媒体暂停状态。记录是否再次出现约 2 秒瞬断。复测至少两次完整循环；观察同一循环是否只写一次。
- 如有失败先看“耳机快照采集/恢复未完成”的原因。未确认物理蓝牙耳机类型、端点变化、文件损坏或无法读回时应跳过；绝不以扬声器/虚拟设备替代目标。确认手动解除保护与原行为一致。
- 比对 Edge 和本机播放器的断连、暂停批次发起、来源、API 回执及总耗时，列出成功/拒绝/异常数。重启程序时耳机已在线应不写音量；关机重启、登录托盘和睡眠唤醒另列真实结果。
- 后续 Lenovo EH150P、自然耗尽电量、独占模式、外部录音测漏；TrafficGuard 本轮仅运行原流量回归，热点、VPN 切换和睡眠实测留后续阶段。报告中区分主观未听到与声学测量结果。

## 旧包溯源

dev.1 主 DLL 的 aecffd8cc76af7e18e7b82825f4454a566a06a87 是原云端临时项目仓库的提交。固定 GitHub 测试源码 d063ad8df1599565939ed36007d6d948baf28045 的 OopsGuard 子树为 99b76a8846aa31f02a32d00c66c05d40680f51d8，与临时仓库后继提交 9f89a5a 的根树完全相同；aecffd8 的树是 9c9b9633d252ff7d1e2cbb7a008fb4661f4b2bc9。两者存在源代码差异。先前运行包仅凭旧标记无法证明构建时工作区内容；不能把旧包强行归属 d063ad8。本次只以新构建凭据为准。
