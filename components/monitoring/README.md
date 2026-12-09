# Monitoring

The Local profile deploys the pinned kube-prometheus-stack chart with [Local values](../../profiles/local/monitoring-values.yaml). Prometheus collects gateway metrics used by the photo guardrail panel. The release install adds an application metrics endpoint monitor and a Grafana dashboard. See [Dashboards](../../dashboards/README.md) for access.
