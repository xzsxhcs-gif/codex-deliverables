# 板卡与设计依据

使用者已通过实物照片与官方资料确认目标为微雪 ESP32-S3-Touch-LCD-1.47-M 带排针版（SKU 31199）。同页的基础型号 SKU 为 31202。只使用板载 LCD、触摸和原生 USB，无需接线、焊接、联网或另购模块。请在烧录前核对实物型号。

| 项目 | 实现和依据 |
|---|---|
| 主控与存储 | ESP32-S3R8，16 MB Flash、8 MB 八线 PSRAM。PlatformIO 自定义板描述指定 16 MB 分区与 qio_opi。 |
| 屏幕 | JD9853，172 × 320 像素，4 线 SPI。在横置使用时，逻辑画布为 320 × 172。 |
| 触摸 | AXS5106L，通过 I²C 地址 0x63 读取 0x01 触点报告。rotation 1 对应 X=原始 Y、Y=原始 X。 |
| 通信 | USB Type-C 的数据线直接连 ESP32-S3：D− 到 GPIO19、D+ 到 GPIO20。使用硬件 USB Serial/JTAG 的 CDC 串口。UART0 不承载本项目的数据。 |
| 显示实现 | Arduino-ESP32 SPI/Wire；JD9853 命令参数取自厂商例程。RGB565 单帧缓冲 110,080 字节，整帧绘制后一次发送，目标 25 帧/秒。实际刷新率和撕裂待实测。 |

| GPIO | 用途 | GPIO | 用途 |
|---|---|---|---|
| 21 | LCD CS | 45 | LCD DC |
| 38 | LCD SCLK | 39 | LCD MOSI |
| 40 | LCD RESET | 46 | LCD 背光，高电平开启 |
| 41 | 触摸 SCL | 42 | 触摸 SDA |
| 47 | 触摸 RESET | 48 | 触摸 INT（接口定义，驱动轮询报告） |
| 19 | USB D− | 20 | USB D+ |

**资料冲突。** 英文规格表一处写作 72 × 320，产品页、同页 Features 段和实际示例均为 172 × 320。入门示例 `01_gfx_helloworld` 的构造器使用 RST=47，而同文件定义 LCD_RST=40。下载包 `03_lvgl_arduino_v8` 和原理图右下角的 GPIO 表一致，LCD_RST=40、TP_RST=47。原理图请直接看 PDF 图像。文本抽取可能把引脚表的行错位。示例复用 ST7789 的窗口寻址类，再发送 JD9853 专用初始化表。本项目保留 JD9853 寄存器序列、34 像素偏移和横置方向设置。

**更换开发板。** 管脚位于 `firmware/include/board.h`，面板初始化数据位于 `panel_init.h`，Flash、PSRAM 与 USB 构建选项位于 `firmware/boards/`。更换芯片、屏幕尺寸或旋转方向时还需更新面板驱动、触摸坐标和共享画布。新增型号应创建独立配置和烧录清单。

### 屏幕方向

**产品默认横摆，逻辑屏幕宽 320、高 172。** 面板资料中的 172 × 320 表示玻璃的原生坐标。固件使用 `firmware/platformio.ini` 中的 `-DCLAWD_ROTATION=1`，调整后重新构建。浏览器可在“屏幕方向”即时验证，刷新恢复默认。网页将所选安装视角朝向读者，反向安装时外壳的按键位置随之改变。

| 配置（厂商 rotation ID） | 画布 | MADCTL | 触摸：原始点 (rx, ry) → 屏幕点 (x, y) |
|---|---|---|---|
| **1 默认横屏** | **320 × 172** | 0x60 | (ry, rx) |
| 3 反向横屏 | 320 × 172 | 0xA0 | (319 − ry, 171 − rx) |
| 0 竖屏 | 172 × 320 | 0x00 | (171 − rx, ry) |
| 2 反向竖屏 | 172 × 320 | 0xC0 | (rx, 319 − ry) |

横屏将面板的 34 像素偏移应用到行，竖屏应用到列。所有朝向使用完整 55,040 像素。眼睛和嘴按画布中心定位，底部的标签与进度条按有效宽度排版，竖屏将辅助信息移到第二行。实机验收时看文字是否正立，分别从四角轻点，再从左向右、右向左滑动一次，核对页面与指尖方向。如果装壳后上下颠倒，可改为旋转 3 保留横屏。

### 排针扩展

本版的启动、触摸和宠物状态机都只依赖板载器件。AHT20、外部 LED、电阻与面包板可留给后续实验，固件没有外部传感器探测或等待步骤。官方原理图 P1 引出了 SCL/SDA，与板载触摸共用 I²C；后续驱动可复用板级总线，并在传感器缺席时继续运行。外部 LED 尚未分配 GPIO。

### 核对过的原始资料

- [微雪中文文档与规格](https://docs.waveshare.net/ESP32-S3-Touch-LCD-1.47/) · [厂商产品与规格](https://www.waveshare.com/esp32-s3-touch-lcd-1.47.htm) · [官方型号与 SKU](https://docs.waveshare.com/ESP32-S3-Touch-LCD-1.47)
- [官方原理图 PDF](https://files.waveshare.com/wiki/ESP32-S3-Touch-LCD-1.47/ESP32-S3-Touch-LCD-1.47-Schematic.pdf)
- [官方示例 ZIP](https://files.waveshare.com/wiki/ESP32-S3-Touch-LCD-1.47/ESP32-S3-Touch-LCD-1.47-Demo.zip) · [Arduino 示例说明](https://docs.waveshare.com/ESP32-S3-Touch-LCD-1.47/Arduino)
- 核对的示例包 SHA-256 为 `82510e02ac1fd8e4d14f42dacf552130f96b7536a45f49f90800b3f93b6c379c`。涉及 `Arduino/examples/03_lvgl_arduino_v8/03_lvgl_arduino_v8.ino`、`Arduino/libraries/esp_lcd_touch_axs5106l/`、`GFX_Library_for_Arduino` 1.5.9 的 ST7789 旋转实现。

可复核官方示例与项目驱动的一致性：

```sh
python scripts/check_vendor.py ESP32-S3-Touch-LCD-1.47-Demo.zip
```
