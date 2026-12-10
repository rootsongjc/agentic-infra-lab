# Local deployment

Install OrbStack, Helm, Python 3 with PyYAML, and curl on an Apple silicon Mac. Keep OrbStack running. The first installation needs network access and disk space for pinned downloads and images. See [env.example](../profiles/local/env.example) for machine-specific overrides.

## Commands

From the repository root:

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

| Command | Effect |
| --- | --- |
| `provision` | Creates the OrbStack machine, named `ail-local` by default. |
| `bootstrap` | Installs K3s and gVisor, applies the profile's bootstrap objects and starts llama.cpp on macOS with Qwen3-4B. |
| `deploy` | Applies the ordered charts and manifests in the [Local profile](../profiles/local/profile.yaml), builds and imports the demo image, and configures per-deployment Secrets. |
| `verify` | Checks live prerequisites and submits a sample photo job. |
| `demo` | Opens the loopback gateway entry and prints the catalog URL. The default is `http://127.0.0.1:8088/`. Keep the process running. |
| `destroy` | Stops the model, deletes the VM and removes the kubeconfig. Cached downloads stay in `.out/local/cache` unless `AIL_PURGE=1` is set. |

Downloads use the versions and checksums in [versions.yaml](../versions.yaml). The app can run with the local stub image backend. Configure a paid provider in `.env.local` and redeploy for real image editing. Both browser jobs and the sample run by `verify` can incur charges. [Image configuration](../apps/demo/README.md#the-image-step)

To add Jaeger, run both `make deploy PROFILE=local TRACING=on` and `make verify PROFILE=local TRACING=on`.

## Install the release demo

After the base verification passes, run `hack/local/release-demo.sh deploy`. Refresh the catalog and open `/demos/release/`. The script creates the checkout fixture with the readiness fault on first install and preserves the existing Deployment on reinstall.

Base verification checks Pod readiness across namespaces, so it can fail while the checkout fault is active. Repair checkout in the demo before repeating `make verify`. Use the [demo walkthrough](demo.md#kubernetes-rollout-troubleshooting) to validate diagnosis and repair.

## What make verify checks

The script checks the pinned K3s node, Pod readiness, Programmed gateways, local model access through Agentgateway, MCP authentication, sandbox creation and runtime, sandbox egress policy and refusal metrics. It also runs a sample photo job and checks for Jaeger spans when configured. Independent profile checks report their own status. A skipped check is printed with a reason.

## Access K3s from macOS

Run from the repository root. Use the pinned executable under `.out/bin/` if `kubectl` is missing from your PATH.

```sh
export KUBECONFIG="$PWD/.out/local/kubeconfig"
kubectl get nodes -o wide
kubectl get pods -A
kubectl get gateways,httproutes -A
kubectl get events -A --sort-by=.lastTimestamp
```

Use `orb -m ail-local` to inspect the VM itself. Inside it, `sudo systemctl status k3s --no-pager` and `sudo journalctl -u k3s -n 100 -f` show the service status and recent logs.

## Use the local model

On the Mac running the lab, open the [llama.cpp chat UI](http://127.0.0.1:8080/). An OpenAI-compatible client can use `http://127.0.0.1:8080/v1` as its base URL and `qwen3-4b` as its model. The local server binds to loopback and requires no API key. From the repository root, `hack/local/llama.sh status` checks the server and `hack/local/llama.sh start` starts it if needed.

```sh
curl -fsS http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3-4b","messages":[{"role":"user","content":"Explain TTFT in one sentence."}],"max_tokens":64}' \
  | python3 -m json.tool
```

Read the response's `usage` for token counts, `timings.prompt_ms` for prefill and `timings.predicted_per_second` for generation speed. To inspect SSE, use `curl -N` with `"stream":true` and `"stream_options":{"include_usage":true}` in the request. The final usage event carries the counts. A streaming client measures TTFT from request start to the first event with model output.

To test the model through Agentgateway, run this in a separate terminal with the lab kubeconfig and repeat the request on port `18080`:

```sh
kubectl -n inference port-forward svc/inference-gateway 18080:80
```

## Traces and metrics

Use **Agent model usage** on either [demo page](demo.md#agent-model-usage) to inspect individual calls and the run total. It works with tracing off. Agentgateway exports aggregate Prometheus histograms, including `agentgateway_gen_ai_client_token_usage` and `agentgateway_gen_ai_server_time_to_first_token`. With Jaeger, inspect model spans by trace ID for attributes such as `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`. The llama.cpp `/metrics` endpoint is separate and requires the server to start with `--metrics`.

Run each port-forward in a separate terminal with the lab kubeconfig:

```sh
kubectl -n tracing port-forward svc/jaeger 16686:16686
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
```

Jaeger is available at `http://127.0.0.1:16686` when tracing is deployed. Grafana at `http://127.0.0.1:3000` includes the **Release drill** dashboard after the release install.

See the [runbook](runbook.md) for rehearsals, access checks and recorded observations.
