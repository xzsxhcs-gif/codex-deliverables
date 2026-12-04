# 调研与取舍

## 同类实现

| 项目 | 与本项目的关系 | 复用决定 |
| --- | --- | --- |
| [PowerToys](https://github.com/microsoft/PowerToys) | Windows 工具分模块启停，设置集中管理。MIT。 | 参考设置层次，首版保留单进程普通用户部署。 |
| [windows-audio-guard](https://github.com/Fantahun/windows-audio-guard) | 直接竞品，托盘运行、断连后暂停和静音、重连时恢复。调研时根目录未见许可证。 | 独立实现。OopsGuard 在连接正常时先锁定多个回退端点，并显式确认解除。 |
| [EarTrumpet](https://github.com/File-New-Project/EarTrumpet) | 支持按端点管理声音的 WPF 桌面工具。其许可证在 MIT 文本前附有排除特定实体条款。 | 参考用户交互；音频封装采用 [NAudio.Wasapi](https://www.nuget.org/packages/NAudio.Wasapi/2.2.1)。 |
| [TrafficMonitor](https://github.com/zhongyang219/TrafficMonitor) | 展示网速、历史用量等，许可证为 Anti-996 1.0 Draft。 | 独立实现 SSID 匹配和接口差分，不移植其代码。 |
| [Sunshine 的 Windows 音频接口说明](https://docs.lizardbyte.dev/projects/sunshine/v2025.921.42242/PolicyConfig_8h.html) | 标明默认端点设置接口 IPolicyConfig 未正式公开。 | 只采用接口标识和调用约定，自写窄适配器，默认关闭实验选项。 |

## Windows 能力、权限与边界

| 功能 | 使用的接口与普通用户范围 | 限制与设计 |
| --- | --- | --- |
| 设备与默认输出 | MMDevice 枚举 render 端点，IMMNotificationClient 接收端点增删、状态及默认角色回调。PnP Configuration Manager 读取控制器祖先，识别蓝牙总线。 | 决策按保存的完整端点 ID，界面用名称、总线提示和默认标记。驱动升级或重新配对可能产生新 ID。未识别传输类型仍允许手动选。 |
| 防外放 | NAudio 封装 IAudioEndpointVolume。可在端点未成为默认输出时设置 Mute，单独保存每个端点原值。 | 驱动实现硬件静音时也能作用于独占流。只有软件音量时，独占流可绕开它。未选端点、刚出现的 HDMI、驱动重置、外部主动解除静音至回调执行的间隔均可能漏音。应用启动前也无守护能力。 |
| 暂停 | GSMTC 枚举系统媒体会话，对 Playing 会话调用 TryPauseAsync，统计接受数。 | 由播放器实现，游戏、通话及未注册会话可能忽略。GSMTC 文档标示 globalMediaControl；未打包桌面进程受当前系统策略影响。重连后由用户决定是否播放。 |
| 耳机路由 | Windows 通常随重新连接选择默认设备。可选 PolicyConfig 只在所选耳机曾持有多媒体默认角色、连接恢复且当前默认仍是受保护端点时调用，并读回结果。 | 该 COM setter 无稳定兼容承诺，失败可打开声音设置。通讯角色和应用固定路由独立。首版不改其他角色、音量数值或播放器音轨。 |
| 热点及网卡 | NetworkStatusChanged、GetConnectedProfileAsync、GetConnectedSsid、NetworkAdapterId，与活动 Wireless80211 接口 GUID 匹配。 | 接口枚举只认当前连接的 SSID；同名热点无法识别物理手机身份。系统策略若拒绝读 SSID 则显示异常，可重试。不扫描邻居、不请求精确位置、不抓包。 |
| 流量 | GetIPStatistics 的每接口累计收发字节；只取一个匹配的 WLAN，连接期间每 5 秒查验 SSID 并取差分。 | 物理传输包含 VPN 封装、局域网流量；不与 VPN/TUN/TAP/以太网计数相加。运营商计费口径可能不同。多个同名物理连接只取其中一个，不聚合。 |
| 应用明细 | ConnectionProfile.GetAttributedNetworkUsageAsync，用户点击时按当前观测会话时间窗查询。 | 微软文档列出 networkDataPlanProvisioning 能力。未打包桌面程序可能得到拒绝、空集或延迟的系统归因桶。UI 单列结果与原因，不将明细加入总量。经本地报告 ETW Provider 可用；本版不启动 ETW 追踪、不提权。 |
| 托盘、启动和恢复 | NotifyIcon、HKCU Run、用户目录内的原子替换文件，manifest 为 asInvoker。 | 启动项在当前用户登录后运行。用户移动程序后需要重新打开自启动。通知可能受 Windows 勿扰模式影响，未读流量提醒另存本地。 |

调查依据：[MMDevice 通知](https://learn.microsoft.com/windows/win32/api/mmdeviceapi/nn-mmdeviceapi-immnotificationclient) · [端点音量与独占模式](https://learn.microsoft.com/windows/win32/coreaudio/endpoint-volume-controls) · [暂停请求](https://learn.microsoft.com/uwp/api/windows.media.control.globalsystemmediatransportcontrolssession.trypauseasync) · [Wi-Fi 与位置权限变更](https://learn.microsoft.com/windows/win32/nativewifi/wi-fi-access-location-changes) · [ConnectionProfile](https://learn.microsoft.com/uwp/api/windows.networking.connectivity.connectionprofile) · [应用用量与权限](https://learn.microsoft.com/uwp/api/windows.networking.connectivity.connectionprofile.getattributednetworkusageasync)

## UI 技术选择

WPF 自带适用于 Windows 11 的 Fluent 主题和系统、深、浅模式，能在同一 .NET 进程使用 Core Audio、WinRT 与 WinForms 托盘。WinUI 3 也适用，但首版无需引入额外的 Windows App SDK 部署依赖。使用 .NET 10 LTS，主机自包含发布。详见 [WPF Fluent 主题](https://learn.microsoft.com/dotnet/desktop/wpf/whats-new/net90) 与 [Windows App SDK 入门](https://learn.microsoft.com/windows/apps/windows-app-sdk/set-up-your-development-environment)。后续模块技术调查见 ROADMAP.md。
