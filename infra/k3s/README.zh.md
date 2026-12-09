---
source_hash: a930afd80d930c71
title: K3s
---

# K3s

执行 `make bootstrap PROFILE=local` 时，[node-setup.sh](../../hack/local/node-setup.sh)配置 Local 节点，关闭 K3s 自带的 Traefik、ServiceLB 和 Gateway API CRD。Local profile 安装固定版本的 Gateway API CRD 和 Agentgateway。节点检查和日志见[本地部署](../../docs/local.md)。
