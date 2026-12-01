---
title: apps/demo
source_hash: d9ef963cc535e004
---

演示应用：主讲人的页面、任务队列和 agent 循环。它是设计允许的两段自有代码之一（[`../../docs/demo.md`](../../docs/demo.md) 第 6 节）。这里是为 Local 方案做的精简版演示：第一幕（合影）和第三幕（限流、被拦下的出站请求、一个请求的 trace）。怎样把它作为一场演示来运行：见 [`../../docs/runbook.md`](../../docs/runbook.md)。

自 2026-11-30 起，它只有**一个页面、一个用户**（负责人的决定，[`../../docs/design.md`](../../docs/design.md) 第 10 节）：主讲人的控制台，开在他的 MacBook 上，投到大屏上的也是它。没有观众投票，也没有给手机用的页面。这个页面是什么、由什么驱动，见下面的 "页面"。

## 一个任务做什么

![已实现的第一幕：主持人的页面、Agentgateway、演示应用与 harness、Mac 上的模型、沙箱、同时发出三个请求并带后备的图像服务商，以及投在大屏上的同一个页面](../../docs/assets/diagrams/demo-act1-zh.svg)

*一个任务，编号与下面的列表一致。虚线框在设计里有，但尚未实现。*

1. 主讲人的页面用浏览器的摄像头拍下会场照片；按下 Start 时，把照片和他选的主题一起发出：一个请求，经过 Agentgateway 的公开监听器。
2. 任务取用已经备好的沙箱（OpenSandbox SDK，gVisor，以网关的 egress 监听器作为 HTTP 代理），把照片放进去。一个沙箱只服务一个任务，之后就删除；它只是在任务之前提前启动。
3. 任务取用已经备好的 DeepSeek Harness 运行时，它通过 SDK 启动，带一份生成的 profile patch（[`ail_demo/agent.py`](ail_demo/agent.py)）：模型 provider 和唯一的 MCP server 都是 Agentgateway，各自带着该任务的 `traceparent`；harness 自带的工具（shell、文件、web、subagent）都关掉，所以 agent 手里正好只有网关 `/mcp` 端点提供的那些；会话日志上传和遥测都关闭。一个运行时只服务一个任务。它的 trace id 在启动时选定，取用这个运行时的任务沿用这个 trace id。
4. agent 使用 Qwen3-4B，经网关发起三次工具调用，每轮模型调用一次：沙箱里的 `normalize`（上传的文件第一次被解码的地方）、带着它根据主题说明写出的提示词的 `edit_image`、沙箱里的 `finish`（加标签）。`edit_image` 立即应答，编辑在 agent 发起第三次调用的同时继续进行；`finish` 在沙箱里等编辑后的图片。
5. `finish` 一写出图片，应用就把它展示出来，此时 agent 还在写它的结束语；然后应用删除沙箱，关闭运行时，并启动下一个沙箱和运行时。

应用不采信 agent 自己的说法。只有 `edit_image` 确实产出了图片，任务才算完成；否则 agent 再得到一次机会，之后任务失败。如果 agent 在编辑之后没有做最后一步就停下，应用会在同一个会话里提醒它一次，这样这一步仍然是它自己的工具调用；屏幕上会显示这次提醒。如果它还是不做，应用就自己运行这一步，屏幕上也会这样写明。

## 一个任务有多快

负责人的目标（2026-11-29）是从 "Start" 到出图在 10 秒以内，同时 agent 确实在规划，并经网关、在沙箱里、带链路追踪地调用工具。

**测量结果，最终配置，真实的提供方，agent 完成全部三次调用：8.5 到 9.7 s，中位数 8.8 s，11 个任务全部如此**（2026-11-29，Mac Mini，开启链路追踪，一张合成的集体照，主题轮换，每个任务都在屏幕显示沙箱和运行时已备好 3 s 之后启动）。十分钟没有任务之后（演示时就是这种情况）：9.9 s；再隔一分半钟的两个任务分别是 8.9 和 8.7 s。**这不是保证**：当天晚些时候，在两个刚建好的集群上，部署后几分钟、Mac 上还有别的工作在运行时，七个任务用时 8.2 到 12.3 s，只有两个在 10 s 以内（其中三个任务里，图像提供方用了 3.5 到 4.5 s，而不是 3 s）。用最终配置运行的 22 个任务里，16 个在 10 s 以内，没有一个超过 12.3 s。在这些改动之前，同样的任务要 24 到 39 s。

8.8 s 花在哪里（一个任务，取自它的 trace）：

| | 秒 |
| --- | --- |
| 把照片放进已备好的沙箱 | 0.1 |
| harness，直到它的第一次模型调用 | 0.3 |
| 模型第 1 轮：决定调用 `normalize`（输出约 65 个 token） | 2.0 |
| 沙箱里的 `normalize`，经网关 | 0.5 |
| 模型第 2 轮：读结果，写提示词，调用 `edit_image`（输出约 40 个 token） | 2.5 |
| 图像提供方，0.4 兆像素 | 2.9 to 3.2 |
| 同时：模型第 3 轮，调用 `finish`，它等图片 | (1.3) |
| 编辑后的图片进沙箱，加标签，读出图片 | 0.3 |
| 出图之后：agent 的结束语 | (1.2) |

改了什么，以及测得每项改动的效果：

| 改动 | 之前 | 之后 |
| --- | --- | --- |
| 沙箱在任务之前提前启动 | 任务内 5 到 14 s | 0.04 到 0.4 s（上传照片） |
| harness 运行时提前启动，并在一个用完即弃的会话里跑一轮，付掉 harness 较慢的第一轮，同时把系统提示词和工具列表放进模型服务的缓存 | 第一次模型调用之前 3.0 s | 0.3 s |
| 编辑与 agent 并行运行；`finish` 等它 | 图像耗时和模型第 3 轮一前一后 | 两者重叠：少约 1.3 s |
| `finish` 写出图片时就展示 | 要等 agent 的最后一轮（1.2 到 2.5 s） | 不等 |
| llama.cpp 根据上下文的 n-gram 预测成串的 token，并在一个批次里校验（`--spec-type ngram-mod`）：一次工具调用大部分是在重复模型刚读到的内容 | 每秒 27 到 31 个 token；第一次工具调用 2.6 s | 每秒 43 到 51 个 token；1.65 s |
| 要写的 token 更少：用 `normalize` 和 `finish` 代替两个路径；去掉 `job_id` 参数（模型会把 34 个 token 的沙箱 id 填进去）；简短的主题说明；最后一个词用 "done" | 图像调用最多 104 个 token | 约 40 个 |
| 输出 0.4 兆像素，而不是提供方默认的 1 兆像素 | 3.6 到 4.8 s | 2.7 到 3.3 s |
| 只要有备好的沙箱和运行时，就每 40 s 把任务要走的路径走一遍（经网关在等待中的沙箱里执行一条命令，往里放一个文件，让等待中的运行时在一个用完即弃的会话里跑一轮） | 空闲 12 分钟后的第一个任务：14.1 s（模型服务读 100 个 token 用了 4 s）；只让模型保持唤醒时：12.8 s | 空闲 10 分钟后 9.9 s |
| 在服务端关掉 Qwen3 的 thinking 块（`--reasoning-budget 0`） | 8 个任务里有 1 个失败：模型把工具调用写在了空的 thinking 块里 | 此后的 37 个任务里没有 |

试过后放弃的：

- **在任务自己的会话里做一轮预热**。它在任务的上下文里留下了一轮对话，模型随后调用工具的顺序就错了（4 个任务全错）。预热现在在它自己的会话里运行。
- **在一轮模型调用里发出全部三次工具调用**。要求放松一些时，模型会这样做。这更慢，不是更快：整轮写完之前什么都不会运行（约 210 个 token，4.7 s），所以编辑开始得更晚。
- **提供方的其他模型**。`qwen-image-2.0-pro`：12.8 s。`qwen-image-2.1-turbo`：同样尺寸下 4.5 s。`qwen-image-3.0`：32 s。提供方没有这个 API 的异步变体，就算有也不会更快。
- **agent 已经在运行时再把照片放进沙箱**（0.1 到 0.4 s）：没有做，因为备好的沙箱如果已经失效，必须在把它的 id 告诉 agent 之前换掉。
- **更小的本地模型**（Qwen3-1.7B，大约快一倍）：下载了，没有试；不用它也达到了 10 s 以内，而工具调用的质量是个风险。
- 没有试过的：llama.cpp 的 flash-attention 和 KV cache 设置，第二个 slot。

它取决于什么，直说：

- **运气**。等待中的运行时每次做保持唤醒的那一轮要一两秒，如果任务恰好在这时启动，就要等它：见过一次，11.1 s。另外，从外部对模型做的检查（`hack/preshow.sh`、`make verify`）会把 agent 的提示词挤出模型服务的缓存，直到下一次保持唤醒的那一轮，最长 40 s 之后：在这中间启动的任务用了 10 到 11 s。
- **必须有东西备好**。没有备好的沙箱和运行时就启动的任务（紧接着另一个任务，或者重启之后），要么等它们备好，要么自己创建，要多花约 8 s（测得：在前一个任务之后 1.5 s 启动的任务用了 19.9 s）。屏幕上的时钟包含这段等待。演示前检查和屏幕上的状态都会显示是否已备好；一个任务结束后，需要 5 到 15 s。`AIL_WARM=off` 关闭提前启动。
- **Mac 要空闲**。这些数字是在同一台 Mac 上还有别的工作在运行时测的（load average 3 到 5）。负载更重时，同样的任务用了 11 到 16 s；节点卡顿时还要长得多。
- **提供方**。最后几轮测试里是 2.7 到 3.3 s；当天约 80 次调用里见过两次 7 到 8 s。同时发三个请求，有一次得到了 HTTP 429（`Throttling.RateQuota`）。
- **agent**。关掉 thinking 块之后，37 个任务全部由 agent 按顺序用三次调用完成。有一次，在长时间空闲之后，它传过去的是提示词参数的描述，而不是提示词；工具现在会拒绝这种情况，并告诉它该发什么。

### 真正的 agent 的代价

**负责人的决定，2026-11-29：保留真正的 agent**。模型自己规划、自己发起工具调用，经网关，在沙箱里，带链路追踪；10 s 以内是目标，不是把任务写成脚本的理由。代码里没有混合方案，也没有脚本化的变体。

为了让这个选择的代价看得见：做决定的过程中，两个变体都实现并测量过，之后删除了。由应用运行两个沙箱步骤、agent 只写提示词并发起图像调用时，四个任务用时 6.8、7.4、8.8 和 11.8 s：比真正的 agent 少约 2 s。完全没有 agent、没有模型时，三个任务用时 4.1 到 4.3 s（第四个 10.9 s，当时提供方用了 8 s）：少约 4.5 s。这 2 到 4.5 s 就是编辑之前那两轮模型调用的代价。

用真正的 agent 时，每再省一秒要付出什么：编辑之前的两轮模型调用是 4.5 s。快一倍的模型（Qwen3-1.7B）也许能省约 1.5 s，风险是工具调用变差；没有试。图像提供方的 3 s，没有找到更省的设置；0.26 兆像素是文档写明的最小值，没有试。

### 页面

只有一个页面，由应用以三个普通文件提供（[`ail_demo/static/`](ail_demo/static/)：`console.html`、`console.css`、`console.js`）：没有构建步骤，没有框架，不从别处加载任何东西，并用 `Content-Security-Policy` 让浏览器守住这一点。它是为投影设计的：所有尺寸都跟随窗口，所以在 1366x768 和 1920x1080 下是同一幅画面；深色主题，正文对比度不低于 9:1，除了尚未发生的步骤（故意调暗）之外，没有低于 6:1 的文字。

| 部分 | 显示什么 | 由什么驱动 |
| --- | --- | --- |
| 顶部 | 运行的是哪个图像后端、是否有沙箱备好、链路追踪是否开启、页面是否连着；任务的时钟 | 应用的状态，经一条 WebSocket 推送（断开时每 2 s 用普通 HTTP 取一次）。时钟跟随应用自己对任务已运行时间的计数 |
| 流水线 | 按任务先后排列的七个步骤：上传照片、沙箱、agent 经网关发起的三次工具调用（检查照片、写提示词、给图片加标注）、图像模型（每个竞速请求一行）、结果。每个步骤都有它的组件、一句话说明和用时 | [`ail_demo/pipeline.py`](ail_demo/pipeline.py)，它读的是任务自己的记录：worker 所在的阶段、harness 报告的工具调用、编辑何时开始、每个请求的结果、最后一步由谁执行。harness 在工具调用发起时报告一次、返回时再报告一次，所以工具调用那一步在返回时结束，agent 的下一轮显示在下一个步骤上。只有记录表明某一步发生了，它才是 `done`。进行中的步骤上跳动的秒数是页面按任务时钟算的 |
| 照片与结果 | 左边：实时摄像头画面，然后是定格的照片，再然后是沙箱规范化之后的照片。右边：编辑后的照片。下面是用大白话写的说明：竞速以及谁赢了、一次拒绝、退到第二提供方、由应用代替 agent 执行的步骤、一次提醒、桩；还有 agent 写的提示词和应用追加的内容 | 同一份记录（`pipeline.py` 里的 `notes`） |
| 时间线 | 每一跳一行，共用一条时间轴：组件、一句直白的标签、一根条。在另一个调用内部发起的调用会缩进；最慢的一跳有标记，其内部被采用的那个请求以及它的时间花在哪里也有标记；被网关拒绝（403）或限流（429）的请求、被提供方拒绝的图像请求都有标记。三个标签页：任务、突发、演练。任务运行期间它会逐步填满 | `/api/trace/<id>`，运行期间每秒查询一次。开启链路追踪且 trace 已经在时，**来自 Jaeger**（标为 TRACE）：网关为每次模型调用和工具调用产生的 span，加上应用自己的 span。**否则是应用自己的计时**（标为 OWN TIMINGS）：它自己的 span，以及每次工具调用从 harness 报告发起到报告返回的这一段；这时模型在两次调用之间的各轮不成行，因为只有网关看得到它们。突发那一页的行是页面自己测得的每个应答的到达时间，并且写明了这一点 |
| 控件 | 1 照片，2 主题和 Start，3 突发，4 出站演练，各自的结果就显示在原地 | 后两项见 "第三幕" |

页面拿到的内容不由页面做动画或计时：同一个任务看两次，画面相同。网关的 span 全都直接挂在任务之下（harness 把任务的 span 作为每次调用的父上下文发出去），所以时间线把每个 span 放在它开始时所处的应用阶段之下；这是按时间做的归组，不是在说谁调用了谁。

按键都写在按钮上：`C` 打开摄像头、拍照、重拍；`P` 选一个文件；`1` `2` `3` 选主题（月球，页面打开时已经选好；羊毛毡；卡通）；`Enter` 开始；`B` 突发；`D` 演练；`F` 放大两张图片；`T` 放大时间线并显示所有行；`Esc` 关闭放大；`L` 切换语言。按住不放不会重复触发；用鼠标点过按钮之后，键盘焦点会还给页面，所以 `Enter` 永远表示 Start。

每个控件都有反馈：悬停、按下（按快捷键时也一样）、聚焦、选中、忙碌和禁用，各有不同的样子；每组控件旁边有一行字，说明它在等什么或者出了什么问题。**Start 不可能发出两次**：从按下到任务结束，按钮一直是忙碌状态；只要有任务在排队或运行，应用就拒绝第二个任务（`409`），不管它是谁发的。演练在运行期间也以同样的方式被拒绝。

**两种语言**。页面有英文和中文两个版本：用顶部的 "EN / 中文" 开关切换，或者按 `L`。默认是英文，选择会记在浏览器里。切换立即生效，不用刷新，也不影响正在运行的任务，因为哪里都没有写死的句子：页面每种语言有一张表（[`static/strings.en.json`](ail_demo/static/strings.en.json)、[`static/strings.zh.json`](ail_demo/static/strings.zh.json)，两张表的键相同），应用报告任务情况时（步骤的文字、说明、时间线的一行、错误）给的是键和取值，不是句子（[`ail_demo/i18n.py`](ail_demo/i18n.py)）。页面每次绘制时再把句子填出来。两种语言里都保持原样的：项目和产品的名字（OpenSandbox、gVisor、Agentgateway、Jaeger、Prometheus、Azure）、命令（`normalize`、`finish`）、收到的 HTTP 状态行和响应头、演练的命令及其输出、服务商或应用对失败原因的原话、主题的指令（交给 agent 的那句话）、agent 写的提示词以及应用追加的内容。模拟器自己的选项和画在图片上的标注（在沙箱里画的）只有英文。不带 token 时看到的那个页面，两句话用两种语言同时写出。

**摄像头**。页面向浏览器申请摄像头（`getUserMedia`），列出可用的摄像头并记住选择，实时显示画面，然后定格一张照片：缩放到 1536 px 并重新编码（没有 EXIF），只在按下 Start 时上传。在 Mac 上，附近的 iPhone 也是摄像头之一（连续互通相机）。浏览器只在安全上下文里把摄像头交给页面：`https://`（演示时由 `tailscale serve` 提供），或 `http://127.0.0.1`（在 Mac Mini 本机上）。在其他地方（比如通过普通 HTTP 访问 Mac Mini 在局域网里的地址）没有摄像头：页面会说明这一点，改为接收文件，可以从对话框里选，也可以拖到左边的图片上。浏览器拒绝授权或者找不到摄像头时，也是同样的处理。试过的：Chromium 的假摄像头（列表、实时画面、定格、上传）、被拒绝的授权、非安全上下文的页面。**没有试过：真实的摄像头，以及 iPhone**；该试什么写在 [`../../docs/runbook.md`](../../docs/runbook.md) 的 "The camera" 里。

**不用集群也能看这个页面。**

```sh
pip install -r requirements-test.txt uvicorn websockets
python -m ail_demo.simulate        # prints http://127.0.0.1:8090/?token=...
```

[`ail_demo/simulate.py`](ail_demo/simulate.py) 顶替页面背后的一切：没有网关，没有模型，没有 agent，没有沙箱，没有图像提供方。一个照脚本走的 worker 通过真实 worker 自己的方法填写同一份任务记录，等待时间按彩排的情况设定，所以每一种状态都能看到：每个步骤、竞速、一次拒绝、退到第二提供方、由应用执行的步骤、两种失败、冷启动、桩；对着一个顶替网关限流的替身发突发；演练被拦住、漏出去和自身出错三种情况；有或没有（模拟的）trace。只要它在运行，页面就一直写着 SIMULATION，结果图片是桩生成的，图上自带标注。它只监听 127.0.0.1，应用自己绝不会启动它。

这些都不会让等待变短：用 Azure 时，全场要等约 18 s（17.5 到 21 s）。主讲人可以拿这段时间做什么，见 [`../../docs/runbook.md`](../../docs/runbook.md) 的 "The eight minutes"。

## 第三幕

![已实现的第三幕：网关的限流、沙箱被拦截的出站请求，以及一个任务的 trace](../../docs/assets/diagrams/demo-act3-zh.svg)

*第三幕的三个部分，以及页面为每一部分读取的内容。*

- **限流**。`/api/tap` 只计数，别的什么都不做；网关对这条路由限流。"Send 200 at once" 从页面发出 200 个请求。页面随着应答到来逐个计数（通过的，以及以 429 拒绝的），并原样显示它收到的网关拒绝信息（状态和 `retry-after` 头）；几秒之后再加上网关自己的计数器（经 Prometheus 读取），以及有多少请求到达了应用。时间线的 Burst 标签页显示每个应答是什么时候到的。
- **被拦下的出站请求**。由主讲人启动的一次演练：应用创建一个沙箱，放进一张生成的测试卡，然后用 `operator` 密钥，经网关的工具端点发起两次上传尝试，就像一个被诱骗的 agent 会做的那样：一次经代理发往外部主机名，网关必须拒绝；一次绕过代理直接发往应用自己的接收端（`/api/drop`），`NetworkPolicy` 必须拦住。页面在原地显示结论（"REFUSED · 403"，或者有东西漏出去了，或者演练自身失败了）、每次尝试得到了什么、网关上被拒绝的出站请求计数器在前后的值，以及有多少请求到达了那个接收端，这个数必须是零。时间线的 Drill 标签页有演练的各行，被拒绝的请求有标记，下面是命令和工具结果里带回的应答。
- **Trace**。应用把它自己为一个任务产生的 span（任务、各阶段、图像后端）发到 Jaeger，挂在该任务的 trace id 之下；这个 trace id 也是 harness 在每次模型调用和工具调用里带上的父上下文。时间线从 trace 里画出要紧的几跳（见 "页面"）；早先的 trace 视图在一次运行里画的是 41 个 span 中的 13 行。关闭链路追踪时，它显示应用自己的计时，并写明这些不是 trace。

读取 Prometheus 和 Jaeger 用的是一份固定的查询列表（[`ail_demo/telemetry.py`](ail_demo/telemetry.py)）；没有可以自由查询的端点。

## 图像这一步

一个接口，`edit(image, prompt) -> image`（[`ail_demo/imaging/`](ail_demo/imaging/)），由 `AIL_IMAGE_BACKEND` 选择。**从 2026-11-29 起，提供方是 Azure，即一个 Azure 账号上的 `gpt-image-2.5-flare` deployment**。配置了 Azure 的三项设置、别的都没配时，运行 `azure`；没有这些设置时，如果有 `dashscope` 的密钥就运行它；什么都没有时，运行桩。Azure 拒绝某张图片或失败时，如果有百炼的密钥，就由百炼来编辑这张图片，屏幕上会这样写明。不管运行的是哪个，大屏都把照片和结果并排展示，并写明结果是什么。

**Azure 让演示付出了速度的代价：用它时一个任务要 17.5 到 21 s，用百炼是 8 到 12 s**。选择之前先看下面的 "Azure"。

| 后端 | 结果是什么 | 它是什么 | 依据 |
| --- | --- | --- | --- |
| `stub`（没有密钥） | **不是图像模型** | 在本地重新着色，带横幅 "STUB: no image model was called"。不访问网络，不需要密钥 | 能运行 |
| `azure`（配置了它的设置） | **对照片的编辑** | Azure，一个 GPT-image deployment（`gpt-image-2.5-flare`） | 对照官方的 [how-to](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/dall-e) 和 [reference](https://learn.microsoft.com/en-us/azure/foundry/openai/reference-preview-latest) 读过，由单元测试守住，**2026-11-29 对着提供方运行过**（只用了手绘和合成的人物） |
| `dashscope`（有密钥） | **对照片的编辑** | 阿里云百炼，Qwen-Image-Edit。默认模型 `qwen-image-2.0` | 对照[官方 API 参考](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)读过两遍，由单元测试守住；**2026-11-29 对着提供方运行过**（13 张图片，都不含人物） |
| `ark` | 对照片的编辑 | 火山方舟，Doubao Seedream 4.0。默认模型 `doubao-seedream-4-0-250828` | 对照[官方 API 参考](https://www.volcengine.com/docs/82379/1541523)读过，由一个单元测试守住。模型 id 来自第三方对该页面的转载。从未调用过 |
| `zhipu` | **重新想象，不是编辑** | 智谱的视觉模型描述照片；`glm-image` 根据描述画一张新图 | 请求的形状在 2026-11-29 对照官方文档读过，由单元测试守住；只在集群里对着一个替身 server 运行过。从未调用过 |
| `gateway` | 对照片的编辑 | 经 Agentgateway（`image-edit` 路由）的 OpenAI 形状的 `/v1/images/edits`，由网关持有密钥 | 按 API 的形状写成；没有重新核对；从未调用过 |
| `bfl` | 对照片的编辑 | Black Forest Labs，FLUX.2 | 同上 |

### Azure：提供方

一个 Azure AI 资源上有一个图像 deployment（模型 `gpt-image-2.5-flare`，版本 2026-09-08，GlobalStandard，容量 3，即每分钟三个请求）。应用需要它的端点、deployment 的名字和资源的密钥（`AZURE_IMAGE_ENDPOINT`、`AZURE_IMAGE_DEPLOYMENT`、`AZURE_IMAGE_KEY`）。

官方页面怎么说（2026-11-29 读取），以及调用显示了什么：

| | 文档怎么说 | 适配器怎么做，以及看到了什么 |
| --- | --- | --- |
| 变体 | `gpt-image-2.5-flare` 和 `gpt-image-2.5-sunburst` 并排列出，都支持图像编辑；**没有任何地方说明它们有什么区别** | 两个都部署过，并在同一张图片上各试了一次：23.2 s 和 27.4 s，图片相近，价格相同。保留了 `flare`，删除了 `sunburst` |
| 端点 | `POST {endpoint}/openai/v1/images/edits`（how-to 里还给出了较旧的 `/openai/deployments/{name}/images/edits?api-version=...`） | 用 `v1` 路径。在资源的 `cognitiveservices.azure.com` 地址上可用 |
| 认证 | `api-key` 请求头，或来自 Entra ID 的 bearer token（推荐） | `api-key` 请求头，密钥放在应用的 Secret 里 |
| 请求 | multipart 表单数据，不是 JSON：`image`、`prompt`、`model`（deployment 的名字）、`n`、`size`、`quality`、`output_format`，可选的 `mask`、`input_fidelity`、`output_compression` | 正好是前七个 |
| 照片 | PNG 或 JPEG，小于 50 MB，最多 16 张 | 规范化后的 JPEG，每边最多 1536 px |
| 尺寸 | 1024x1024、1536x1024、1024x1536；对 gpt-image-2：两边都是 16 的倍数的任意尺寸，655,360 到 8,294,400 像素，宽高比最大 3:1 | 按照片的形状，取允许的最小总像素：3:2 的照片是 1008x672。被接受 |
| 质量 | `low`、`medium`、`high`；"lower quality images can be generated faster"；默认 `high` | `low`（`AIL_AZURE_IMAGE_QUALITY`） |
| 保住人脸 | `input_fidelity=high`："faces are preserved more accurately" | **被这个模型拒绝**："The model 'gpt-image-2.5-flare' does not support the 'input_fidelity' parameter"。不发送。不用它，人脸也保持得很好 |
| 输出 | 始终以 base64 放在应答里；默认 PNG，也可以是 JPEG | JPEG。没有第二个请求，所以不存在下载失败 |
| 内容审核 | 输入和输出都经过一个安全系统 | 拒绝表现为 HTTP 400，带代码 `moderation_blocked` 和所处阶段。见过四次；见下文 |
| 背景 | `background`（transparent、opaque、auto） | 不发送；应答里报告的是 `opaque` |

**时延，测量结果**。从这台 Mac 调用，一次一个请求，低质量：八次直接调用是 15.3 到 27.4 s，五个舞台任务里是 16.2 到 18.1 s。输出尺寸和输入尺寸带来的差别都不值一提（1536x1024：23.2 s；1008x672：20.6 s；输入缩到 768 或 512 px：20.3 和 19.4 s）。`low` 已经是最快的质量档。端点在美国东部；从这里发一个不带认证的请求就要 1.4 s，而百炼是 0.06 s。所以一个舞台任务要 **25.0 到 28.1 s**（四个任务，沙箱和运行时都已备好；`make verify` 的任务 26 s），而用百炼是 8.2 到 12.3 s。从这台 Mac 用这个模型，达不到 10 秒的目标。

**时间花在哪里，以及还试过什么**（2026-11-29，晚些时候；30 个请求）。当时一个舞台任务用时 **20 到 26 s，中位数 21 s**，发一个请求（此后在空闲的 Mac 上同时发三个，是 17.5 到 21 s：见下面的 "同时发三个请求"）（七个任务和两次检查；连续五个：21.3、20.4、19.8、22.5、26.1 s）。数据取自 trace 和提供方自己的各个阶段，任务的 trace 现在把后者作为 "image backend: azure" 之下的两个 span 记录下来：

| 部分 | 秒 | 能避免吗？ |
| --- | --- | --- |
| 编辑开始之前：agent 的第一轮、沙箱里的 `normalize`、agent 写提示词的第二轮 | 4.8 to 8.7 | 只有不让 agent 规划才行：这是真实循环的代价（已决定） |
| Azure，从请求到应答的第一个字节：它自己的处理 | 11.9 to 14.8 | 不能。输入尺寸（720 到 1536 px，160 到 470 kB）、输出尺寸和 JPEG 压缩都没有带来差别；`low` 是最低的质量档；1008x672 是模型接受的最小输出 |
| 与端点建立连接（TCP 和 TLS） | 0.8 to 1.4 | **能，已经做了**：连接在任务开始时就打开并保持 |
| 上传照片 | 0.0 to 0.8 | 不能（1008 px 的手机照片是 0.3 s） |
| 下载图片（250 到 340 kB） | 新连接上 1.1 到 1.6，保持的连接上 0.2 到 0.5 | **能，已经做了**，靠的是同一项改动 |
| 图片到手之后：在沙箱里加标签、取回、展示 | 0.3 到 0.9，在负载较重的 Mac 上有一次 4 s | 几乎不能 |
| agent 再次询问 `finish`（工具调用 10 s 的截止时间） | 0 到 1.5：只有图片恰好在两次调用之间到达时才有 | 不值得为此在沙箱里等更久，那样会顶到截止时间 |

早先的 25 到 28 s 是同样的任务，当时 Azure 要 16 到 18 s 才应答；这天下午它 13 到 15 s 就应答。这部分是 Azure 的，随时段变化：按约 20 s 做计划，遇到 30 s 也不要意外。资源在美国东部，资源的区域不能改；要在别处部署，就得在那个区域新建一个资源，这没有做。做了也没有用：这个模型在 East Asia、Southeast Asia、Japan East、Korea Central、Australia East 和 South India 都不提供（2026-11-29 逐个向 Azure 查询过）；在查询过的区域里，East US 2、West US 3、Sweden Central、Poland Central 和 UAE North 有它，而且都是 "Global Standard"，即 Azure 哪里有容量就在哪里处理。能争取的只有上面那一秒的网络时间。

*（本页的公开版本略去了一段内容。）*

**同时发三个请求**（负责人，2026-11-29：同时发几个请求没有问题）。一次编辑在同一时刻向同一个 deployment 发出 `AIL_AZURE_RACE` 个相同的请求（默认 3；设为 1 则只发一个）。最先带着图片返回的那个被采用，其余的被取消。只要还有别的请求在进行，某个请求被拒绝或中断就不要紧；只有全部失败时，才和以前一样由百炼接手。每个请求都计费，被取消的很可能也是：它被取消时，Azure 已经为它处理了整段时间。

这样做是为了现场演示，不是为了时钟。Azure 拒绝了 19 张测试图片中的 4 张，有几次看不出原因，13 次里还有 2 次连接中断：只发一个请求时，每一次这样的情况都意味着回退到百炼或者任务失败；发三个时，它只是屏幕上的一行字。在时间上大约省一秒：同时发三个时，最先的那个分别在 14.6、13.5 和 15.7 s 后应答，而居中的那个用了 16.7、16.4 和 15.9 s（直接调用）；在舞台任务里，第一个应答在 12.4 到 14.1 s 后到达。

什么都不隐藏：编辑进行时，页面上图像模型那一步为每个请求显示一行，并写着 "3 identical requests race"；之后每一行写明自己那个请求的结果，另有一条说明用一句话讲清楚（"3 identical requests raced at azure: request 2 answered first (13.3 s) and is used; requests 1 and 3 were cancelled."）；trace 在 "image backend: azure" 之下为每个请求各有一个 span，以它的结果命名，被采用的那个带有它的两个阶段。任务的状态里以 `race` 记录同样的内容。所有请求的连接都在任务开始时打开。

deployment 的容量就是它每分钟的请求数：已从 3 提高到 9，即每分钟三个任务，每个任务三个请求。

用它测得的结果（2026-11-29，Mac 上没有别的负载）：`make verify` 的任务 19 和 20 s，`hack/preshow.sh --job` 19 和 21 s，八个舞台任务用时 **17.5 到 20.0 s，中位数 18.4 s**。这一次，编辑开始之前 agent 用了 4.2 到 5.3 s（早先在有负载的 Mac 上是 4.8 到 8.7 s）：Mac 空闲比同时发几个请求省下的秒数更多。对着 Azure 的替身（没有模型，不产生费用）：一个请求被拒绝、一个中断、一个应答时，得到了图片，屏幕上有上面那一行；三个都失败时，转给第二提供方（也是替身），屏幕上显示 "all 3 requests failed (1 refused, 2 dropped)"。

**最后一步被放到后台**。这是顺带发现的：大约六次里有一次（5 个任务里 2 个，之后 9 个任务里 1 个），小模型运行 `finish` 时带了 `background: true`。这样的步骤立即返回，不等任何人，agent 说 "done"，应用随后等了 10 s 才自己给图片加标签：任务用时 27 到 29 s。现在，图像工具的应答里写着 "finish and background false (it waits for the picture)"（此后 19 个任务里 0 次），在后台运行的步骤会在屏幕上如实标出，agent 没有等到图片就结束时，应用在 1.5 s 后接手，而不是 10 s。

**任务怎么应对这 20 s**。经网关的一次工具调用在 10 s 后被切断。所以最后一个沙箱步骤最多等 7 s，回答说图像模型还在工作，agent 再调用它一次：典型的任务里有三次 `finish` 调用，每一次都是 agent 自己发起的。六个任务里有一个，agent 没有再调用；应用于是运行了这一步，屏幕上也这样写明。

**人保留得怎么样**。比百炼好。测试图片：会议室里八个各不相同的合成成年人（由同一个 Azure 模型根据一段文字生成；没有真人）。在看过的每一次编辑里（月球五次，两个早先的主题各两次），**八个人都在，每个人都明显是本人**：脸、头发、眼镜、胡子、体型、衣服。在月球上，每个人都拿着头盔。百炼用同一张图片和同一条提示词：八个人都在，都认得出来，脸更柔和，八个人里有两个头盔。手绘人物：八个全都没变，每人一个头盔。真实的人脸仍然留给负责人的彩排。这张图片缩小之后，现在是 `make verify` 和 `hack/preshow.sh --job` 的测试卡（`ail_demo/static/testcard.jpg`）。

**拒绝**。向 Azure 请求的 19 次编辑里，有四次被它的安全系统拒绝，除了所处阶段之外没有给出理由：两次是一张合成的集体照，其中有些人物看起来像儿童（输出阶段；只有成年人的那张图片从未被拒绝）；一次是一张纯渐变图，提示词里提到 "everyone"（输入阶段）；一次是手绘测试卡配一个早先的主题（输出阶段），而同一张卡和同一个主题几分钟前还通过了。所以拒绝可能没有看得见的原因。21 个请求里还有两次连接中断，没有应答；适配器会再试一次。Azure 拒绝或失败时，如果有百炼的密钥，就由百炼编辑这张图片（`AIL_IMAGE_FALLBACK=off` 可以关掉这一点）：见过两次正常工作，任务分别用了 15 和 27 s。百炼在约 110 次调用里从未拒绝过任何东西。

**价格**（官方 Retail Prices API，eastus2，2026-11-29；两个变体相同）：每百万 token，文本输入 5 USD，图像输入 8 USD，图像输出 30 USD。按现有配置，一个任务输入 1536 个图像 token 和约 120 个文本 token，输出 118 个图像 token：**每张图片约 0.016 USD**，约 0.12 元。百炼的价格页面：`qwen-image-2.0` 不论尺寸每张 0.2 元，`qwen-image-2.0-pro` 0.5 元，`qwen-image-2.1-turbo` 0.1 元并有十张免费（它在一次调用里用了 4.5 s，没有考察它保留人物的效果）。

**演示用 Azure**（负责人的决定，2026-11-29，看着下面的数字做出）：演示本身运行在 Azure 上，当时每个任务约 26 s（保持连接并同时发三个请求之后是 17.5 到 21 s），为此明知地放弃任务在 10 秒以内的目标。Azure 拒绝或失败时自动回退到百炼，这一点保持开启。两种选择各自的代价：

| | Azure `gpt-image-2.5-flare` | 百炼 `qwen-image-2.0` |
| --- | --- | --- |
| 一个舞台任务 | 当时 25 到 28 s；此后 17.5 到 21 s | 8 到 12 s |
| 人物 | 8 个里 8 个，脸很清晰，每人都有头盔 | 这张图片上 8 个里 8 个，脸更柔和，两个头盔；在早先的测试图片上，五次里有一次丢了人 |
| 拒绝 | 19 次里 4 次，有几次看不出原因 | 约 110 次里没有 |
| 价格 | 每张图片约 0.12 元 | 每张图片 0.2 元 |

如果负责人改主意，整场演示用百炼只需要一行：在 `.env.local` 里写 `AIL_IMAGE_BACKEND=dashscope`，然后 `make deploy`。

**流式返回中间图片：试过，没有实现**。how-to 里为生成请求写了 `stream` 和 `partial_images`（1 到 3），点名支持的是 gpt-image-1 系列和 gpt-image-2，并说编辑请求也接受生成的参数；编辑的 reference 里两个参数都没有列出；两个页面都没有给出中间图片的价格。一次真实的请求把这件事弄清了（2026-11-29，一次带 `stream=true`、`partial_images=2`、低质量的编辑）：deployment 接受它，并以事件流应答，但**只来了一张中间图片，出现在第 18.6 s，而整个请求在第 19.4 s 结束**，是全尺寸的，请求用了 185 个输出 token，而不是 118 个（约多 0.002 USD）。比最终图片早 0.8 s 的一张图，给不了全场什么可看的，所以适配器不用流式。没有试过：`medium` 或 `high` 质量是否会更早发来中间图片；这两档总体上都更慢。

没有试过：编辑时用 `medium` 和 `high` 质量（这个设置确实传到了请求里：对着替身检查过）；用 Entra ID 代替密钥；由网关持有密钥。

### 阿里云百炼（Bailian）：第二提供方

`dashscope` 后端把经沙箱规范化之后的照片，连同 agent 写的提示词，发给 Qwen-Image-Edit，取回编辑后的照片：同一个会场，同样的人，按主题的要求改变。屏幕上，它的结果标注为 "AI-edited"。

[官方 API 参考](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)怎么说（2026-11-29 读取，读了两遍；第二遍是对着页面本身逐条核对事实），以及适配器据此怎么做。**依据状态：每一行都通过阅读官方页面核实；其中端点、密钥、同步、请求、照片怎么传、输出和返回内容这几行，还由 2026-11-29 的真实调用确认（见下文）。水印和提示词改写始终只按关闭发送；限制和价格没有测试过**。

| | 参考文档怎么说 | 适配器怎么做 |
| --- | --- | --- |
| 模型 | `qwen-image-2.0`（较快的那个）和 `qwen-image-2.0-pro`，以及各自带日期的快照 | `qwen-image-2.0`；`AIL_IMAGE_MODEL` 可选择别的 |
| 端点，中国内地账号 | 北京地域。推荐：`https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/...`；"the existing address can still be used" | 原有地址，`https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation`，因为它不需要 workspace id。`AIL_IMAGE_BASE_URL` 可选择另一个 |
| 密钥 | `Authorization: Bearer`。北京和新加坡的密钥各自独立，不能跨地域使用 | `IMAGE_API_KEY`，来自应用的 Secret |
| 同步还是异步 | 一次同步的 `POST`。页面没有列出异步变体，并说 SDK 也没有 | 一次请求，然后一次下载 |
| 请求 | `model`；`input.messages` 里正好一条 role 为 `user` 的消息，其 `content` 包含 1 到 3 个 `{"image": ...}` 和正好一个 `{"text": ...}` | 正是这样，带一张图片 |
| 照片怎么传 | 公开 URL、临时的 `oss://` URL，或 `data:image/jpeg;base64,...` | `data:` 字符串。不往别处上传任何东西 |
| 对照片的限制 | JPG、PNG、BMP、TIFF、WEBP、GIF；最大 10 MB；建议每边 384 到 3072 px | 长边最多 1536 px 的 JPEG：几百 KB |
| 输出 | 一张 PNG，默认总共约 1024x1024 像素，宽高比与输入相同；`size` 可以设为总共 512x512 到 2048x2048 | 用默认值；之后由沙箱给它加标签并写出 JPEG |
| 返回什么 | `output.choices[0].message.content[].image`：一个 URL，有效期 24 小时。失败时可能返回 `{"code", "message"}` | 立即下载这个 URL；报告 `code` 和 `message` |
| 水印 | `watermark`，默认关闭 | 按关闭发送 |
| 提示词改写 | `prompt_extend`，默认**开启** | 按关闭发送，这样用的就是 agent 写的那条提示词。有了密钥之后，两种都值得试一试 |
| 价格 | "Billed per picture produced"；失败的调用不计费 | 每个任务一张图片 |

**调用显示了什么**（2026-11-29，13 张图片，不含人物的测试图片；负责人的密钥，经他许可使用）：

- **原有地址接受这个密钥**，请求和应答都与读到的一致：HTTP 200，`output.choices[0].message.content[0].image`，一个指向 `dashscope-0484.oss-accelerate.aliyuncs.com` 上某张 PNG 的签名 URL，`usage` 里有 `image_count: 1` 和输出的宽高。不需要 workspace 地址。
- **时延**：13 次调用里，提供方都在 3.6 到 4.8 s 内应答；下载用了 0.1 到 0.2 s（1.3 到 1.4 MB 的 PNG）。
- **输出尺寸**：3:2 的照片是 1248x832，4:3 是 1184x896，正方形是 1024x1024。
- **忠实程度取决于提示词**。风格类的提示词保留了画面：布局、每个物体的位置和颜色，以及手绘会场里屏幕上的文字，一个字母都不差；公路照片仍然是那条公路。在没有人的图片上使用关于 "everyone" 的提示词，会让模型**凭空造人**：在手绘会场上，它加了十来个人物并保留了会场，或者保留了墙，把地板和椅子换成了月球（"astronauts on the moon"）；在公路和抽象图片上，它换掉了整个场景。它对真实会场里的真人会怎么做，仍然不知道：这些图片里有意不放人。
- **拒绝、内容政策**：13 次调用用的都是无害的图片和提示词，没有见到拒绝。没有做任何事去诱发拒绝。
- **价格**：应答里没有显示，也没有去看控制台。页面写的是 "billed per picture produced"。
- **一次失败，不是提供方的问题**：在一个任务里，结果所在主机的名字在集群里解析不出来，20 s 内出现两次，两次都发生在提供方已经应答之后，所以丢了两张已付费的图片，任务失败。几分钟后，同一个 Pod 里这个名字又能解析了，原因没有查明。现在，放弃一张已付费的图片之前，下载会在 7 s 内尝试四次，报错信息里会写出主机名。
- 结果的**签名 URL** 此前被 HTTP 库写进了应用的日志；现在已经关掉。
- 没有试过：开启 `prompt_extend`、`qwen-image-2.0-pro`、按 workspace 的地址、更大的 `size`。

### 人还是原来的人

一条适用于所有主题的规则（负责人，2026-11-29）：**人还是原来的人，变的是他们周围的世界**。封闭的宇航服让人分不出谁是谁，所以不用。

做法。每个主题有一条简短的 `instruction`，交给 agent，由它据此写提示词；还有一条 `detail`，由应用加到 agent 的提示词后面，同时加上一句对所有主题都相同的话（[`ail_demo/config.py`](ail_demo/config.py)，`imaging.KEEP_PEOPLE`）：

> Keep every person from the photo: the same number of people, each with their own
> face, hairstyle, skin tone, glasses, beard, body shape and clothing colours, every
> face fully visible. Do not add or remove anyone.

屏幕上显示 agent 的提示词，其余部分则标明是应用附加的。不能变的东西，不取决于一个 4B 的模型怎么措辞。同时还带一条负向提示词（遮住的脸、戴在头上的头盔、改变了的脸、多出或缺少的人）。

提供方的文档为此提供了什么（2026-11-29 读取，[指南](https://help.aliyun.com/zh/model-studio/qwen-image-edit-guide)、[API 参考](https://help.aliyun.com/zh/model-studio/qwen-image-edit-api)）：没有保持身份的开关或参数。它自己的示例是在提示词里直接写明要保留人物（"the person perfectly keeps the facial features of the woman in the input picture"、"do not change the buildings, vehicles or people in the photo"）；`qwen-image-2.0` 系列有 `negative_prompt`（500 个字符）；对详细的提示词和看重时延的场景，建议关闭 `prompt_extend`，这里就是按关闭发送的；pro 模型被描述为在文字、真实感和遵循提示词方面更强，没有提到人脸。

测量了什么，**只用了手绘和合成的人物：没有用过任何真人的照片**。两张测试图片：一张是手绘会场里八个明显不同的手绘人物，另一张是提供方根据那张画生成的、像照片的图片，里面是八个不同的合成人物。在集群之外做了 16 次调用，之后是计时测试里的那些任务。

**两个风格主题，2026-12-01 试过**，不经过集群：测试卡（八个合成成年人），每次编辑一个请求，直接走 Azure 适配器，不竞速，质量 `low`，1008x672；提示词是主题的指令、它的补充说明，加上每条提示词都会追加的那句话。4 个请求，4 张图，没有被拒绝：羊毛毡 19.5 s 和 17.4 s，卡通 16.5 s 和 17.0 s。4 张图里**八个人都在，位置和顺序不变**，衣服颜色、头发、眼镜和胡子都对得上；没有多出来的人。羊毛毡：针毡小人，珠子眼睛，房间是毛毡和针织的，暖色灯光；脸变成了玩偶脸，所以认人靠头发、眼镜、胡子和衣服，不靠脸。卡通：线条干净，颜色平涂，脸和照片仍然接近，房间没变。4 张里有 2 张，人群背后屏幕上那行小字有一个词被改了。**没有试过：大合影，以及真人照片**；之前的弱点是后排人变少，八个人站两排看不出这一点。

另外两个早先的主题用同样的图片测过，已在 2026-12-01 移除；它们的行保留，但不写名字。

| 主题，最终措辞 | 手绘人物 | 合成人物 |
| --- | --- | --- |
| 在月球上："change only what is around them"，自己的衣服，胳膊下夹着头盔 | 8 个里 8 个没变，每人一个头盔 | 在看过的 5 次运行里，有 4 次 8 个里 8 个认得出来（脸、头发、衣服），其中两三个人拿着头盔；第五次是 8 个里 6 个，其中一个被改动了 |
| 羊毛毡：每个人对应一个毛毡小人，位置和顺序不变，衣服颜色、头发、眼镜不变 | 没有运行 | 2 次运行里都是 8 个里 8 个，位置和顺序不变；靠头发、眼镜、胡子和衣服认人 |
| 卡通：每个人对应一个卡通人物，位置和顺序不变，衣服颜色、头发、眼镜不变 | 没有运行 | 2 次运行里都是 8 个里 8 个，位置和顺序不变，脸和照片接近 |
| 一个早先的主题（已移除） | 没有运行 | 8 个里 8 个认得出来；会场没变；效果因人而异 |
| 一个早先的风格主题（已移除） | 没有运行 | 2 次运行里都是 8 个里 7 个：边上的一个人被漏掉 |

在同一张合成图片上，效果更差的做法：

- 旧的月球提示词（"turn everyone into astronauts on the moon"）：在手绘图上，是八套封闭的宇航服，脸几乎看不见，这正是负责人反对的；在合成图片上，它几乎什么都没改。
- **要求穿宇航服但摘掉头盔**：试了六次，有三种结果。一次没有人穿宇航服；一次一半的人穿了；四次所有人都穿了，但这时 8 个人里只出来 4 到 6 个，相似度更差，两次头盔又戴回去了（透明面罩），一次有一个人没有头。提示词要求改变一个人的部分越多，这个人被保留下来的就越少。所以这个主题不动衣服，只把头盔作为手里拿的东西加上。负责人接受了这种形式的主题（2026-11-29）。
- "Remove the furniture"：站在桌角后面的两个人跟着家具一起没了。
- `qwen-image-2.0-pro`，同一条提示词：每个人都没变，没有人穿宇航服，用了 12.8 s 而不是 3.8 s。它保留人物最好，但对演示来说太慢。
- 手绘人物只要被用另一种风格重画，就会丢掉特征（在宇航服的版本里，发色和头发长度都没了）；合成人物保持得更好。

**真实的人脸仍然留给负责人的彩排**。这里没有任何东西能说明，一个真实会场里的真人能保留得多好：这些只是八个人物，光线均匀，每个在画面里都很大。会场照片里人更多、更小，有些被挡住一半，而且场景变化一大，模型就会漏掉人。可以预期它对前排保留得比后排好。

### 智谱：看过，实现了，又搁置了

负责人在 2026-11-29 选了智谱（bigmodel.cn），同一天又换成阿里云百炼（当天晚些时候再换成 Azure），原因如下。这个后端保留着，可以用 `AIL_IMAGE_BACKEND=zhipu` 选择，但不是默认。

**智谱不能编辑照片**。2026-11-29 读它的文档（[图像生成 API](https://docs.bigmodel.cn/api-reference/模型-api/图像生成)、[GLM-Image](https://docs.bigmodel.cn/cn/guide/models/image-generation/glm-image)）：图像模型只接受文本（"input modality: text, at most 1000 characters"），请求里有 `model`、`prompt`、`quality`、`size`、`watermark_enabled` 和 `user_id`；没有任何字段接受输入图片。所以 `zhipu` 后端做的是另一件事，分两次调用，都发给智谱（[`ail_demo/imaging/zhipu.py`](ail_demo/imaging/zhipu.py)）：

1. **描述**。一个视觉模型（默认 `glm-4.6v-flash`，文档说它免费；`AIL_ZHIPU_VISION_MODEL` 可选择别的）拿到经沙箱规范化之后的照片，被要求写一段最多 250 个汉字的话：大约有多少人、怎么排列，会场，颜色和光线，显眼的物体。它被告知不要识别任何人，也不要描述某个人的长相。
2. **绘制**。`glm-image` 先拿到 agent 写的主题，再拿到那段描述，按最接近照片形状的推荐尺寸画一张新图。

**这意味着什么，以及在哪里写明**。结果是一张新图，画的是一个和照片里相似的会场，并套用了主题。**图里的人是图像模型编出来的，和照片里的人长得不一样**。它不是编辑，也不能叫编辑：

- 大屏上有一条横幅这样写明，照片和结果并排展示，视觉模型的描述全文显示；
- 沙箱加在图片上的标签写的是 "AI-generated from a description of the photo"，而不是 "AI-edited"；
- 手机页面、任务的 trace（"vision model: describe the photo"、"image model: draw from the description"）、`make deploy`、`make verify` 和 `hack/preshow.sh` 都把它称为重新想象。

**运行过什么，对着什么运行**。不是智谱。2026-11-29，这条流水线在集群里对着 Mac 上的一个替身 server 运行，它用一句固定的话和一张空白图片应答那两个路径（它不在仓库里）：八个舞台任务，全部完成，每个 22 到 37 s，其中替身有 1.5 s 和 3 s 的延迟；替身收到了 base64 形式的照片和 bearer 请求头，以及一个只带 `model`、`prompt` 和 `size` 的图像请求；屏幕、标签、trace 和各项检查都把结果称为重新想象。这说明接线是对的。关于智谱，它什么都说明不了。

没有密钥就无从得知的：请求的形状是否像读到的那样可用；时延（文档说一张 `glm-image` 图片约 20 s，视觉调用还要再加）；图片是什么样子；免费的视觉模型对一场演示来说是否够快、够可用；这个服务怎么对待带人的照片。

**提示词 1000 个字符的限制**。它确实限制了描述的长度，限制多少取决于文档没有说的一点：一个汉字算一个字符，还是算它的三个 UTF-8 字节。图像提示词由主题（41 到 48 个字符）、一句 38 个字符的固定句子和描述组成。按字符算，留给描述的约有 915 个；按字节算，约 280 个汉字。后端在两种算法下都不超过 1000：视觉模型被要求最多写 250 个字符，两种算法下都能完整放下；更长的部分从末尾截掉，屏幕上会写明。250 个字符就是几句话：够写人数和排列、会场、颜色和几件物体，再多就不够了。

**验证：图像端点到底接不接受照片？** 一个请求，有了密钥之后运行一次（如果被接受，按一张图片计费）：

```sh
IMAGE_API_KEY=... python -m ail_demo.imaging --probe-image-input test-card.jpg probe-out.jpg
```

它发送文档写明的请求，外加两个文档里没有的、带着图片的字段，以及一条只有看到图片才说得通的指令（"keep this photo unchanged, make it black and white, add a large red dot"）。如果服务拒绝这个请求，答案就是不接受。如果返回了图片，就看它：黑白的测试卡加一个红点，说明端点会编辑，那么应该用真实的编辑取代两步的流水线；别的任何图片都说明照片被忽略了。要用一张不带人的图片。

**密钥**。图像 API 需要一个*标准* API key。GLM Coding Plan 的密钥是另一种，从 2026-10-16 起不能互换，这个套餐的额度也只供列出的编码工具使用（[密钥管理](https://docs.bigmodel.cn/cn/coding-plan/notice/api-key-management)、[使用说明](https://docs.bigmodel.cn/cn/coding-plan/usage-notes)）。`glm-image` 标价每张图片 0.1 元。

### 火山方舟：另一个能编辑的

`ark`（Doubao Seedream 4.0）也编辑照片本身。它仍可选择（`AIL_IMAGE_BACKEND=ark`），但不是默认。读它的 [API 参考](https://www.volcengine.com/docs/82379/1541523)（读过一遍）弄清了什么，以及什么只有调用才能弄清：

| | `ark` |
| --- | --- |
| 端点 | `POST https://ark.cn-beijing.volces.com/api/v3/images/generations` |
| 密钥 | `Authorization: Bearer` |
| 照片 | 同一种字符串，放在 `image` 里 |
| 对照片的限制 | 30 MB。我们的照片在限制之内 |
| 返回什么 | 应答里的 base64（`response_format: b64_json`） |
| 输出形状 | 默认 2048x2048，所以适配器把照片自己的形状作为 `size` 发送，并放大到文档写明的最小值 921,600 像素 |
| 水印 | **默认开启**；按关闭发送 |
| 提示词改写 | 不发送 |
| 不调用就无从得知的 | 模型 id 是否正确、是否已为账号开通；时延；它怎么处理带人的照片 |

### 开启它

在仓库根目录的 `.env.local` 里写几行，再运行一条命令：

```sh
AZURE_IMAGE_ENDPOINT=https://<resource>.cognitiveservices.azure.com
AZURE_IMAGE_DEPLOYMENT=<deployment>
AZURE_IMAGE_KEY=...             # never committed, never printed
IMAGE_API_KEY=...               # optional: a Model Studio key of the Beijing region, the second provider
```

```sh
make deploy PROFILE=local       # puts them into the application's Secret
make verify PROFILE=local       # its stage job goes through the provider: billed (Azure: three requests)
```

其他选择，每种多写一行：`AIL_IMAGE_BACKEND=dashscope`（百炼，快的那个）、`stub`（没有图像模型，用于在保留密钥的情况下做其他所有部分的工作）、`ark`、`zhipu`；`AIL_IMAGE_FALLBACK=off`（只用 Azure）。百炼的密钥只从 `IMAGE_API_KEY` 读取；shell 里的 `DASHSCOPE_API_KEY` 不会被读取。

这些密钥已被 git 忽略，必须留在 git 之外。有两道防线：如果某个已跟踪的文件包含任一密钥，`make deploy` 就停下；CI 运行的自检，只要已跟踪的文件里有任何内容具有百炼密钥或 Azure AI services 密钥的形状，就失败。

不用集群，把某个后端试一次（一次计费的调用；没有凭据时运行的是桩）：

```sh
python -m ail_demo.imaging in.jpg out.jpg "put everyone on the Moon"
```

### 密钥放在哪里

**一次有意的、临时的偏离**（负责人的决定，2026-11-29；[`../../docs/design.md`](../../docs/design.md) 第 10 节）。按设计，由网关持有提供方的密钥，这样应用和沙箱都看不到它，图像调用也是网关的一个 span。用 `azure`、`zhipu`、`dashscope`、`ark` 和 `bfl` 时，密钥在应用的 Secret 里（`demo-app`，键 `image-api-key`），应用直接调用提供方。沙箱仍然永远看不到它。这期间失去的是：图像调用不经过网关，所以它没有网关的 span（应用发出自己的 span，"image backend"），没有网关的指标，也不受网关策略约束。

把它挪回去需要做什么，这些都没有试过：

0. （只有使用智谱后端时才需要：它的视觉调用是 OpenAI 形状的 chat completion，可以像 `qwen3-4b` 路由那样做成一个 `AgentgatewayModel`。没有做。）
1. 在网关的内部监听器上加一条路由，把提供方作为外部 HTTPS 后端，并加一条策略，从 `inference` 里的 Secret 添加 `Authorization` 请求头。对方舟来说，路径是 OpenAI 形状的（`/images/generations`）；Agentgateway v1.7.0 是像对待 `/v1/images/edits` 那样把它当作模型流量，还是需要一条普通的 HTTP 路由，未知。DashScope 的 API 是它自己的 JSON 形状，需要普通的 HTTP 路由。
2. 之后适配器调用网关的地址而不是提供方的地址，并且不发送密钥：`AIL_IMAGE_BASE_URL` 已经允许改地址；去掉请求头是每个适配器改一行的事。
3. 从应用的 Secret 里去掉 `image-api-key`，并检查这次调用在任务的 trace 里表现为网关的 span。

## 谁可以做什么

应用只有一个用户：主讲人。

- **页面、它的状态、图片、每一个控制项和 WebSocket** 都需要主讲人 token，它在部署时生成（Secret `demo-app`）。它在 URL 里给出一次（`?token=`）；应用把它放进 `HttpOnly` cookie，然后不带 token 重新加载页面，所以 token 不会出现在大屏上的地址栏里。
- **不带 token 时只有三条路径有应答，而且什么都不泄露**：`/healthz`（运行的是哪个图像后端，给各项检查用）、`/api/tap`（第三幕的计数路由，由网关限流）和 `/api/drop`（演练的接收端，护栏失效时沙箱会访问到它；它只计数，别的什么都不做）。
- **2026-11-30 移除的**：投票（它的视图、`/api/vote`、计票和平票规则）、给手机用的页面、手机上报的点击情况（`/api/tap-report`）、大屏的四个视图和切换它们的控制项、每台手机的会话 cookie，以及观众上传（`AIL_AUDIENCE_UPLOADS`、`AIL_MAX_JOBS_PER_SESSION`）：它们都已经没有用户了。
- **这一切仍然经过网关的公开监听器。** 它是从集群外进来的唯一入口：页面、页面的上传（每分钟 30 个新任务）和突发（每秒 20 个请求）都经过它，第三幕 (a) 展示的就是它的限流。它只接纳演示命名空间里的路由，所以内部监听器上的模型和工具端点从外面仍然访问不到。它本身没有任何变化；只是现在只有主讲人会访问它，名字说的比实际多了。
- 上传上限是 8 MB，必须是 JPEG、PNG 或 WebP；页面在上传前把照片缩放到 1536 px 并重新编码，这也去掉了 EXIF 数据。沙箱仍然是第一个解码上传内容的地方。
- 页面一次只能发起一个任务。它背后的队列同时运行 `max_concurrent_jobs` 个任务，这个值来自 ConfigMap `demo-limits`（Local 方案里是 1），最多容纳 30 个；各项检查（`hack/preshow.sh --job`、`make verify`）通过这个队列启动它们的任务。

## 目录结构

```text
ail_demo/config.py      settings from the environment; the themes
ail_demo/state.py       jobs, the counters of Act 3, the WebSocket hub (in memory)
ail_demo/pipeline.py    what the page shows of a job: its steps and its notes, read off the job's record
ail_demo/i18n.py        messages: a key and its values, which the page turns into a sentence in its language
ail_demo/worker.py      the queue and the stages of a job; the edit_image tool
ail_demo/agent.py       the harness: profile patch, system prompt, one runtime per job
ail_demo/sandboxes.py   one sandbox per job (OpenSandbox SDK)
ail_demo/gateway.py     the application's own MCP call through the gateway (operator key)
ail_demo/imaging/       the backend interface, the stub, the editing adapters (Azure when its settings are present, Bailian behind it), Zhipu's re-imagining
ail_demo/telemetry.py   fixed queries to Prometheus and Jaeger; the application's own spans; the timeline's rows
ail_demo/web.py         the page and its API on 8080
ail_demo/main.py        entry point; the MCP tool on 8081
ail_demo/simulate.py    a stand-in for everything behind the page, to look at it without a cluster
ail_demo/static/        the page: console.html, console.css, console.js; strings.en.json and strings.zh.json; the test card
sandbox/                normalize.py, finish.py (labels the picture with what it is) and upload.py (the drill)
tests/                  no cluster, no model, no network
```

从这里构建出的镜像同时也是 OpenSandbox MCP server（上游只把它作为包发布，没有镜像）和沙箱镜像。

## 测试

```sh
pip install -r requirements-test.txt && python -m pytest tests
```

`tests/test_console.py` 管的是页面拿到的内容：没有发生的步骤绝不会显示成已完成；说明文字写了什么；时间线的各行（嵌套、标签、最慢的一跳、被拒绝和被限流的请求）；从 Jaeger 读出的 trace；以及通过替身跑完的整个任务和演练。`tests/test_i18n.py` 让两张字符串表互相对齐，也和代码对齐：某种语言缺了一个键、一句话和它的译文取值不同、代码用到的键表里没有、表里的键没有代码用到，都会失败。页面本身是在无头 Chromium 里按两种尺寸、每一种状态看过的（[`../../docs/runbook.md`](../../docs/runbook.md) 的 "What was run"，最后一条）；仓库里没有浏览器测试。

## 观察到的情况

在 Mac Mini 上，2026-11-28，Local 方案，开启链路追踪，桩后端，一张不带人的测试图片：手动跑了 13 个任务，全部一次完成，第一个之后（31 s）每个 14 到 22 s；沙箱 3 到 5 s，agent 10 到 18 s。agent 经常在编辑之后就停下，跳过最后一步（加标签）：前七个任务里有四次；把工具结果写得更明确之后，接下来的六个里没有；再之后的六个里又有三次。从 2026-11-29 起，发生这种情况时会在同一个会话里提醒 agent 一次：十个任务里用到过一次，agent 随后运行了这一步；十个任务全部由 agent 完成。一个任务在 Jaeger 里是一条 trace（36 个 span）。应用的 Pod 用了约 480 Mi。用一个替身代替阿里云百炼（2026-11-29）：默认的后端选择、文档写明的请求、PNG 走完最后一步、屏幕上的编辑视图，在两个任务里都验证了（[`../../docs/runbook.md`](../../docs/runbook.md) 的 "What was run"）。用真实的提供方（2026-11-29，开启链路追踪，不带人的图片）：十个舞台任务，九个一次完成，用时 24 到 39 s（沙箱 5 到 14 s，agent 17 到 24 s，其中图像模型 3.8 到 4.8 s）；一个失败在 "调用显示了什么" 里描述的那次下载上，当时还没有修复；至少有一个需要提醒；一个任务是一条 trace（43 个 span），其中有应用的 "image backend: dashscope" span。提速改动之后（2026-11-29；见 "一个任务有多快"）：又用真实的提供方跑了约 70 个任务；用最终配置连续 11 个，用时 8.5 到 9.7 s。用 Azure（2026-11-29，晚些时候）：八个舞台任务，六个由 Azure 编辑，两个在 Azure 拒绝测试卡之后由百炼编辑；沙箱和运行时已备好时是 25 到 28 s；细节见 "Azure"。再晚些时候：七个舞台任务和两次检查的任务用时 20 到 26 s，全部由 Azure 编辑；另外还有一张图片直接经图像模型处理，没有走舞台任务。2026-11-30 晚上，负责人用真人照片彩排了第一幕和第三幕，用的还是这个页面之前的那些页面：一个任务用时 19 到 26 s（据他本人反馈）。2026-12-01，这个页面用测试卡对接真实环境跑过一次：两个任务分别用时 18.5 和 17.9 s，一次突发（40 个通过，160 个得到 429）和一次演练，时间线里是真实的 trace（[`../../docs/runbook.md`](../../docs/runbook.md) 的 "What was run"）。没有观察过的：在页面里使用真实摄像头、多于一个任务在排队、任何更长时间的运行。
