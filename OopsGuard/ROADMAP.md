# 路线图

## 当前里程碑

1. 开发预览：两项守卫、恢复记录、中文桌面和本地提醒，附交叉构建和模拟结果。
2. 本机验收：按 TEST_PLAN 在两款耳机和多网卡环境下测量。阻断问题在 oopsguard/local-test 修复并回归。
3. 独立迁移：本地 Agent 获得迁移指示后保留子目录历史，激活专属 Windows CI，完成验收再发布稳定版本。

## 后续候选，仅设计储备

| 模块 | 技术方向与可借鉴方案 | 首要限制与权限 |
| --- | --- | --- |
| LibraryGuard | 解析 AD24 项目路径、库清单和 Altium 导出的编译诊断，对照原理图库与封装。 | 用户授权的工程目录可读；库查找顺序、IntLib、数据库和在线库需分别验证。 |
| SaveGuard | 文件系统事件合并写入，借鉴 restic 的版本化与恢复验证。 | 文件锁、监听缓冲溢出、磁盘不足；先支持用户可读写目录。 |
| ProjectGuard | 从明确支持的编辑器插件读取 dirty 状态。 | Windows 无通用跨应用“未保存”信号，按产品实现。 |
| MicGuard | 调查 Core Audio 捕获端点会话及系统隐私提示。 | 进程身份、独占模式与设备访问策略会限制覆盖；无需录音。 |
| ShareGuard | 参考 ShareX 的捕获边界，研究自有窗口 SetWindowDisplayAffinity、共享前手动检查。 | 不能普遍遮蔽其他进程的窗口，第三方会议共享状态需合作接口。 |
| ClipboardGuard | 研究 AddClipboardFormatListener，参照 CopyQ 的格式处理，敏感分类仅本机短暂执行。 | RDP、非文本格式、剪贴板竞争；不存正文。 |
| USBGuard | WM_DEVICECHANGE 提示拔插，后续研究系统安全弹出。 | 忙卷可能被系统否决；绝不把观察到移除解释为已安全落盘。 |
| PowerGuard | WM_POWERBROADCAST、GetSystemPowerStatus 检测交流转电池。 | 台式机或无电池设备断电后无法事后提醒。 |
| DownloadGuard | 用户选定目录、DriveInfo.AvailableFreeSpace 和下载器扩展。 | 未知最终大小、网络盘配额、浏览器沙箱限制。 |
| UpdateGuard | Windows Update Agent 的重启状态及系统事件。 | 策略和权限因设备而异，计划只读提示，不更改系统更新。 |

[Altium 文件库](https://www.altium.com/documentation/altium-designer/components-libraries/file-based-libraries) · [restic](https://github.com/restic/restic) · [ShareX](https://github.com/ShareX/ShareX) · [窗口捕获边界](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-setwindowdisplayaffinity) · [CopyQ](https://github.com/hluk/CopyQ) · [Windows 设备事件](https://learn.microsoft.com/windows/win32/devio/wm-devicechange)
