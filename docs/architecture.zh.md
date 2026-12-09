---
source_hash: ef0743588145f729
title: 本地架构
---

# 本地架构

![Apple 芯片 Mac 上的本地部署架构。模型运行在 macOS 上，演示服务运行在 OrbStack 的 K3s 集群内。](assets/diagrams/local-deployment-zh.svg)

| 边界 | 组件 |
| --- | --- |
| macOS | llama.cpp 提供 Qwen3-4B。演示命令把回环端口转发到集群网关。 |
| OrbStack 内的单节点 K3s | 运行 Agentgateway、照片应用、OpenSandbox 服务、MCP 服务和沙箱 Pod。安装发布演示后，也运行发布控制台、读取服务、写入服务和 checkout 工作负载。 |
| 沙箱 Pod | 默认运行时为 gVisor。NetworkPolicy 和 Agentgateway HTTP 代理限制沙箱出站访问。 |
| 遥测 | Prometheus 和 Grafana 采集和展示指标。通过 `TRACING=on` 启用 Jaeger。 |
| 外部图像服务 | 配置后，照片应用直接把图片发给对应的服务。图像凭证保存在应用的 Secret 中。 |

## 共用调用路径

浏览器经回环端口转发访问 Agentgateway，再由演示入口到达照片应用或发布控制台。两个应用都会启动 DeepSeek Harness 运行时。运行时把模型请求发给网关的内部监听器，再由网关路由到 macOS 上的 llama.cpp。模型和工具路由仅挂在内部监听器上。[本地部署](local.md)列出了打开浏览器入口和查看工作负载的方法。

## 照片编辑

照片应用的 worker 将原图放入 OpenSandbox 沙箱。Agent 通过 Agentgateway 的 MCP 入口，将原图规范化，调用应用的图像工具，然后等待沙箱为最终结果添加标记。worker 会验证图像后端和沙箱是否确实产生了所需结果。

浏览器通过 WebSocket 接收应用状态，并可拉取结果。防护演练面板使用网关指标和应用计时。启用 Jaeger 后，任务的 trace ID 还会串起网关与应用 span。照片应用直连图像服务的调用以应用 span 记录。

## Kubernetes 发布故障排查

发布演示的运行时通过单独的 MCP 入口访问只读服务，获取 checkout Deployment、Pod、就绪事件和 EndpointSlice。控制台自己再采集一份快照，并在 OpenSandbox 沙箱中校验。修复获得确认后，控制台经 HTTP 调用受限的写入服务，写入服务只给 checkout 应用预设的探针端口补丁。最后由控制台检查新发布的状态、端点和 Service 响应。

权限和流程边界见[实现设计](design.md)，界面操作见[两个演示](demo.md)。
