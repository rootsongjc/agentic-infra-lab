# components/agent-substrate

[Agent Substrate](https://github.com/agent-substrate/substrate) is a runtime for
sandboxed agent workloads. It is in the `full` profile for one reason: kagent 1.0.1
requires it (owner decision, 2026-11-27). **It is not a layer of the demo path.**
OpenSandbox manages the demo's sandboxes in every profile, and nothing of the demo
touches Substrate. What it is and why it was not chosen for the demo:
[`../../docs/observability-options.md`](../../docs/observability-options.md).

## What is pinned

kagent's fork, [`kagent-dev/substrate`](https://github.com/kagent-dev/substrate), at
`v1.0.0`: four Helm charts from `oci://ghcr.io/kagent-dev/substrate/helm/`. That is what
kagent 1.0.1 installs and names as its requirement. Upstream is at `v1.0.1`, publishes no
chart and is installed by a tool built with Go from a checkout; whether kagent 1.0.1 runs
on it is unknown. The choice of the fork is put to the owner
([`../../docs/design.md`](../../docs/design.md), section 9).

| Step | Chart | Namespace | Values |
| --- | --- | --- | --- |
| `substrate-crds` | `substrate-crds` 1.0.0 | `ate-system` | chart defaults |
| `substrate-podcert` | `substrate-podcert` 1.0.0 | `podcertificate-controller-system` | [`podcert-values.yaml`](podcert-values.yaml) |
| `substrate-atelet` | `substrate-atelet` 1.0.0 (node agent, a DaemonSet) | `ate-system` | [`atelet-values.yaml`](atelet-values.yaml) |
| `substrate` | `substrate` 1.0.0 | `ate-system` | [`values.yaml`](values.yaml) |

The values are what `kagent install --dry-run` (kagent CLI 1.0.1) writes, plus one
block that sends Substrate's traces to the lab's Jaeger and switches its own metrics and
logs export off.

## What the charts do not do

- **Kubernetes feature gates.** `ClusterTrustBundle`, `ClusterTrustBundleProjection`,
  `PodCertificateRequest` and the API `certificates.k8s.io/v1beta1`, on the API server,
  the controller manager and every kubelet, set when K3s starts
  ([`../../infra/k3s/`](../../infra/k3s/)).
- **Certificate authorities**, created once; they expire after a year and nothing
  renews them.
- **PostgreSQL.** One instance, shared with kagent, with separate logins, roles and
  schemas: the development database that `kagent install` deploys in namespace `kagent`
  (`postgres:18-alpine`). Upstream says it is not intended for production.
- **Secrets**: the connection strings and the object store's credentials. The object
  store itself, RustFS, is bundled by the `substrate` chart.

`kagent install` does all four except the feature gates. `make deploy` for the `full`
profile is therefore expected to run `kagent install` with these values files, or to
repeat its steps; neither is written.

## Cost

Memory requests: 1536 Mi for Substrate; 2304 Mi with kagent, the database and one worker
pod. In use, idle, in the probe: about 360 Mi and 550 Mi. No GPU.

Status: configuration on paper. Rendered and schema-checked by `make virtual-test`.
`kagent install` with its defaults, which installs the same four charts, ran once in a
throwaway OrbStack machine on arm64 next to this lab's gateway, Jaeger, gVisor and
OpenSandbox (2026-11-28; `docs/compatibility.md`, P20 to P27). These values files as a
whole were not applied, no agent was run, and nothing is known about Substrate next to
HAMi, vLLM or a GPU node (P29, P30). **Unvalidated on real hardware.**
