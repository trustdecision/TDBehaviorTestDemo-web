# TDBehaviorTestDemo-web

使用同一套 Web SDK 测试登录、注册、抢票、摄像头交互和采集性能。页面布局、按钮和测试顺序参考 TDBehaviorTestDemo-iOS。

## Web

**测试 Demo** [TDBehaviorTestDemo-web](https://github.com/trustdecision/TDBehaviorTestDemo-web)

运行前参考 [Web & H5 行为采集 SDK 接入文档](https://en-doc.trustdecision.com/reference/behavior-web)，在 `TDBehaviorTestDemo-web/DemoConfig.js` 填写与 iOS Demo 同名的四个测试参数。

```js
const PARTNER = '';
const PARTNER_KEY = '';
const APP_KEY = '';
const COUNTRY = '';
```

**测试机器** MacBook Pro（15 英寸，2017 年款，型号标识符 `MacBookPro14,3`），四核 Intel Core i7-7820HQ 2.90 GHz，16 GB 内存。运行 macOS Ventura 13.7.8（22H730）和 Safari 18.6（18621.3.11.19.1）。[Apple 机型识别](https://support.apple.com/en-gb/108052)

## 启动

macOS Safari 可以直接打开本目录的 index.html。使用 `index.html#performance` 进入性能页，未配置 SDK 测试凭据时自动运行基线。所有按钮仍可操作，登录、注册和支付的 SDK 采集会提示配置。URL 中的 account、password 参数不会被读取。不要通过 URL 传递凭据。

在 TDBehavior-web 根目录执行：

```bash
npm run build
python3 -m http.server 8080
```

打开 [测试 Demo](http://localhost:8080/TDBehaviorTestDemo-web/)。入口加载父目录 dist 中的生产版 SDK 和 Demo 解密映射。推荐通过 HTTP 或 HTTPS 测试联网鉴权和风险查询，浏览器可能拒绝来自 file 页面的跨域请求。真机拍摄需要使用 HTTPS，localhost 可用于本机调试。

DemoConfig.js 默认使用父目录 dist/demo.html 的本地测试配置。页面使用 PARTNER、APP_KEY 和 COUNTRY 初始化 SDK，并根据 COUNTRY、PARTNER 和 PARTNER_KEY 生成风险查询地址。PARTNER_KEY 为空时只显示本地采集结果。测试时使用虚拟账号和密码。生产网站的风险查询应由服务端保管和使用 PARTNER_KEY。

## 能力测试

| 场景 | 操作 | 检查结果 |
|---|---|---|
| 登录 | 输入账号、密码并同意隐私说明，再点 Log in | 采集返回码、解密后的输入和焦点指标 |
| 注册 | 输入账号、密码及确认密码并同意隐私说明 | 参数校验、注册窗口的采集指标 |
| 抢票 | 选择日期和席位，在 10 秒倒计时结束后提交并点 Pay Now | 触摸、点击、页面与风险查询结果 |
| 人脸页面 | 启用摄像头后点 Confirm | 本次摄像头会话中的行为指标 |
| 本地视频 | 在 Replay Attack Test 中选择自有测试视频 | 本地预览。视频不进入摄像头流，页面不运行活体引擎 |

隐私说明内嵌在 index.html 中，登录和注册共用一个滚动面板。滚动到底后可以同意。桌面可按住鼠标左键向上拖动正文，采集后比较 mouse_path_length 和 mouse_curve_length。使用真机触屏在面板内滑动时，比较 scroll_path_length 和 scroll_curve_length。面板文字是供测试使用的摘要。此 Demo 的账号注册、登录和订单均为本地测试流程，不创建真实账户或订单。抢票提交先显示 1.5 秒处理提示，再弹出支付确认，采集和风险查询则显示单独的进度窗口。

## 性能测试

进入 Performance Lab，点击 Run Full Performance Test，结束后在 View Detailed Results 查看分场景数据和 collect 结果。Download Detailed Results 导出 performance_result.json。

从 `/TDBehaviorTestDemo-web/?baseline=1#performance` 打开同一测试，可运行暂停 SDK 采集的基线。基线使用相同的页面负载，并跳过 collect。

测试按 iOS 的顺序运行 idle_and_sensors、tap、scroll_swipe、screen_edge_pan、pinch_scale、text_input、focus_switch、dialog、screen_switch、orientation_switch 和 collect。动作数和间隔由 performance.js 控制。带 simulated 的记录是页面合成负载，其 isTrusted 和输入来源可能与真机手动输入不同。验证风险标签时，请使用浏览器里的实际操作并核对风险服务返回。

| 性能数据 | Web 口径 |
|---|---|
| 帧数和慢帧 | 使用 requestAnimationFrame。分场景和总体返回超过 24 ms、32 ms、700 ms 的帧数，以及 P50、P90、P95、P99 和最大帧间隔 |
| 主线程卡顿时间 | 汇总慢帧间隔，作为页面响应性观测。iOS 的进程 CPU 时间没有等价浏览器接口 |
| 内存变化 | 使用浏览器提供的 JS heap，用量不可读时显示 Unavailable |
| Collect time | 从调用 SDK 到同步返回的耗时，等待异步结果的时间包含在该场景的 elapsedMs |
| 传感器与方向 | 记录浏览器上报的真实事件。请在方向步骤中旋转设备两次，未收到足够事件时明确标记 |
| 屏幕边缘手势 | 在页面内模拟触摸路径，Web SDK 无 iOS 原生屏幕边缘识别指标 |

摄像头预览只调用浏览器 MediaDevices。iOS 原生人脸活体检测及其视频注入测试不适用于此 Web Demo。Web 结果与 iOS 结果应按相同场景比较，CPU、内存和原生手势字段分别按所属平台的口径解读。
