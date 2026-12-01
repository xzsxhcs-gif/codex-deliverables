# 首次烧录（Windows）

本包仅为微雪 **ESP32-S3-Touch-LCD-1.47-M、SKU 31199** 构建，固件 **1.0.0**，默认横屏 **320 × 172**（rotation 1）。请先核对订单、板上丝印或包装。非触摸版、其他尺寸和其他开发板请使用对应固件。原出厂程序会被替换，可先从微雪资源页取得出厂恢复说明。若原分区布局不同，部分原数据在写入范围内会被覆盖。

1. 安装 Python 3.11，在终端运行 `py -3.11 -m pip install esptool==4.8.1`。解压完整固件 ZIP 到同一文件夹，打开该目录的终端。
2. 用支持数据的 USB-C 线连接，在 Windows 设备管理器的“端口 (COM 和 LPT)”下找到插拔时出现的 COM 号。关闭串口监视器并从系统托盘退出 Clawd Mini。
3. 将下例的 `COM7` 换成实际端口。先运行预览，脚本校验四个文件的长度、SHA-256、板型、版本及允许的固定地址。

   ```powershell
   py -3.11 flash.py --port COM7 --board ESP32-S3-Touch-LCD-1.47-M --version 1.0.0
   ```
4. 决定覆盖原固件后，在同一命令末尾加上 `--write`。脚本要求输入与目标串口一致的确认文字。esptool 会检查 ESP32-S3 芯片，然后执行分段写入并校验。软件无法区分所有采用同一芯片的不同板型，型号以实物为准。
5. 烧完按 RESET。启动电脑端后应收到设备标识。若无法进入下载模式，按住 BOOT，点按 RESET，松开 BOOT，再查看设备管理器，端口可能已变化。

| 地址 | 内容 |
|---|---|
| 0x0000 | ESP32-S3 启动加载器 |
| 0x8000 | 16 MB 分区表 |
| 0xE000 | OTA 启动选择初始数据 |
| 0x10000 | Clawd Mini 应用 |

脚本只写清单列出的区段，不调用全片擦除。默认布局保留 0x9000 起的 NVS。若遇到端口被占用，先退出电脑端；无法识别 USB 时先换一根确认可传数据的线。烧录完成后可用普通 USB 电源单独供电运行。

从源码构建：在项目根目录执行以下命令，然后打开 `dist/Clawd-Mini-1.0.0-firmware.zip`。

```powershell
py -3.11 -m pip install platformio==6.1.18
py -3.11 -m platformio run -d firmware
py -3.11 scripts/package_firmware.py
```
