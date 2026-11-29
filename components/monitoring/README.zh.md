---
title: components/monitoring
source_hash: 22153b4a86228478
---

保留期短的 [Prometheus](https://github.com/prometheus/prometheus)，加单个 [Grafana](https://github.com/grafana/grafana) 实例。仪表盘在 [`../../dashboards/`](../../dashboards/) 里。

完整的日志平台不在范围之内。trace 是一个单独的组件，见 [`../jaeger/`](../jaeger/)；开启链路追踪时，Grafana 会得到 Jaeger 这个数据源。

状态：纸面上的配置。`values.yaml`（chart `kube-prometheus-stack` 93.11.1），以及 `manifests/`，里面是 HAMi 和 kata-monitor 的 monitor。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
