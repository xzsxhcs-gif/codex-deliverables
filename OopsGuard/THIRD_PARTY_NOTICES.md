# 第三方依赖及授权

| 组件 | 用途与授权 |
| --- | --- |
| NAudio.Wasapi / NAudio.Core 2.2.1 | Core Audio 端点、静音与回调。NuGet 声明 MIT，包版权 © Mark Heath 2023。2.2.1 源树许可证在 licenses/NAudio-MIT.txt。 |
| WindowsDesktop / .NET runtime | 自包含发布随附 Microsoft 运行时。适用包内 LICENSE 与 THIRD-PARTY-NOTICES，发布脚本随运行包复制。 |
| Microsoft.Windows.SDK.NET.Ref | SDK 自动还原的 Windows API 投影。来自微软 NuGet 包，适用该包标示的 Windows SDK 条款。 |
| C#/WinRT | 使用投影随附的 WinRT.Runtime.dll，Microsoft MIT 文本在 licenses/CsWinRT-LICENSE.txt。 |
| GitHub Actions | checkout、setup-dotnet、upload-artifact 仅在 CI 运行，来自 actions 官方仓库，不进入桌面程序。 |

项目自身源码使用 MIT。Windows SDK 和运行时各自的分发条款继续适用。仓库只依赖官方 SDK、NuGet 包及 Windows 自带组件。调研中的 PowerToys、EarTrumpet、windows-audio-guard、TrafficMonitor 和 Sunshine 均未复制源码。可选 PolicyConfig 适配器使用接口标识和 ABI，自行实现调用。

[NAudio 2.2.1](https://github.com/naudio/NAudio/tree/v2.2.1) · [NuGet 包元数据](https://www.nuget.org/packages/NAudio.Wasapi/2.2.1) · [Windows SDK 条款](https://aka.ms/WinSDKLicenseURL) · [C#/WinRT](https://github.com/microsoft/CsWinRT) · [.NET 分发信息](https://github.com/dotnet/runtime)
