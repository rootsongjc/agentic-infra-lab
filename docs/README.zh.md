---
title: 文档索引
source_hash: a7741d7ac7b9372b
---

设计文档。这些文档是内部文档，不在对外站点上；对外站点由 [`../site/`](../site/) 里的短页面构建（[`../website/README.md`](../website/README.md) 的 "Internal and external" 一节）。

- [architecture.md](architecture.md)：各层和请求路径。
- [design.md](design.md)：具体方案：拓扑、节点基线、每个组件的安装方式、安装顺序、带端口的请求路径、GPU 显存预算、风险、待定事项。
- [deployment-options.md](deployment-options.md)：两种方案，Local（Mac Mini）和 Cloud（Vultr）：逐层说明哪些是真实的、模拟的、被替换的或没有的；Local 的内存预算；带图像模型的 Cloud GPU 预算；本地可行性验证。
- [local.md](local.md)：运行 Local 方案：`make` 目标、可选设置、`make verify` 检查什么、还缺什么，以及观察记录。
- [sandbox-options.md](sandbox-options.md)：沙箱之下的运行时（Kata、gVisor、runc）和沙箱管理器（OpenSandbox、agent-sandbox）的对比，附建议和待定事项。
- [demo.md](demo.md)：现场照片编辑演示，一场三幕的演示：各幕和带时间的脚本、页面、经 Agentgateway 的 agent 工具、请求时序、可达性、两次安排好的拦截和 trace、舞台摄像头和投票、风险、隐私、两段新代码、故障应对阶梯和彩排清单、待定事项。
- [observability-options.md](observability-options.md)：怎样做到一个请求一条 trace，并让出口决策可见：现状、就地修补、带或不带 kagent 的 agent-substrate、更新的 vLLM-Omni；agent-substrate 是什么。负责人选择了就地修补（V1）；文档记录了这个决定、对 V1 的验证结果，以及仍未解决的问题。
- [compatibility.md](compatibility.md)：已固定版本的兼容性矩阵，每一行都附有依据和状态。
- [roadmap.md](roadmap.md)：P0/P1/P2 各阶段。
- [assets/logos/README.md](assets/logos/README.md)：图中使用的 logo，以及每个 logo 的来源和条款。图本身（draw.io 源文件和导出的 SVG）在 `assets/diagrams/`。

状态：描述的是计划中的设计，做过纸面检查和离线渲染（`make virtual-test`）。云上目标环境里什么都没有部署。Local 方案可以拉起来（`local.md`）；其余执行过的检查，是记录在 `deployment-options.md` 第 9 节里的几次一次性本地可行性验证。
