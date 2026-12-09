---
source_hash: 2e2b8317777a0bb1
title: 演示部署
---

# 演示部署

- [demo-entry.yaml](manifests/demo-entry.yaml) 经由网关提供目录、演示页面、照片 API 和 WebSocket，并配置照片请求的限流和应用入口限制。
- [demo-app.yaml](manifests/demo-app.yaml) 部署照片应用和 OpenSandbox MCP 服务。[Local 限制](../../profiles/local/manifests/demo-limits.yaml)允许同时运行一个照片任务。
- [发布清单](../release-demo/manifests.yaml)由 `hack/local/release-demo.sh deploy` 单独安装，包含控制台、读取服务、写入服务、checkout 工作负载、MCP 路由、策略和 Grafana 仪表盘。

[部署指南](../../docs/local.md) · [应用源码说明](../../apps/demo/README.md)
