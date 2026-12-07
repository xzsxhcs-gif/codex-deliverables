# 海盗币：法棍的远征

**PIRATE COIN: THE BAGUETTE EXPEDITION · 1.0.0**

操纵披着暗红斗篷的法棍，穿过盐蚀码头、走私者的密库和沉钟刑场。在铸币王座击败海盗币守护者，走到落币旁亲手拾起第一枚海盗币。

## 开始游玩

**[下载离线游玩包](https://github.com/xzsxhcs-gif/codex-deliverables/raw/refs/heads/pirate-coin-v1.0.0/Pirate-Coin/downloads/Pirate-Coin-Play-1.0.0.zip)**，解压后用桌面浏览器打开 `Pirate-Coin-Play.html`。

[完整源码与构建](https://github.com/xzsxhcs-gif/codex-deliverables/raw/refs/heads/pirate-coin-v1.0.0/Pirate-Coin/downloads/Pirate-Coin-1.0.0.zip) · [静态部署包](https://github.com/xzsxhcs-gif/codex-deliverables/raw/refs/heads/pirate-coin-v1.0.0/Pirate-Coin/downloads/Pirate-Coin-Web-1.0.0.zip)

| 交付形式 | 使用方法 |
| --- | --- |
| 单文件离线版 `Pirate-Coin-Play.html` | 保存后用桌面浏览器打开，即可开局。分享这一个文件即可带走字库、整套像素素材、配乐与音效。手机的聊天软件预览可能不执行脚本，手机首选网页链接或静态托管。 |
| 静态生产包 | 解压静态包，站点根目录应直接显示 `index.html`、`style.css`、`assets/` 和 `js/`。通过 HTTP(S) 打开。 |
| 完整工程包 | 包含源码、`dist/` 生产构建、概念参考、生成脚本、本文及设计、素材、测试文档。 |

玩家无需注册或登录游戏。战斗、存档、配乐和音效都在浏览器本地运行。站点的访问范围由托管方设置。更换浏览器、站点域名或离线文件位置时，可先导出存档。

## 操作

| 动作 | 桌面 | 手机 |
| --- | --- | --- |
| 移动 | WASD 或方向键 | 左侧摇杆 |
| 普攻 | 鼠标瞄准，按住左键连续攻击 | 按住「攻击」，自动瞄准最近的活动敌人 |
| 绝技 | 鼠标右键 | 「绝技」 |
| 翻滚 | 空格，按移动方向翻滚 | 「翻滚」配合摇杆 |
| 开箱、休息、过门、拾币 | 靠近后按 E | 靠近后点「交互」 |
| 暂停、继续 | Esc 或右上角暂停 | 右上角暂停 |
| 选择遗物 | 点击或按 1、2、3 | 直接点选 |

清场后北面石门开放。战斗房右侧潮钟可以额外召来一波敌人，每间最多两次。第一次拾币后，可在结算或「航海日志 → 远征记录」打开纪念凭证，保存为 PNG。军械、给养、披风和黑潮誓约都在营地工坊。

## 本地开发与部署

开发使用 Node.js 24 或更新版本。工程没有 npm 运行依赖，可在项目根目录执行以下命令。

```sh
npm test
npm run build
npm run dev
```

浏览器打开 `http://localhost:4173/`。服务也可用 `node scripts/serve.mjs --host 127.0.0.1 --port 8080` 启动。修改源码后重新运行 `npm run build` 并刷新页面。仅有 Python 时，可直接运行打包好的发布目录。

```sh
python -m http.server 8080 --directory dist
```

**GitHub Pages**　将 `dist/` 的内容上传至专用静态发布分支根目录。在仓库的 Pages 设置中选择相应分支与根目录。也可以把同一批文件上传到已有静态主机的任意子目录。保持整个目录结构及文件名大小写。举例，如果入口在 `/my-game/index.html`，资源应位于 `/my-game/assets/` 与 `/my-game/js/`。工程使用相对路径，游玩期间没有远程 CDN 依赖。

**生成适合转发的单文件**　`npm run offline` 会先重建生产目录，再在 `release/Pirate-Coin-Play.html` 内嵌模块、字体、许可证、图片和已启用的音轨。此文件可独立分发。普通多文件生产构建建议通过静态服务打开。

## 技术结构

| 位置 | 职责 |
| --- | --- |
| `src/core/data.ts`、`space.ts` | 数据表、种子路线、碰撞与安全出生点 |
| `src/core/game.ts`、`combat.ts`、`ai.ts` | 60 Hz 固定步长，房间进度、武器击中窗口、敌人和 Boss 状态机 |
| `src/render/` | 可缓存的地牢背景、角色脚点排序、武器轨迹、预警、闪白、粒子 |
| `src/assets/bank.ts` | 按清单载入精灵，解析帧行、FPS、尺度、锚点、握点 |
| `src/audio/` | 场景音乐、可交叉淡化的外部轨、原创合成配乐和音效 |
| `src/ui/`、`src/main.ts` | 键鼠与触控、HUD、菜单、纪念图、固定步长调度、焦点与屏幕适配 |
| `src/core/save.ts` | 版本化存档、货币账本、记录及待领奖励 |
| `public/assets/manifests/ASSET_MANIFEST.json` | 正式资源接入的生效注册表 |
| `src/assets/*.json`、`scripts/` | 临时素材作者子表、可重建像素资源、字体和发布工具 |
| `test/` | 模型单测、音乐竞态测试、浏览器键鼠与多指通关测试、音频及营地回归 |

现有场景画布和混音器已采用 TypeScript。Canvas 2D 的整数逻辑坐标、脚点圆碰撞、少量同屏实体和预绘制房间，能直接支撑这版俯视角战斗。沿用这一结构可保留已有素材，也让用户在没有网络包仓库时完成构建。构建工具利用 Node 的 TypeScript 转换功能输出标准 ES 模块，无需安装 Phaser 或 Vite。

## 资源替换

正式精灵和音乐的尺寸与路径见 `ASSET_REQUIREMENTS.md`。把文件放在对应子目录，更新已提交的运行时注册表后执行以下命令。

```sh
node scripts/manifest.mjs --check
npm run build
```

`npm run assets` 会根据四份作者子表重新生成注册表。使用这个命令前，应将正式素材修改同步回相应作者子表。普通构建会保留直接编辑的注册表。

四首正式配乐分别绑定 `menu/the_coinless`、`dungeon/beneath_the_salt`、`boss/the_gilded_tyrant` 和 `coin/a_single_coin`。收到文件，填写对应相对路径并将 `status` 改为 `ready`。已内置可循环的原创合成配乐，未提供或解码失败时仍能游玩。概念总图仅位于源码的 `public/assets/reference/`，发布构建会排除该目录。

## 存档

设置支持导出 JSON、导入预览、确认恢复及二次确认的重置。货币余额、历史累计、武器、设置、死亡和通关纪录分开记录。击败 Boss 时先保存待领奖励，刷新后「继续拾币」可恢复演出并领取。普通房间的实时战斗仅存在内存中。已获得的成就与首币纪念独立于余额。

## 测试、已知问题与下一版

实际通关记录、设备、手段与可复现命令见 `TEST_REPORT.md`。核心规则和数值见 `GAME_DESIGN.md`。素材来源与字体许可见 `ASSET_LICENSES.md`。

- Android 与 iOS 的真机游戏性能、Safari 音频恢复和分享面板仍需设备验收。触屏横竖屏已通过真实浏览器内核的触点模拟。
- 默认 10 房面向约 5–10 分钟的首次探索。熟练路线可以快于 5 分钟。战斗计时剔除暂停和选择遗物所用时间。
- 下一批优先替换主角、骸骨水手、守护者两阶段和首币，再接入四首正式配乐。后续调平衡时可先观察首次玩家的翻滚使用率、死亡房间和领取首币所用局数。

