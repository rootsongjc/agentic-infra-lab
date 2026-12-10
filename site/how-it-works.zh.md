---
source_hash: df2e2de70cc4aa91
title: 工作原理
description: >-
  跟踪两个演示中的模型和工具调用，了解请求如何经过 Agentgateway、DeepSeek Harness、llama.cpp 和 OpenSandbox。
---

# 工作原理

两个演示共用 Mac 上的回环入口。浏览器经该入口访问 K3s 中的 Agentgateway。DeepSeek Harness 通过网关将语言模型请求发给 macOS 上的 llama.cpp。

## 照片编辑

![照片编辑调用拓扑。Agentgateway 将模型请求路由到 llama.cpp，将沙箱工具调用路由到 OpenSandbox。](../docs/assets/diagrams/photo-call-topology-zh.svg)

1. 照片应用收到上传后，把图片放入 OpenSandbox 沙箱。若已有预先启动的沙箱和 Agent 运行时，就复用这次准备的实例。
2. Agent 经 Agentgateway 调用 MCP，请 OpenSandbox 规范化照片。`edit_image` 在应用中启动图像后端，Agent 再调用沙箱工具等待结果并添加标记。
3. 应用验证并收集结果。如果某一步由应用补做，页面会明确标出。任务结束后，沙箱和运行时都会释放。

启用外部图像编辑服务时，由照片应用直接调用，耗时记录在应用 span 中。在沙箱出站检查里，Agentgateway 的 HTTP 代理会拒绝测试目标，NetworkPolicy 则应拦截绕过代理的直连。控制台分别显示两条路径的实际结果。

## Kubernetes 发布故障排查

![发布排障调用拓扑。读取服务从 Kubernetes 取证，写入服务在获得批准后修改 checkout。](../docs/assets/diagrams/rollout-call-topology-zh.svg)

1. Agent 经 Agentgateway 调用只读 MCP 服务，获取 Deployment、Pod、近期就绪事件和 EndpointSlice。
2. 控制台独立采集集群状态，在 OpenSandbox 沙箱中校验证据。只有证据符合演示预设的故障，才建议修正探针端口。
3. 操作者确认后，独立的写入服务只能修改 checkout Deployment。补丁会检查对象版本及原探针值是否仍与诊断时相同。
4. 控制台检查新发布的状态、就绪端点和 checkout 的 HTTP 响应。诊断结果为健康时，无需修改 Deployment。

在任一演示中打开**调用拓扑**，选择节点即可查看它发出和接收的调用。线型和颜色区分已配置、已发起、已观测和观测到失败的调用。时间线和执行轨迹显示应用已记录的运行情况。启用分布式追踪后，可在 Jaeger 中查看网关 span。
