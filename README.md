# **Web**

**测试demo:** https://github.com/trustdecision/TDBehaviorTestDemo-web

运行前参考 行为采集文档 https://en-doc.trustdecision.com/en/sdk/behavior-web 将 demo 中 TDBehaviorTestDemo-web/DemoConfig.js 参数修改为您自己的参数

```
const PARTNER = '';
const PARTNER_KEY = '';
const APP_KEY = '';
const COUNTRY = '';
```

**测试机器:** MacBook Pro A1707, macOS Ventura 13.7.8 (22H730), Safari 18.6 (18621.3.11.19.1)

## Performance Lab（Chrome）

手机上先通过 HTTPS 或 localhost 打开测试页，点击 **Request motion sensor access**。支持显式授权的浏览器会在用户点击时请求运动及方向权限；Android Chrome 会显示 accelerometer、gyroscope 的站点权限状态，并等待实际 `devicemotion` 读数。若提示 denied，请在浏览器站点设置中允许运动传感器。网页不能绕过浏览器拒绝、设备硬件限制或不支持的 API，也不能保证所有手机都有数据。

使用已连接的 Android Chrome 复跑真实传感器场景：

```bash
TDBehaviorTestDemo-web/Selenium/.venv/bin/python \
  TDBehaviorTestDemo-web/Selenium/performance_chrome.py \
  --browser android-chrome --device-serial 8ae7898a --runs 5 \
  --output doc/TDBehavior-Web-Android-Chrome-性能测试原始数据.json
```

`index.html` 右上角的 SDK 按钮可切换“集成 / 未集成 SDK”，切换时会重新加载页面。集成时加载 `https://static.trustdecision.com/tdbh/tdbehavior.min.js`，并要求实际版本为 `1.6.0`；未集成时不请求该文件，也不初始化 SDK。两种状态运行相同的 16 个场景，以比较页面性能。测试场景覆盖 `touch`、`click`、`scroll`、`textInput`、`keydown`、`mouse`、`application`、`orientation`、`scale`、`gyroscope`、`accelerometer`。Demo 不再加载解密脚本；详细结果展示 `collect` 返回码与加密 payload 长度，不显示解密后的各类采集计数。桌面 Chrome 的触摸、传感器、方向和前后台变化由测试页模拟；真机硬件采集需另测。

从父工程根目录复跑本机 Chrome 对照测试：

```bash
TDBehaviorTestDemo-web/Selenium/.venv/bin/python \
  TDBehaviorTestDemo-web/Selenium/performance_chrome.py --runs 5 \
  --output doc/TDBehavior-Web-Chrome-性能测试原始数据.json
```

结果与测试口径见父工程 [行为采集性能测试报告](../doc/行为采集性能测试报告.md) 的 Web v1.6.0 部分。



| 群控工具 | 风险标签 | 是否能触发 | 测试步骤 | 复现视频 | 结果 | 覆盖场景 |
| --- | --- | --- | --- | --- | --- | --- |
| **Selenium** version:v4.47.0（Python） 下载地址：[PyPI](https://pypi.org/project/selenium/4.47.0/) 官网：[selenium.dev](https://www.selenium.dev/) | rapid_input | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 rapid_input-rhythm_input.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602afc228fb22ff2c4af57639f697891bbff508d618166268d7443318cc4f16048e3196e59da7f28a1addb37817bd9ef28e4?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a60709c486a81f6b40bc097d57f7dbdd518a17bc72b26cd4a791753b4916bbafdacdafaf4a3cc16f5bec36f25494adbb4?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 rhythm_input 脚本在iPhone 按键精灵选择 rhythm_input 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了rapid_input； |  | 触发了rapid_input![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83f002efd8121a39c8deab091fe1057d60a3c99dd465d781af8e18b6082b80e2482518c7b4bed56f8a5?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化工具快速文字输入的场景； |
|  | rapid_touch | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 rapid_touch-repeat_touh-abnormal_touch.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a0d50ecb3f30f832e498db1b2fe5ba0cf28b6caefda7721bd9b213a11ca08fa4c39c237f10054133f41d18b15cf275a36?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a473a1bc8310192c0cb8fd7c80408ab481e1d8df28076aab3a35141f07c96cea849cc2dbe62dfdaeed43b6874e1cb9447?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 rapid_touch-repeat_touh-abnormal_touch脚本在iPhone 按键精灵选择 rapid_touch-repeat_touh-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了rapid_touch； |  | 触发了rapid_touch![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83fcaca01794a016637b7a2ede45681f105979c404f4737f920bff5bbdec8de2975811d3e1c89387f74?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化工具抢票的场景 |
|  | repeat_touch | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 rapid_touch-repeat_touh-abnormal_touch.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a0d50ecb3f30f832e498db1b2fe5ba0cf28b6caefda7721bd9b213a11ca08fa4c39c237f10054133f41d18b15cf275a36?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a473a1bc8310192c0cb8fd7c80408ab481e1d8df28076aab3a35141f07c96cea849cc2dbe62dfdaeed43b6874e1cb9447?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 rapid_touch-repeat_touh-abnormal_touch脚本在iPhone 按键精灵选择 rapid_touch-repeat_touh-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了repeat_touch； |  | 触发了repeat_touch![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83fcaca01794a016637b7a2ede45681f105979c404f4737f920bff5bbdec8de2975811d3e1c89387f74?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化工具抢票的场景 |
|  | same_touch | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 same_touch-center_touch-straight_scroll-abnormal_touch.txt成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83febc08b86c3a3f431ecc4a1a90fb03d0396300a49994749a1157289ea784858c770eeff954fb823c0?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a6d6e809e475597e6df28feb051da1478d58d5ffc1c51e7c232c30af1d8f18bc5a0c640cf3eeecb0084deca340b910e30?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 same_touch-center_touch-straight_scroll-abnormal_touch脚本在iPhone 按键精灵选择 same_touch-center_touch-straight_scroll-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了same_touch； |  | 触发了same_touch![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a822951806323f89643e7e7e70c68c4df277f314331a00fe172e60237077b7e354bdb245cbffee05fde5c63387cdabd18?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化工具抢票的场景 |
|  | center_touch | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 same_touch-center_touch-straight_scroll-abnormal_touch.txt成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83febc08b86c3a3f431ecc4a1a90fb03d0396300a49994749a1157289ea784858c770eeff954fb823c0?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a6d6e809e475597e6df28feb051da1478d58d5ffc1c51e7c232c30af1d8f18bc5a0c640cf3eeecb0084deca340b910e30?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 same_touch-center_touch-straight_scroll-abnormal_touch脚本在iPhone 按键精灵选择 same_touch-center_touch-straight_scroll-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了center_touch； |  | 触发了center_touch![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a822951806323f89643e7e7e70c68c4df277f314331a00fe172e60237077b7e354bdb245cbffee05fde5c63387cdabd18?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用通用自动化脚本群控不同类型设备的场景 |
|  | straight_scroll | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 same_touch-center_touch-straight_scroll-abnormal_touch.txt成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83febc08b86c3a3f431ecc4a1a90fb03d0396300a49994749a1157289ea784858c770eeff954fb823c0?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a6d6e809e475597e6df28feb051da1478d58d5ffc1c51e7c232c30af1d8f18bc5a0c640cf3eeecb0084deca340b910e30?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 same_touch-center_touch-straight_scroll-abnormal_touch脚本在iPhone 按键精灵选择 same_touch-center_touch-straight_scroll-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了straight_scroll； |  | 触发了straight_scroll![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a822951806323f89643e7e7e70c68c4df277f314331a00fe172e60237077b7e354bdb245cbffee05fde5c63387cdabd18?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化脚本滑动的场景； |
|  | rhythm_input | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 rapid_input-rhythm_input.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602afc228fb22ff2c4af57639f697891bbff508d618166268d7443318cc4f16048e3196e59da7f28a1addb37817bd9ef28e4?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a60709c486a81f6b40bc097d57f7dbdd518a17bc72b26cd4a791753b4916bbafdacdafaf4a3cc16f5bec36f25494adbb4?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 rhythm_input 脚本在iPhone 按键精灵选择 rhythm_input 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了rhythm_input； |  | 触发了rhythm_input![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83f002efd8121a39c8deab091fe1057d60a3c99dd465d781af8e18b6082b80e2482518c7b4bed56f8a5?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用自动化工具键盘逐个字符输入的场景； |
|  | abnormal_touch | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 rapid_touch-repeat_touh-abnormal_touch.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a0d50ecb3f30f832e498db1b2fe5ba0cf28b6caefda7721bd9b213a11ca08fa4c39c237f10054133f41d18b15cf275a36?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a473a1bc8310192c0cb8fd7c80408ab481e1d8df28076aab3a35141f07c96cea849cc2dbe62dfdaeed43b6874e1cb9447?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 rapid_touch-repeat_touh-abnormal_touch脚本在iPhone 按键精灵选择 rapid_touch-repeat_touh-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了abnormal_touch； |  | 触发了abnormal_touch![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a8169d9d9ddf3b83fcaca01794a016637b7a2ede45681f105979c404f4737f920bff5bbdec8de2975811d3e1c89387f74?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.使用本工具的所有场景 |
|  | stationary_face | ✅ | 使用 按键精灵手机助手 ([https://download.myanjian.com](https://download.myanjian.com/) v5.2.2) 版本打包 stationary_face-same_touch-center_touch-abnormal_touch.txt 成二维码![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602afc228fb22ff2c4afdbf83e09dd8438da8d98c680c5a12060a229d2ff9f4ce9d8beeba86362d1bebef3835433dd0293c2?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)iPhone 使用按键精灵扫描二维码 ![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a15464a86392b1bf53531df4dd721fc1da17242bcd1bec487908d5f466ff3109c1a89e6fa967cddeab52ea7a4b563d384?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb)获得 stationary_face-same_touch-center_touch-abnormal_touch 脚本在iPhone 按键精灵选择 stationary_face-same_touch-center_touch-abnormal_touch 脚本直接运行，自动化执行完成后，behavior_risk_label 触发了stationary_face； |  | 触发了stationary_face![img](https://alidocs.dingtalk.com/core/api/resources/img/5eecdaf48460cde513c0eb6e8d12a6014f419e889e68153a75b8339e1c4c2483ae8b6c4ee714dcdd8d68742cd653602a27905087190dd0b96362a8a076cee802932d4cc9418482dc6fe78cf2bcb1059f2d21b19ac60a6abcec25ae8d09d7f073?tmpCode=289991bc-aacf-4d8a-8629-502e5147b8eb) | 1.通过注入人脸攻击视频绕过人脸识别SDK的场景 |
|  | straight_mouse_moving | ✅ | 运行 [rapid_input_straight_mouse_moving_rhythm_input.py](Selenium/rapid_input_straight_mouse_moving_rhythm_input.py)，在隐私说明内沿固定横坐标拖动鼠标 |  | 触发了 `straight_mouse_moving` | 桌面浏览器直线鼠标移动 |
|  | center_click | ✅ | 运行 [rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py](Selenium/rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py)，观察下单按钮的中心点击 |  | 验证 `center_click` | 桌面浏览器居中点击 |
|  | rapid_click | ✅ | 运行 [rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py](Selenium/rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py)，下单按钮启用后快速点击 30 次 |  | 验证 `rapid_click` | 短时间连续鼠标点击 |

## Selenium 风险场景脚本

从 `TDBehaviorTestDemo-web` 目录运行。默认使用 Chrome 打开本地 Demo，也可以用 `--browser safari` 或 `--url` 指定浏览器和已部署的测试页面。

iPhone Safari 使用 `--browser ios-safari`。先在手机的“设置 → Safari → 高级”中开启“网页检查器”和“远程自动化”，解锁手机，并让 iPhone 与 Mac 连到同一 Wi-Fi。默认情况下脚本在 Mac 的 Wi-Fi 地址上临时提供测试页，退出时关闭服务；也可以用 `--url` 指定手机可访问的 HTTP/HTTPS 页面。有多台 iPhone 时用 `--ios-device-udid` 指定 `idevice_id -l` 输出的设备，脚本会打印实际选中的设备。若 SafariDriver 提示 `Some devices were found, but could not be used`，脚本会重试并显示设备连接状态。无线隧道断开时，请检查 Wi-Fi，必要时用数据线连接并在手机上信任这台 Mac，然后重新运行。

```bash
python3 Selenium/stationary_face.py --browser ios-safari
python3 Selenium/rapid_touch.py --browser ios-safari
```

此前记录中的 Safari 15.6.4、iOS 15.7.3 和设备 UDID `d09734a745e7a3113ea598cf421bc7786a71253b` 实际对应 USB 连接的 **iPhone 6s**；之前把 `devicectl` 中另一台 iPhone 15 Pro Max 误认为测试设备。iPhone 6s 上 `rapid_input_straight_mouse_moving_rhythm_input` 已完成风险查询，记录到 `text_input_count=47`、`text_input_source=32`，风险标签含 `rapid_input`、`rhythm_input`。SafariDriver 的键入行为有会话差异：`input` 有时在 `keyup` 后才到达，脚本会等待实际输入框值，必要时对未写入的字符再执行一次 WebDriver 键入。若仍只有键盘事件而没有输入，可能符合 [WebKit 键入缺陷 322938](https://bugs.webkit.org/show_bug.cgi?id=322938)；脚本会报错，不用脚本赋值伪造输入。iPhone 6s 的 SafariDriver 对 W3C `touch` 和 `mouse` 动作均返回 HTTP 501 `not implemented`，旧 `/touch/perform` 接口返回 404；[WebKit 已记录过同样的 501 响应](https://bugs.webkit.org/show_bug.cgi?id=218232)。普通场景导航退回页面点击时不构成真实触摸，不能用这种执行结果验证触摸指标。iPhone 不提供鼠标移动事件，因此 `straight_mouse_moving` 只能在电脑浏览器验证。若需要传感器指标，建议用 `--url` 指向 HTTPS 测试页。

Android 真机 Chrome 使用 `--browser android-chrome`。默认通过 ADB 将 Demo、`dist` SDK、图片和测试视频复制到手机 Chrome 的 `/sdcard/Android/data/com.android.chrome/files/Download/TDBehaviorTestDemo-web`。手机 Chrome 不加载该目录的 `file://` 测试页，因此脚本同时启动本机临时 HTTP 服务，通过 ADB 反向端口让手机访问同一套项目文件；退出时关闭服务。可使用 `--device-serial` 选择设备、`--device-dir` 调整复制目录，或用 `--url` 指定已部署的 HTTP/HTTPS 页面并跳过复制。脚本会按手机 Chrome 主版本查找 Mac 上缓存的 ChromeDriver；缓存未命中时从 Chrome for Testing 自动下载并缓存 Mac 版驱动，无需手动指定。首次下载需要网络访问。`rapid_click` 为 WebDriver 鼠标指针动作，在手机浏览器上应核对实际事件和指标。

```bash
python3 Selenium/rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py \
  --browser android-chrome --device-serial 8ae7898a
```

所有场景脚本在测试页就绪后默认立即开始。录制时可传入 `--startup-wait 10`，预留 10 秒选取浏览器窗口并开始录制。

首次运行时创建 Demo 自己的虚拟环境并安装依赖：

```bash
python3 -m venv Selenium/.venv
Selenium/.venv/bin/python -m pip install -r Selenium/requirements.txt
```

当前 Python 缺少 Selenium 时，脚本会自动使用 `Selenium/.venv`。虚拟环境存放在本机，Git 跟踪依赖清单。

| 脚本 | 测试步骤 |
|---|---|
| [rapid_input_straight_mouse_moving_rhythm_input.py](Selenium/rapid_input_straight_mouse_moving_rhythm_input.py) | 逐字输入测试账号和密码，沿固定横坐标拖动隐私说明到底，同意后登录。覆盖 `rapid_input`、`rhythm_input` 和 `straight_mouse_moving`。默认目标间隔 240 ms。用 `--input-interval-ms 0` 测快速输入 |
| [rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py](Selenium/rapid_touch_repeat_touch_abnormal_touch_same_touch_center_click_rapid_click.py) | 进入抢票页，在同一位置执行 50 次 WebDriver 触摸，下单按钮启用后追加 30 次快速鼠标点击，再提交订单、确认支付。用于验证 `rapid_touch`、`repeat_touch`、`abnormal_touch`、`same_touch`、`center_click` 和 `rapid_click` |
| [same_touch_center_touch_straight_scroll_abnormal_touch.py](Selenium/same_touch_center_touch_straight_scroll_abnormal_touch.py) | 输入测试账号和密码，在隐私说明内做固定横坐标的鼠标拖动，再同意并登录 |
| [stationary_face.py](Selenium/stationary_face.py)、[stationary_face_same_touch_center_touch_abnormal_touch.py](Selenium/stationary_face_same_touch_center_touch_abnormal_touch.py) | 进入人脸页、点击 Replay Attack Test、等待模拟活体结果、点击 Confirm、显示风险查询结果。脚本不要求返回 `stationary_face` 标签；可用 `--startup-wait` 预留录屏准备时间。用 HTTPS 或 localhost 运行 Demo。 |

```bash
python3 Selenium/rapid_input_straight_mouse_moving_rhythm_input.py --browser safari --hold
python3 Selenium/rapid_input_straight_mouse_moving_rhythm_input.py --input-interval-ms 0
```

脚本默认在交互式终端保留浏览器到按下 Enter，使用 `--no-hold` 可在输出结果后退出。结果弹窗出现后会自动缓慢滚动到底部；可用 `--result-scroll-speed` 调整速度，默认每秒 180 CSS 像素。此滚动操作改变页面滚动位置，不是设备真实触摸。结果弹窗和脚本直接显示风险查询接口返回的 JSON。配置 PARTNER_KEY 后，Demo 获取设备指纹 blackBox，再与行为 payload 一同提交。指纹获取失败、网络错误、HTTP 错误和服务端失败消息会直接显示在结果弹窗和脚本输出中。桌面鼠标拖动应核对鼠标轨迹指标。人脸页只验证摄像头场景的行为采集和本地模拟流程，不能代替生产活体服务。

## Web 人脸活体测试

人脸场景使用本地模拟活体界面，不依赖远程人脸识别服务。点击 **Start** 后，Demo 请求本机摄像头，并依次显示“向左转头、向右转头、点头、眨眼”提示；点击 **Replay Attack Test** 后，使用工程内的 `TDBehavior_TEST_SYNTHETIC_liveness_replay.mp4` 作为本地回放流，进入同样的提示流程。

运行 `python3 Selenium/stationary_face.py --browser android-chrome` 可执行完整回放与风险查询。WebDriver 脚本相当于重放预设操作；AutoTouch 的录制、结束录制、保存和杀死 iOS App 是 iOS 工具上的手动步骤，不由此脚本执行。脚本根据风险查询是否成功返回退出码，不检查风险标签。

该页面用于向客户演示采集和防护流程，结果明确标记为 `simulated`，不会把视频注入真实人脸识别 SDK，也不会替换第三方页面的摄像头输入。生产环境应由服务端校验活体会话、随机挑战、实时性和最终识别结果。
