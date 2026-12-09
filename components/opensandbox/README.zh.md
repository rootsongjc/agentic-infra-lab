---
source_hash: fd9362d45d69eec8
title: OpenSandbox
---

# OpenSandbox

Local 使用 OpenSandbox 创建用完即销毁的沙箱，处理照片和校验发布证据。照片 Agent 经 Agentgateway 调用沙箱 MCP 服务。发布控制台通过自己的 MCP 路由收集证据，再在沙箱中运行校验脚本。

[Local profile](../../profiles/local/profile.yaml)配置 OpenSandbox 服务、运行时和策略。[沙箱 NetworkPolicy](manifests/sandbox-network-policy.yaml)限制沙箱命名空间的出站访问。调用路径见[本地架构](../../docs/architecture.md)。
