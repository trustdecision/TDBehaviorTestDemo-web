# Pymobiledevice3 场景测试

此目录提供与 `../Selenium` 同名的 13 个风险场景入口，以及真实传感器性能测试入口。风险场景脚本会通过 USB 唤起 iPhone 普通 Safari，查找测试页；找不到时会把当前 Safari 标签打开到测试地址，然后通过 Web Inspector 连接。它不启动 SafariDriver。

## 准备

1. 解锁 iPhone，在 Safari 设置中开启“网页检查器”，用 USB 连接并信任 Mac。脚本会唤起 Safari；也可提前打开 `https://www.princekin6.com/TDBehaviorTestDemo-web/index.html#login`。
2. 脚本找不到测试页时，会将当前 Safari 标签导航至测试地址。真实传感器性能入口仍要求提前在普通 Safari 打开 HTTPS 页面并授权运动与方向权限。
3. 在本目录创建独立环境并安装依赖：

```bash
cd TDBehaviorTestDemo-web/Pymobiledevice3
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
python3 stationary_face.py --no-hold
python3 rapid_input_straight_mouse_moving_rhythm_input.py --input-interval-ms 280
python3 performance_ios_inspector.py --runs 5
```

风险场景支持 `--url`、`--udid`、`--page-id`、`--startup-wait`、`--input-interval-ms`、`--result-scroll-speed`、`--video`（仅人脸场景）、`--hold` / `--no-hold`。默认自动选择唯一连接的 iPhone，优先 USB；多台 iPhone 同时连接时用 `--udid` 指定。性能脚本同样自动识别设备，并按设备 UDID 生成独立原始数据文件。其余参数参见 `--help`。

## 采集口径

Web Inspector 在已有页面中执行 JavaScript。风险场景构造的 `TouchEvent`、`InputEvent`、`KeyboardEvent` 和 `MouseEvent` 均为 `isTrusted=false`，无法产生原生触摸压力、真实键盘输入、真实鼠标轨迹或系统相机输入。因此这些脚本用于检查 **Demo 导航、场景流程、SDK 事件处理和风险查询**，不保证与 Selenium 的 WebDriver 指针动作产生相同指标，也不能据此断言同名风险标签会命中。`straight_mouse_moving`、`straight_scroll` 会构造直线路径事件，但不是系统级动作。`stationary_face` 使用 Demo 的模拟活体流程；默认播放内置合成视频，`--video` 可将本机文件送入该模拟流程。

真实运动传感器性能脚本只观察已授权的硬件事件；每轮会校验陀螺仪和加速度计计数。它在 `../Selenium/performance_ios_inspector.py` 中共用实现，不依赖 Selenium。
