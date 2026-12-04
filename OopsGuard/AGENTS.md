# OopsGuard 协作规则

适用范围为 OopsGuard 子目录。本阶段宿主仓库为 xzsxhcs-gif/codex-deliverables，既有项目独立于本项目。

- 云端 Agent 维护 oopsguard/dev、架构、跨平台策略、中文 UI 和模拟测试。功能分支使用 oopsguard/feature/*。
- 本地 DS Codex 在 oopsguard/local-test 编译、运行、适配设备，记录每项真实结果、SDK/系统版本与复现步骤，提交到该分支，与云端同步修复。
- 变更仅限 OopsGuard/。CI 配置随项目放在子目录。保留宿主 main 和其他项目。独立迁移后再按 main、dev、local-test、feature/* 使用分支。
- 模块默认关闭。音频只写已选端点，先持久化原静音状态，恢复前取得明确确认。流量守卫只观察并提醒；不改连接、路由或防火墙。
- 用普通用户权限开发及验收。实际硬件上的首次有声测试由本地用户知情进行。不要将本机原始日志、SSID、MAC、端点长 ID、个人路径、密钥或配置提交到公共仓库。
- 提交前运行 BUILD.md 中的构建和测试，更新 TEST_REPORT.md 与 HANDOFF.md。状态分别标为已实现、已编译、已自动化测试、待实机验证。验收依据是报告中的实测结果。
