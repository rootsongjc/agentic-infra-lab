# Agentic Infra Lab

[Documentation](https://agentic-infra-lab.jimmysong.io/) · [中文文档](https://agentic-infra-lab.jimmysong.io/zh/)

Run an AI agent on one Apple silicon Mac and follow a photo-editing job through its model, gateway, sandbox, and tools. The **Local** profile runs on a Mac Mini (Apple M4, 16 GB), no NVIDIA GPU required.

A direct image API call is enough to edit a photo. The lab uses that familiar task to show what happens when an agent can choose and call tools: which requests the gateway accepts, where tool code runs, and what the operator can see afterward.

## Diagnose a Kubernetes release locally

This opt-in demo uses Qwen3-4B to investigate a real readiness-probe fault, asks for confirmation before patching it, and verifies the result through the Service. It needs no photo or image credentials.

With the Local stack deployed, run these from the repository root:

```sh
hack/local/release-demo.sh deploy
make demo PROFILE=local
```

Open [the local demo catalog](http://127.0.0.1:8088/) to run either demo. The tailnet HTTPS hostname opens the same catalog. The demos have separate links at `/demos/image/` and `/demos/release/`. Anyone with access to the entry can run the demos. Select **Kubernetes rollout troubleshooting**. The lab opens in English. Use **EN / 中文** to switch languages across both demos. Select **Inject readiness fault**, start a diagnosis, review the probe change, and confirm the repair. Check for **1/1 ready replicas, a ready EndpointSlice, and HTTP 200**. The diagnosis can also be run against the healthy release. In **Execution trace**, expand a tool call to see its timing and result. The trace continues through sandbox validation, approval and the service check. With tracing enabled, it also shows individual model requests. On the host Mac, the Jaeger link uses the local port-forward on port 16686. Grafana includes the **Release drill** dashboard.

## Run the demo on your Mac

You need Apple silicon, OrbStack, Helm, Python 3 with PyYAML, and curl. Keep OrbStack running. The first setup downloads pinned binaries, images, and a model, so it needs network access and disk space. See the [Local guide](docs/local.md) for setup and troubleshooting.

From the repository root, run these in order:

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

Open the **Lab demos** URL printed by the last command and select the photo demo. Leave that terminal running. Verification checks the deployment and runs one sample job. To use Jaeger, add `TRACING=on` to both `deploy` and `verify`.

**Try it without provider credentials.** The agent, model, gateway, and sandbox run locally. The image step applies a marked local placeholder (stub), so you can exercise the full workflow. **Try real photo editing.** Configure a supported image provider before deployment. The app sends the photo to that service, and both verification and demo jobs can incur charges. [Image configuration](apps/demo/README.md#the-image-step)

Azure receives one image-edit request per job by default. If the edit fails and Alibaba Model Studio is configured, it takes over.

## Follow one job

1. Import a photo with **P**, choose the Moon theme, and press **Enter**. Watch the job steps and compare the input and output with **F**.
2. Press **B** to run the built-in rate-limit drill and see which requests received HTTP 429.
3. Press **D** to run the built-in sandbox egress check. It uses a generated test card to show the proxy refusal and whether anything reached the receiver.
4. Open **Job** and press **T** for the timeline. With tracing enabled, look for gateway spans. The page labels application timings when a trace is unavailable.

## Where it runs

| Where | What it does |
| --- | --- |
| **macOS** | llama.cpp runs Qwen3-4B, the model the agent uses to decide which tools to call. |
| **One K3s node in OrbStack** | The demo app runs DeepSeek Harness. Agentgateway handles entry, model, and tool traffic. OpenSandbox provides a gVisor sandbox for each job. |
| **Observability in K3s** | Prometheus collects metrics, Grafana provides a viewer, and optional Jaeger receives traces. |
| **Optional image service** | The demo app submits the photo to the configured provider. This is the external call for real photo editing. |

To see the running workloads, point Kubernetes commands at the lab's kubeconfig:

```sh
export KUBECONFIG="$PWD/.out/local/kubeconfig"
kubectl get nodes
kubectl get deployments,statefulsets,daemonsets,pods,services -A
kubectl get gateways,httproutes -A
kubectl get pods -n opensandbox -w
```

If `kubectl` is absent from your PATH, use the pinned executable downloaded to `.out/bin/`. Start the sandbox watch before submitting the job to catch the prewarmed sandbox and its cleanup. With tracing enabled, open Jaeger locally using `kubectl -n tracing port-forward svc/jaeger 16686:16686` and visit `http://127.0.0.1:16686`. [Deployment and service checks](docs/local.md#what-make-verify-checks) · [Request paths](site/how-it-works.md)

## Status

| Area | Status |
| --- | --- |
| Local deployment | Runs on Apple silicon with OrbStack and gVisor. |
| Photo job and guardrail drills | Run in Local. The image backend is a stub without provider credentials. |
| llm-d routing | Runs separately against simulated backends. The agent job uses the real host model. |
| Memory and audience uploads | Planned. |
| Cloud profile | Designed and checked offline. The target environment uses two Vultr servers and one 48 GB L40S. Deployment there is planned. |

### Rehearsal record

A stage job took 17.5 to 21 s (eight jobs, median 18.4 s; 2026-11-29, an idle Mac, a synthetic test picture). That Azure setup sent three identical requests at once with the first picture used. [Rehearsal record](docs/runbook.md)

## Clean up

`make destroy PROFILE=local` stops the local model server and deletes the lab VM. Downloaded files remain available for a future setup.

[Local operations](docs/local.md) · [Design](docs/design.md) · [Roadmap](docs/roadmap.md) · [Apache 2.0 license](LICENSE)
