# components/monitoring

[Prometheus](https://github.com/prometheus/prometheus) with short retention and a
single [Grafana](https://github.com/grafana/grafana) instance. Dashboards live in
[`../../dashboards/`](../../dashboards/).

A full logging platform is out of scope. Traces are a component of their own,
[`../jaeger/`](../jaeger/); when tracing is on, Grafana gets Jaeger as a data source.

Status: configuration on paper. `values.yaml` (chart `kube-prometheus-stack` 93.11.1) and `manifests/` with monitors for HAMi and kata-monitor. It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
