# USB JSON Lines v1

UTF-8，每条消息以 LF 结束，兼容 CRLF。LF 前限 512 字节（CR 占一个字节），最多 12 层嵌套，超长帧丢弃到下一个 LF。每帧先完成语法、UTF-8、版本、字段检查，再更新状态。忽略未知字段，拒绝未知版本、类型、任务来源和状态，不接受同一已知字段重复出现。协议仅展示本地固定状态标签，用户消息字段作为可忽略扩展处理。

| 方向 / 类型 | 字段与单位 |
|---|---|
| 板 → PC，hello | version=1，device=clawd-mini，board，firmware；每 1.5 秒发送。桌面端监听到标识后启用遥测。 |
| PC → 板，heartbeat | version=1；默认每 2 秒。板端 8.5 秒未见合法帧则清除远端状态。电脑端 7 秒未见设备标识会重新扫描。 |
| PC → 板，task | source=codex/comfyui；status=waiting/loading/running/testing/sampling/completed/failed/idle；progress 为 0–100 整数或 null/省略；queue 为含执行项的整数，0–65535。 |
| PC → 板，system | cpu/gpu/memory/vram 为 0–100 整数，null 表示不可用；locked/suspended 为布尔值。省略表示维持原值。gpu_temp（°C）和 apps_running 为扩展统计。 |

```jsonl
{"version":1,"type":"task","source":"comfyui","status":"sampling","progress":67,"queue":2}
{"version":1,"type":"task","source":"codex","status":"testing","progress":null}
{"version":1,"type":"system","cpu":35,"gpu":92,"gpu_temp":72,"locked":false}
{"version":1,"type":"heartbeat"}
```

**仲裁与手势。** 锁屏/挂起 > 完成或失败通知 > 活动任务 > 持续 GPU/CPU 高负载 > 触摸反馈 > 连接动画 > 待机/困倦。正在执行的任务优先于仅排队；同级活动按来源固定排序。完成通知保留 12 秒或点按确认，其间到来的下一项任务保存在后台。连续两次点按疑惑，第三次生气；静止长按 680 ms 放松；水平滑动至少 30 像素翻页。独立状态无互动 60 秒困倦、120 秒睡眠。供电中断后从待机重新启动。负载做指数平滑，进入阈值 86%、退出阈值 74%，均需持续 4 秒。所有时限、阈值及优先级见 `shared/core/include/settings.h`。图鉴预览仅由模拟器本地 UI 调用，不开放串口控制。

共享有效与无效帧样本见 `cases.json`，由本机 C 引擎测试和浏览器 WebAssembly 引擎测试共同消费。
