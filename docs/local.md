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

## Traces and metrics

Run each port-forward in a separate terminal with the lab kubeconfig:

```sh
kubectl -n tracing port-forward svc/jaeger 16686:16686
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
```

Jaeger is available at `http://127.0.0.1:16686` when tracing is deployed. Grafana at `http://127.0.0.1:3000` includes the **Release drill** dashboard after the release install.

See the [runbook](runbook.md) for rehearsals, access checks and recorded observations.
