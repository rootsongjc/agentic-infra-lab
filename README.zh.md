---
title: Agentic Infra Lab
---

# Agentic Infra Lab

[中文站点](https://agentic-infra-lab.jimmysong.io/zh/) · [English README](README.md)

用一台 Apple 芯片 Mac 运行两条 Agent 工作流。OrbStack 内运行单节点 K3s，macOS 上的 llama.cpp 提供 Qwen3-4B，Agentgateway 路由模型和工具流量，OpenSandbox 使用 gVisor 隔离任务。Local profile 已在配备 M4 和 16 GB 内存的 Mac Mini 上运行。

## 本地架构

![Apple 芯片 Mac 上的本地部署架构。模型运行在 macOS 上，演示服务运行在 OrbStack 的 K3s 集群内。](docs/assets/diagrams/local-deployment-zh.svg)

[查看调用路径和沙箱边界](docs/architecture.zh.md)。

## 演示

| 演示 | 实际运行的流程 |
| --- | --- |
| **照片编辑** | Agent 在沙箱中规范化图片，再调用图像工具并完成结果。控制台展示进度、时间线、限流和出站检查。 |
| **Kubernetes 发布故障排查** | Agent 从真实的 Kubernetes 发布中采集证据。控制台在沙箱里校验，等待操作者确认探针修正，再通过 Service 验证恢复情况。 |

## 在 Mac 上运行

准备 OrbStack、Helm、带 PyYAML 的 Python 3 和 curl。启动 OrbStack，在仓库根目录执行：

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

保持最后一条命令运行。打开它打印的目录页，默认地址为 `http://127.0.0.1:8088/`。选择**图片生成**，按 **P** 导入照片，选定主题后按 **Enter**。打开**调用拓扑**查看组件关系，或打开**时间线**查看已记录的事件。图像步骤默认生成带标记的占位图。配置图像服务后，照片会发送给该服务，`verify` 提交的示例任务也可能计费。[本地部署](docs/local.md) · [图像配置](apps/demo/README.zh.md#图像步骤)

## 运行发布故障演示

部署本地环境后执行：

```sh
hack/local/release-demo.sh deploy
```

刷新目录页，打开 `/demos/release/` 下的 **Kubernetes 发布排障**。首次安装时，checkout 演示工作负载的就绪探针处于故障状态。选择**诊断发布**，查看证据和拟议修改，然后确认修复。检查是否达到 1/1 副本就绪、有就绪的 EndpointSlice，并且 Service 返回 HTTP 200。选择**引入就绪探针故障**可以再演示一次。此演示无需图像服务凭证。[演示操作](docs/demo.zh.md#kubernetes-发布故障排查)

## 状态

| 范围 | 状态 |
| --- | --- |
| 本地环境 | 已在 Apple 芯片 Mac 上通过 OrbStack 运行 K3s 和 gVisor。 |
| 照片编辑 | 已在本地环境运行。没有凭证时图像后端为占位实现。Azure 和阿里云百炼均有编辑合成测试图片的记录。 |
| 发布故障排查 | 单独安装后在本地 K3s 上运行。演练记录见运行手册。 |
| 可观测性 | 两个演示均显示[模型用量和延迟](docs/demo.zh.md#agent-模型用量)。Local 部署 Prometheus 和 Grafana。启用 Jaeger 时，在 `deploy` 和 `verify` 中都加上 `TRACING=on`。 |
| 独立预览 | 模拟照片流程，发布页面展示只读拓扑。 |

按 **Ctrl+C** 关闭网关入口。运行 `make destroy PROFILE=local` 停止本地模型服务并删除实验虚拟机。默认保留下载缓存。

[文档索引](docs/README.md) · [架构](docs/architecture.md) · [运行手册](docs/runbook.md) · [未来计划](docs/roadmap.md) · [Apache 2.0 许可证](LICENSE)
