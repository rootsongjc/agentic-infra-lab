---
title: 实现设计
---

# 实现设计

Local profile 按[安装顺序](../profiles/local/profile.yaml)声明 bootstrap 和 deploy 步骤。本地部署脚本获取固定版本的工具，并使用实验环境的 kubeconfig 应用这些步骤。发布演示另有安装脚本和[清单](../components/release-demo/manifests.yaml)。操作命令见[本地部署](local.md)。

## 照片任务生命周期

- 本地应用同时运行一个照片任务。worker 默认提前启动一个沙箱和一个运行时。有准备好的实例时，任务直接领取，结束后释放。
- Harness profile 禁用内置工具。照片运行时通过网关调用应用的图像工具和 OpenSandbox MCP 服务。`normalize` 与 `finish` 是通过该服务在沙箱中执行的命令。
- 图像工具先返回确认，编辑继续在应用中运行。结束步骤在沙箱中等待。worker 确认编辑有结果且带标记的图片已生成，才会报告任务成功。提醒 Agent 和应用补做的步骤分别记录。
- 页面根据任务记录渲染状态。浏览器消息使用键和值，由本地中英文字符串表渲染。开启追踪时，worker 与网关使用同一追踪上下文。

## 发布诊断和写入

- 发布读取服务使用命名空间内的只读角色，读取 checkout 及相关 Pod、事件和 EndpointSlice。发布 Agent 只接入这个 MCP 目标。控制台独立读取同样的证据，并在 OpenSandbox 中用固定脚本校验结构化快照。
- 诊断可以返回健康、针对预设故障提出修复，也可以因证据不足或不一致而失败。修复请求必须匹配当前诊断的 trace。写入服务的 Role 只能修改 checkout Deployment，服务也只接受预设的修复和故障注入动作。JSON Patch 在修改端口之前检查对象版本、容器名称和原有的探针端口。
- 控制台等待新资源版本对应的 generation 生效，再检查副本就绪状态、就绪端点和 Service 的 HTTP 200。**引入就绪探针故障**由操作者触发，并通过同一个受限写入服务重置工作负载。
- 浏览器入口是共享的访问边界。Local 使用回环入口和另行配置的私有访问规则。能访问入口的人可以提交照片任务和确认发布修复。

## 模型调用观测

2026-12-10 加入。两个演示进程各自在回环地址运行一个 HTTP 转发服务，供本进程的 Harness 调用聊天模型。服务把请求及追踪上下文转发给原有的 Agentgateway 模型路由。MCP 调用继续直连 Agentgateway。实际任务中的流式请求会要求返回用量。转发服务在收到首段输出时记录 TTFT，并从响应读取 token 计数和 llama.cpp 耗时。它边收边转发，在任务记录中只保留数值指标、模型名和请求结果。

照片 worker 通过任务快照和 WebSocket 发布指标。发布控制台在页面轮询状态时返回指标。采集从实际 Harness 轮次开始，跳过启动预热和保活调用。无需部署追踪存储即可采集。Prometheus 和 Jaeger 继续用于聚合指标和分布式追踪查询。[采集代码](../apps/demo/ail_demo/model_usage.py) · [指标口径](demo.zh.md#agent-模型用量)

[应用源码说明](../apps/demo/README.md) · [架构](architecture.md)
