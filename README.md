# Agentic Infra Lab

[Documentation](https://agentic-infra-lab.jimmysong.io/) · [中文文档](https://agentic-infra-lab.jimmysong.io/zh/)

Run two agent workflows on one Apple silicon Mac. The lab uses a single K3s node in OrbStack, a Qwen3-4B model served by llama.cpp on macOS, Agentgateway for model and tool traffic, and OpenSandbox with gVisor for isolated work. The Local profile ran on a Mac Mini (Apple M4, 16 GB).

## Local architecture

![Local deployment on an Apple silicon Mac. The model runs on macOS and the demo services run in K3s inside OrbStack.](docs/assets/diagrams/local-deployment.svg)

[Read about the request paths and sandbox boundaries](docs/architecture.md).

## Demos

| Demo | What runs |
| --- | --- |
| **Photo editing** | The agent normalizes a photo in a sandbox, calls the image tool and finishes the result. The console shows progress, a timeline, and rate-limit and egress drills. |
| **Kubernetes rollout troubleshooting** | The agent gathers evidence from a real Kubernetes rollout. The console validates it in a sandbox, asks you to approve the probe correction, then verifies the repaired workload through its Service. |

## Run on your Mac

Install OrbStack, Helm, Python 3 with PyYAML, and curl. Start OrbStack and run these commands from the repository root:

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

Keep the last command running. Open its catalog URL at `http://127.0.0.1:8088/` by default. Select **Image generation**, import a photo with **P**, select a theme and press **Enter**. Open **Call topology** to see how the components connect, or **Timeline** for recorded events. By default the image step produces a labeled placeholder. Configuring an image provider sends the photo to that service and may incur charges, including the sample photo job submitted by `verify`. [Local deployment](docs/local.md) · [Image settings](apps/demo/README.md#the-image-step)

## Run the rollout demo

With the local stack deployed, run:

```sh
hack/local/release-demo.sh deploy
```

Refresh the catalog and open **Kubernetes rollout troubleshooting** at `/demos/release/`. The checkout fixture starts with a broken readiness probe on first install. Select **Diagnose rollout**, review the evidence and proposed change, then select **Approve fix**. Check for 1/1 ready replicas, a ready EndpointSlice and HTTP 200. Use **Inject readiness fault** to repeat the exercise. This demo needs no image credentials. [Demo walkthrough](docs/demo.md#kubernetes-rollout-troubleshooting)

## Status

| Area | Status |
| --- | --- |
| Local stack | Runs on Apple silicon with OrbStack, K3s and gVisor. |
| Photo demo | Runs on the local stack. The image backend is a stub without credentials. Azure and Alibaba Model Studio have edited synthetic test images in recorded runs. |
| Rollout demo | Runs on local K3s after the separate install. Rehearsal evidence is recorded in the runbook. |
| Observability | Both demos display [model usage and latency](docs/demo.md#agent-model-usage). Prometheus and Grafana are deployed with Local. Add `TRACING=on` to both `deploy` and `verify` for Jaeger. |
| Standalone preview | Simulates the photo workflow. The rollout page shows a read-only topology. |

Stop the gateway entry with **Ctrl+C**. Run `make destroy PROFILE=local` to stop the local model server and delete the lab VM. Downloads remain cached by default.

[Documentation index](docs/README.md) · [Architecture](docs/architecture.md) · [Runbook](docs/runbook.md) · [Future plans](docs/roadmap.md) · [Apache 2.0 license](LICENSE)
