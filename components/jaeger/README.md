# Jaeger

Local installs Jaeger with `TRACING=on`. The [tracing wiring](manifests/tracing-wiring.yaml) configures Agentgateway span export. The photo and release apps also export spans and query Jaeger when configured.

Deploy and verify with the same tracing switch. The [Local guide](../../docs/local.md#traces-and-metrics) shows the port-forward to Jaeger.
