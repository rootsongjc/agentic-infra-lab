# components/jaeger

[Jaeger](https://github.com/jaegertracing/jaeger) is the Tracing layer, added on
2026-11-27 with the three-act demo and confirmed by the owner the same day. One pod receives trace spans over OTLP, keeps them
in memory and serves the query API and the Jaeger interface. No OpenTelemetry Collector
is deployed: Jaeger v2 is built as one and takes OTLP directly.

| File | What it is |
| --- | --- |
| [`values.yaml`](values.yaml) | Chart `jaeger` 4.20.1 (Jaeger v2.23.0): OTLP in, memory storage bounded by number of traces, the query API |
| [`manifests/tracing-wiring.yaml`](manifests/tracing-wiring.yaml) | What switches tracing on elsewhere: the Agentgateway tracing policy, and a ConfigMap of environment variables that PowerContext reads if it exists |
| [`grafana-datasource-values.yaml`](grafana-datasource-values.yaml) | Layered on the monitoring chart when tracing is on: Jaeger as a Grafana data source |

The llm-d EPP is switched on in [`../llm-d/values.yaml`](../llm-d/values.yaml) and vLLM
by a flag in [`../vllm/manifests/`](../vllm/manifests/); both exist in the Cloud profiles
only, where tracing is always on. In the `local` profile tracing is **off by default**
(owner decision, 2026-11-27); `TRACING=on` installs a smaller Jaeger
([`../../profiles/local/jaeger-values.yaml`](../../profiles/local/jaeger-values.yaml)) and
the gateway policy.

Which components emit traces, which do not, and why one request is several traces:
[`../../docs/demo.md`](../../docs/demo.md), section 10. Why Jaeger and not Grafana Tempo:
the same section.

Status: configuration on paper. It is rendered and schema-checked by `make virtual-test`,
with tracing on in every profile and, for `local`, off (its default) as well. The chart with these values and the
gateway policy were applied once in a throwaway local VM, where spans from Agentgateway
arrived and Jaeger used 30 to 48 Mi (`docs/compatibility.md`, section N). **Unvalidated on
real hardware**; the EPP's and vLLM's spans have not been seen.
