# Windows 构建与部署

## 直接运行

目标为 Windows 11 x64。解压完整的 OopsGuard-0.1.0-dev.2-win-x64.zip 到固定目录，双击 OopsGuard.exe。必须保留同目录 DLL、语言资源和许可证。此包自带 .NET CoreCLR 和 WPF Windows Desktop Runtime；无需管理员权限、Visual Studio、.NET SDK 或联网安装运行时。当前为未签名开发预览。软件首次启动时不会更改音频或开始记录网络。

## 从源码验证

需要 **.NET 10 SDK x64**。本次交叉编译为 **10.0.404**，global.json 允许 10.0.100 及后续 10.0 SDK 功能带。C++ 工具链、Windows SDK、MSBuild、Git 均不足以单独构建此 C# 项目。先检查 `dotnet --list-sdks`。如需安装，到 [微软 .NET 10 下载页](https://dotnet.microsoft.com/download/dotnet/10.0) 选择 Windows x64 SDK，或在用户同意安装后运行：

```powershell
winget install --id Microsoft.DotNet.SDK.10 -e
```

首次还原需要访问 NuGet 或带有对应包的缓存。运行时离线工作。直接依赖为 NAudio.Wasapi 2.2.1，传递依赖为 NAudio.Core 2.2.1。SDK 还原 WindowsDesktop 引用、Windows SDK .NET 投影及发布所需 win-x64 运行时。依赖授权见 THIRD_PARTY_NOTICES.md。

在含 OopsGuard.slnx 的目录打开 PowerShell：

```powershell
./scripts/Verify-Windows.ps1
```

脚本顺序执行锁定依赖还原、Release 编译、45 项核心模拟、win-x64 自包含发布和 WPF 启动冒烟测试。输出在 `artifacts/win-x64/`。UI 测试使用随机临时配置，两个模块默认关闭，会读取端点列表，无需配对耳机。若当前为无桌面环境，可加 `-SkipUiSmoke`，并在报告记录跳过。相同操作也可逐条执行：

```powershell
dotnet restore OopsGuard.slnx --locked-mode -m:1
dotnet build OopsGuard.slnx -c Release --no-restore -m:1
dotnet run --project tests/OopsGuard.Tests -c Release --no-build
dotnet publish src/OopsGuard.Desktop -c Release -r win-x64 --self-contained true -o artifacts/win-x64
./artifacts/win-x64/OopsGuard.exe
```

测试项目是返回进程退出码的可执行测试程序，应使用上述 `dotnet run` 命令。单独运行 `dotnet test` 不会执行该套模拟。

## CI 和独立迁移

Windows 流程位于本项目的 `.github/workflows/oopsguard-windows.yml`，使用 windows-2022 标准 runner，运行同一脚本，成功后保留 7 天产物。当前宿主的 OopsGuard 子目录中，GitHub 不会自动发现它。将 OopsGuard 子目录迁移为独立仓库根目录后，向 dev、local-test 或 feature/* 提交匹配的代码即可触发。托管 Windows runner 只覆盖构建和桌面启动；蓝牙和热点由本地 Agent 验收。[GitHub 工作流目录规则](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows)

## 恢复与卸载

在音频页点击“解除保护并恢复…”，读完提示后确认。离线设备稍后接回，再点同一按钮重试。原来已静音的设备会继续静音；原音量滑块保留。需要卸载时先完成恢复，在全局设置关闭开机启动，从托盘退出，再移除程序目录。需要保留统计时备份本机数据目录。若恢复记录损坏，先退出守卫，使用 Windows 声音设置手动核实各端点；保留恢复文件用于排查。

## dev.2 构建来源与打包

请用 PowerShell 7，在新检出的源码提交内运行 scripts/Verify-Windows.ps1，再运行 scripts/Test-VerifyArguments.ps1 验证 native 参数和四个阶段的失败退出。已编译桌面程序集的媒体方法引用检查见 Pack-Preview.ps1。打包单独使用全新的干净 Git 工作副本，在 OopsGuard/ 下运行下列命令；输出目录应位于仓库外且尚不存在。

```powershell
./scripts/Pack-Preview.ps1 -Destination (Join-Path $env:TEMP "OopsGuard-dev2-$(Get-Date -Format yyyyMMdd-HHmmss)")
```

该脚本核对 Git HEAD 和工作区，执行还原、构建、模拟、发布、WPF 冒烟、原生 argv/退出回归和已编译媒体方法检查，读回实际 DLL ProductVersion 后生成两个 ZIP、SHA256SUMS.txt 和 BUILD-RECEIPT.json。仅在 Linux 等无 Windows 桌面环境使用 -SkipUiSmoke 并保留跳过记录。官方构建不传入 SourceRevisionId；由 SDK 从 Git 读取。源码 ZIP 可构建，核对可追溯的二进制版本请使用固定 Git 提交。哈希文件中的 OopsGuard.dll 指解压后的主 DLL。
