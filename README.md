# Clawd Mini

一只住在 1.47 英寸触摸屏里的桌面电子宠物。轻点它会开心，等你跑测试时它会思考，ComfyUI 采样时屏幕下方会显示真实的节点进度。拔掉电脑、改用独立 USB 电源，它仍然可以眨眼、互动和入睡。

![桌面浏览器中的 Clawd Mini 与操作面板](docs/images/desktop.png)

### 先在浏览器试玩

- **离线试玩**：下载 [Clawd-Mini.html](downloads/Clawd-Mini.html)，保存后用浏览器打开。这个文件内含整个模拟器，手机和电脑均可离线使用。GitHub 文件页面可点 **Download raw file**。
- **从源码运行**：在项目根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，打开 [本机模拟器](http://127.0.0.1:8000/simulator/)。静态网站只需部署 `simulator/` 下的三个前端文件及 `pet.wasm`。
- **GitHub Pages**：仓库设置 → Pages → Source 选择 GitHub Actions；在 Actions 手动运行 **Publish simulator to GitHub Pages**。工作流完成后，打开部署步骤提供的网址。
- 点选表情图鉴可预览全部 16 种动态表情。“恢复自动状态”切回控制台。点击任务完成通知可确认，左右滑动在宠物、任务、负载三页间切换。展开“协议监视器”可发送自定义 JSON 行，观察版本或长度错误如何被丢弃。

[查看手机浏览器截图](docs/images/mobile.png)

### 屏幕方向

下载的固件、网页模拟器和离线 HTML **首次启动都是横屏 320 × 172**。模拟器下方的“屏幕方向”可以切换安装朝向。实物固件在 `firmware/platformio.ini` 中配置 `CLAWD_ROTATION`，重新构建后生效。LCD 地址窗口、触摸映射、表情、中文字行与进度条一起调整。[四种方向及实机校验方法](docs/hardware.md#屏幕方向)

### 连接第一块板

1. 本项目的实物已确认是微雪 **ESP32-S3-Touch-LCD-1.47-M 带排针版（SKU 31199）**。第一版只需 USB 供电。板型决定引脚、面板初始化与烧录文件。[硬件核实记录](docs/hardware.md)
2. 下载 [1.0.0 固件包](downloads/Clawd-Mini-1.0.0-firmware.zip)，按中文教程先预览目标型号、版本、端口和四个写入区段，再确认是否烧录。[烧录与恢复入口](docs/flashing.md)
3. Windows 有 Python 3.11 时可双击 `Start-Clawd.cmd`。已打包程序见 [Actions 构建产物](https://github.com/xzsxhcs-gif/codex-deliverables/actions/workflows/build.yml)。用数据线连接、等待界面显示设备身份，再尝试发送一个“测试”事件。[安装、托盘、自启动、Codex 和 ComfyUI 配置](docs/windows.md)

### 代码结构

| 目录 | 职责 |
|---|---|
| `shared/core/` | 纯 C 状态机、手势、协议解码、中文字模及 RGB565 绘制器。固件编译为 Xtensa 机器码，模拟器编译为 WebAssembly。 |
| `firmware/` | PlatformIO 板描述、JD9853 SPI 显示、AXS5106L 触摸、原生 USB CDC。 |
| `desktop/` | Python/Tkinter/pystray 后台程序，身份识别、重连、系统负载采集和适配器。 |
| `integrations/clawd_comfy/` | 可选的只读 ComfyUI 进度接口，适合使用自制前端的场景。 |
| `simulator/` | Canvas 和静态界面。指针操作和 JSON 都送入同一个固件核心。 |
| `shared/protocol/` | 协议规范和跨目标共用的测试向量。 |
| `scripts/`、`.github/workflows/` | 交叉构建、浏览器测试、字体子集生成、Windows 打包及烧录。 |

### 修改与验证

调整表情轮廓可编辑 `shared/core/src/draw.c` 的姿态表。调整心跳、动画周期、长按阈值、超时与优先级可编辑 `shared/core/include/settings.h`。中文标签变更后，可用 Pillow 和 NotoSansCJK-Regular.ttc 执行 `python scripts/font.py 字体路径`。项目自带字模，日常编译不用安装中文字体。

```sh
python -m pip install -r desktop/requirements.txt -r scripts/test-requirements.txt
python -m unittest discover -s desktop/tests -v
python scripts/test_core.py                 # Linux/macOS，需要 cc
node scripts/test_wasm.mjs
python -m playwright install chromium
python scripts/test_browser.py
```

重新生成模拟器内核需 Zig 0.13.0：在 Bash 中运行 `ZIG=/path/to/zig bash scripts/build_wasm.sh`，再运行 `python scripts/offline.py downloads/Clawd-Mini.html`。固件构建使用 PlatformIO Core 6.1.18，步骤见烧录教程。README 中的截图由 `scripts/test_browser.py --screenshots` 生成。

[云端验收与实物待验项目](docs/verification.md) · [USB 协议与状态优先级](shared/protocol/README.md)

本项目原创代码使用 MIT 许可证。嵌入式中文字模源自 Noto Sans CJK SC，见 [字体许可](docs/licenses/Noto.txt)。PlatformIO 与 Python 依赖各自保留上游许可。
