# Compatibility matrix

Status: **paper check, plus one local feasibility probe.** Nothing in this document has run
on a GPU or on the Vultr target. Sections A to J record what upstream sources and the
offline virtual test say about the versions pinned in
[`../versions.yaml`](../versions.yaml), looked up on 2026-11-26. Sections K, L and M, added on
2026-11-27, cover the Local option ([`deployment-options.md`](deployment-options.md)) and
the photo-editing demo ([`demo.md`](demo.md)) and the sandbox runtime and manager options
([`sandbox-options.md`](sandbox-options.md)). Section N, added the same day, covers the
second iteration of the demo: tool calls through Agentgateway, the two staged
interceptions, tracing and the stage camera. Section O, also of that day, covers
[`observability-options.md`](observability-options.md): agent-substrate and the ways to
get one trace per request. Some K, M, N and O rows were executed once on
the owner's Mac Mini, on arm64.

## How to read it

Every row is one claim about two or more pinned versions. Each carries its evidence and
one of five statuses:

| Status | Meaning |
| --- | --- |
| **Verified by source** | An upstream document, chart metadata, release note or source file at the pinned tag states it. Linked. |
| **Verified by dry-run** | A check in `make virtual-test` executed and passed. The check name is given. This is rendering and schema validation, not a running system. |
| **Verified by local probe** | A check was executed once on the owner's Mac Mini on 2026-11-27 (a throwaway Lima VM or OrbStack machine, or a native process), and the observed output is given. Sections K to O only. One run on one arm64 machine: not validation of the Vultr target, and no figure in such a row is a benchmark. |
| **Inferred** | No source states it directly; it follows from sourced facts by reasoning. The reasoning is given. It may be wrong. |
| **Unknown** | No evidence was found either way. Listed again under [Unknowns](#unknowns). |

"Verified by source" and "Verified by dry-run" never mean "seen working". The virtual test
cannot prove anything about the GPU, the NVIDIA driver, KVM, a Kata guest booting, real
scheduling, runtime behaviour or performance. "Verified by local probe" means seen
working once, in the setting the row describes, and nowhere else.

Tags used in links: K3s `v1.37.2+k3s1`, HAMi `v2.11.0`, Kata Containers `4.4.0`,
vLLM `v0.31.0`, llm-d `v1.0.0`, llm-d-router `v1.0.0`, Agentgateway `v1.7.0`, OpenSandbox
`release-1.2.1`, PowerContext `powercontext-v1.6.0`, kagent `v1.0.1`, DeepSeek Harness
`dsh-v0.2.2-rc.2` (the harness pin since 2026-11-27; row G8 concerns `0.2.2-rc.1`).
Sections K and L also use llm-d-inference-sim `v1.2.0`, HAMi
mock-device-plugin `v1.0.1`, vLLM-Omni `v0.30.0`, whisper.cpp `v1.9.6` and llama.cpp
`v1.1.0`. Section N also uses Jaeger `v2.23.0` and the K3s fork of kube-router
`v2.11.1-k3s1`.

## Final version set

| Item | Pin | Chart / artifact | Changed from previous pin |
| --- | --- | --- | --- |
| K3s | `v1.37.2+k3s1` | Kubernetes v1.37.2, containerd v2.3.7-k3s1, runc v1.4.2 | No |
| Kubernetes (kubeadm fallback) | `v1.37.3` | - | No |
| Gateway API CRDs | `v1.6.3` | `standard-install.yaml` | **New pin** (was unpinned) |
| Gateway API Inference Extension CRDs | `v1.6.2` | `v1-manifests.yaml` | **New pin** (was unpinned) |
| Kata Containers (sandbox runtime, opt-in since 2026-11-27) | `4.4.0` | chart `kata-deploy` 4.4.0 (OCI) | No |
| HAMi | `v2.11.0` | chart `hami` 2.11.0 | No |
| vLLM | `v0.31.0` | image `docker.io/vllm/vllm-openai:v0.31.0` | **Yes**, was `v0.34.0` |
| llm-d | `v1.0.0` | chart `llm-d-router-gateway` v1.0.0 (OCI), EPP image v1.0.0 | No |
| Agentgateway | `v1.7.0` | charts `agentgateway-crds`, `agentgateway` v1.7.0 (OCI) | No |
| PowerContext | `powercontext-v1.6.0` | no chart used; image built from the tag | No |
| seekdb | `v1.4.1` | embedded: `pylibseekdb==1.4.1.post2` | No |
| OceanBase (alternative) | `v4.6.0_CE_BP1` | not used by any profile | No |
| OpenSandbox | `release-1.2.1` | in-repo chart `opensandbox` 1.2.1; `opensandbox-mcp==1.2.1` | No |
| kagent | `v1.0.1` | charts `kagent-crds`, `kagent` 1.0.1 (OCI) | No |
| Monitoring chart | `kube-prometheus-stack` 93.11.1 | ships Prometheus v3.16.0, Grafana 13.3.2 | **New pin** (chart was unresolved) |
| Prometheus / Grafana | `v3.16.0` / `v13.3.2` | via the chart above | No |
| DeepSeek Harness | `dsh-v0.2.2-rc.2`, as the Python SDK `0.2.2rc2` | `deepseek-harness-sdk==0.2.2rc2`, bundling `deepseek-harness-runtime-bin==0.2.2rc2` | **Yes**, twice: `dsh-v0.2.3-alpha.2` to the CLI `dsh-v0.2.2-rc.1`, then to this by owner decision on 2026-11-27 |
| Qwen3-4B | HF revision `1cfa9a72...` | - | **Resolved** (was empty) |
| NVIDIA Container Toolkit | `v1.20.2` | host package | **New pin** |
| NVIDIA driver | branch r580 or newer, exact version TODO | host package | **New constraint** |
| llm-d-inference-sim (`local` only) | `v1.2.0` | image `ghcr.io/llm-d/llm-d-inference-sim:v1.2.0` | **New pin** (2026-11-27) |
| Lima (`local` host) | `v2.3.0` | host tool, `vz` driver | **New pin** (2026-11-27) |
| llama.cpp (`local` host) | `v1.1.0`, build `b12774` | host binary | **New pin** (2026-11-27) |
| Qwen3-4B GGUF (`local`) | HF revision `bc640142...`, `Q4_K_M` | 2.33 GiB file | **New pin** (2026-11-27) |
| whisper.cpp (`local` host, optional) | `v1.9.6` | host binary; not probed | **New pin** (2026-11-27) |
| vLLM-Omni (`minimal`, `full`) | `v0.30.0` | image `docker.io/vllm/vllm-omni:v0.30.0` | **New pin** (2026-11-27) |
| FLUX.2 [klein] 4B (`minimal`, `full`) | HF revision `e7b7dc27...` | - | **New pin** (2026-11-27) |
| gVisor (sandbox runtime, the default in all profiles since 2026-11-27) | `release-20261123.1` | node binaries from the release tarball; no chart, no image | **New pin** (2026-11-27) |
| Whisper large-v3-turbo (`minimal`, `full`) | HF revision `41f01f3f...` | - | **New pin** (2026-11-27) |
| Jaeger (tracing; always on in the Cloud profiles, off by default in `local`) | `v2.23.0` | chart `jaeger` 4.20.1; image `jaegertracing/jaeger:2.23.0` | **New pin** (2026-11-27), a new component |

### Changes from the previous pins and why

1. **vLLM `v0.34.0` to `v0.31.0`.** The llm-d v1.0.0 GPU recipe ships
   `docker.io/vllm/vllm-openai:v0.31.0`
   ([kustomization](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/recipes/modelserver/components/images/gpu-vllm/release/kustomization.yaml)),
   and llm-d's release testing runs those guides on the release branch. No source shows
   v0.34.0 with llm-d v1.0.0. In addition, v0.34.0 changes the default KV-cache sizing on
   CUDA to an "extensible KV cache" that reserves address space through CUDA virtual
   memory ([`vllm/config/cache.py` at v0.34.0](https://github.com/vllm-project/vllm/blob/v0.34.0/vllm/config/cache.py)),
   which nobody has shown to work under a HAMi memory quota. This is the newest vLLM for
   which there is evidence, not a proven conflict in v0.34.0.
2. **DeepSeek Harness `dsh-v0.2.3-alpha.2` to `dsh-v0.2.2-rc.1`, and then to the SDK
   `0.2.2rc2`.** The second step is an owner decision of 2026-11-27: the harness now runs
   through its Python SDK, no SDK exists for `0.2.2-rc.1`, and the pin follows what is in
   the request path. It knowingly leaves the release the plugin was accepted against
   (rows G8, L17). The first step was made because PowerContext v1.6.0
   documents its DSH plugin acceptance against `0.2.2-rc.1` only and says: "Do not infer
   support for another DSH release from this result"
   ([dsh.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/integrations/dsh.md)).
3. **Gateway API pinned at `v1.6.3`, not the latest `v1.7.0`.** Agentgateway 1.7.x
   documents Gateway API 1.4 to 1.6 as supported
   ([version table](https://agentgateway.dev/docs/kubernetes/latest/release-notes/versions/));
   the llm-d router v1.0.0 is built against v1.6.3; K3s v1.37.2+k3s1 bundles v1.6.3.
4. **Inference Extension pinned at `v1.6.2`**, the release llm-d v1.0.0 pins and both the
   llm-d router and Agentgateway v1.7.0 are built against.
5. **Monitoring chart resolved to `kube-prometheus-stack` 93.11.1**, which ships exactly
   the pinned Prometheus v3.16.0 and Grafana 13.3.2 and provides the
   ServiceMonitor/PodMonitor CRDs that the Agentgateway and llm-d charts emit.
6. **Qwen3-4B revision** resolved to the current `main` commit on Hugging Face.
7. **Kata shim**: not a version change, but the plan uses RuntimeClass
   `kata-qemu-runtime-rs` (Rust runtime), not `kata-qemu` (Go runtime, deprecated upstream
   since 4.0). See row E4.

Pins that stayed at the latest tag did so because no conflict was found, not because
they were shown to work together. Agentgateway is the clearest case: llm-d's own
documents name v1.1.0, v1.4.1, v1.4.x and v1.5.0 in different places, never v1.7.0
(row B8).

## A. Kubernetes (K3s v1.37.2+k3s1) versus each component

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| A1 | K3s v1.37.2+k3s1 embeds Kubernetes v1.37.2, containerd v2.3.7-k3s1, runc v1.4.2 | [K3s release notes](https://github.com/k3s-io/k3s/releases/tag/v1.37.2%2Bk3s1), "Embedded Component Versions"; virtual test `source: k3s-embedded-kubernetes` | Verified by source |
| A2 | HAMi 2.11.0 accepts Kubernetes 1.37 | Chart `kubeVersion: ">= 1.23.0-0"` ([Chart.yaml](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/charts/hami/Chart.yaml)); docs: "Kubernetes 1.23 or later" ([prerequisites](https://project-hami.io/docs/installation/prerequisites)); built with `k8s.io/client-go v0.37.2` ([go.mod](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/go.mod)) | Verified by source |
| A3 | HAMi chart renders and validates against Kubernetes v1.37.2 schemas | virtual test `kube-version`, `render`, `schema` for step `hami` | Verified by dry-run |
| A4 | Kata 4.4.0 has no upper Kubernetes bound and needs at least v1.22 | "at least version v1.22 is recommended" ([prerequisites.md](https://github.com/kata-containers/kata-containers/blob/4.4.0/docs/prerequisites.md)); the `kata-deploy` chart declares no `kubeVersion` | Verified by source |
| A5 | Kata 4.4.0 accepts containerd v2.3.7 | `externals.containerd`: minimum v2.3, latest v2.4 ([versions.yaml](https://github.com/kata-containers/kata-containers/blob/4.4.0/versions.yaml)) | Verified by source |
| A6 | `kata-deploy` 4.4.0 renders with `k8sDistribution: k3s` and validates | virtual test `render`, `schema` for step `kata` | Verified by dry-run |
| A7 | llm-d v1.0.0 with Agentgateway expects one of the three most recent Kubernetes minors (1.35 to 1.37 on 2026-11-26) | [agentgateway.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/infrastructure/gateway/agentgateway.md), prerequisites; router built with `k8s.io/client-go v0.37.1` ([go.mod](https://github.com/llm-d/llm-d-router/blob/v1.0.0/go.mod)) | Verified by source |
| A8 | Agentgateway 1.7.x supports Kubernetes 1.32 to 1.37 | [Version support table](https://agentgateway.dev/docs/kubernetes/latest/release-notes/versions/) | Verified by source |
| A9 | The llm-d and Agentgateway charts render and validate against v1.37.2 (neither declares a `kubeVersion`) | virtual test `render`, `schema` for steps `agentgateway-crds`, `agentgateway`, `llm-d` | Verified by dry-run |
| A10 | OpenSandbox 1.2.1 charts accept Kubernetes 1.37 by their `kubeVersion` (`>=1.21.1-0`), render, and use only APIs present in v1.37.2 | virtual test `kube-version`, `render`, `schema` for step `opensandbox` | Verified by dry-run |
| A11 | **OpenSandbox 1.2.1 on Kubernetes 1.37 at runtime.** Its release BOM declares `maxVersion: v1.34` ([1.2.1.yaml](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/releases/1.2.1.yaml)); 1.3.0-rc.3 declares the same; upstream CI runs kind v1.30. 1.37 is outside the declared range. No Kubernetes version satisfies both this and A7 (gap **G1**). The owner accepted the gap on 2026-11-27: stay on 1.37 and test on a real cluster ([`design.md`](design.md), section 10). A decision is not evidence, so the status does not change | virtual test reports `k8s-range` SKIP for it | Unknown |
| A12 | kagent 1.0.1 on Kubernetes 1.37: no documented range was found; the chart declares no `kubeVersion` | Built with `k8s.io/client-go v0.37.2` ([go.mod](https://github.com/kagent-dev/kagent/blob/v1.0.1/go/go.mod)), so it targets the 1.37 API | Inferred |
| A13 | kagent charts render and validate against v1.37.2 | virtual test `render`, `schema` for steps `kagent-crds`, `kagent` | Verified by dry-run |
| A14 | `kube-prometheus-stack` 93.11.1 accepts Kubernetes 1.37 (`>=1.25.0-0`, grafana subchart `^1.25.0-0`), renders and validates | virtual test `kube-version`, `render`, `schema` for step `monitoring` | Verified by dry-run |
| A15 | On K3s the control-plane components run inside the `k3s` process, so the chart's etcd, controller-manager, scheduler and kube-proxy scrape jobs must be disabled | Known K3s architecture; not checked against this chart version on a cluster | Inferred |
| A16 | The kubeadm fallback pin (v1.37.3) behaves like the K3s pin (v1.37.2) for these components | Same minor, different patch; the fallback path has no evidence of its own | Inferred |

## B. Gateway API and Inference Extension: llm-d versus Agentgateway

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| B1 | llm-d v1.0.0 pins Gateway API CRDs v1.6.2 and Inference Extension CRDs v1.6.2 | [guides/env.sh](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/env.sh); [v1.0.0 release notes](https://github.com/llm-d/llm-d/releases/tag/v1.0.0), "Infrastructure Changes"; virtual test `source: llm-d-guide-crd-pins` | Verified by source |
| B2 | The llm-d router (EPP) v1.0.0 is built against Gateway API v1.6.3 and Inference Extension v1.6.2 | [llm-d-router go.mod](https://github.com/llm-d/llm-d-router/blob/v1.0.0/go.mod); virtual test `source: llm-d-router-*-module` | Verified by source |
| B3 | Agentgateway v1.7.0 is built against Inference Extension v1.6.2, the same release as B1 and B2 | [agentgateway go.mod](https://github.com/agentgateway/agentgateway/blob/v1.7.0/go.mod); virtual test `source: agentgateway-inference-extension-module` | Verified by source |
| B4 | Agentgateway 1.7.x supports Gateway API 1.4 to 1.6; its install guide uses v1.6.3. Gateway API v1.7.0 is outside that range (its Go module is `v1.7.0-rc.3`, but the documented CRD range ends at 1.6) | [Version support table](https://agentgateway.dev/docs/kubernetes/latest/release-notes/versions/); [install guide](https://agentgateway.dev/docs/kubernetes/latest/documentation/quickstart/install/) | Verified by source |
| B5 | Using Gateway API v1.6.3 where the llm-d guides say v1.6.2 is safe | Patch release of the same minor, and the router itself is built against v1.6.3 (B2). The llm-d guides were not run with v1.6.3 by us | Inferred |
| B6 | K3s v1.37.2+k3s1 bundles Gateway API v1.6.3 CRDs as the `gateway-api-crd` chart (1.6.301) and lets it be disabled | [Release notes](https://github.com/k3s-io/k3s/releases/tag/v1.37.2%2Bk3s1); [`DisableItems`](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/pkg/cli/cmds/stage.go); chart content inspected (15 CRDs annotated `bundle-version: v1.6.3`) | Verified by source |
| B7 | The `InferencePool` the llm-d chart creates (`inference.networking.k8s.io/v1`) is served by the Inference Extension v1.6.2 CRD and validates against its schema | virtual test `crd-versions`, `schema` for step `llm-d` | Verified by dry-run |
| B8 | The `Gateway` and `HTTPRoute` objects (`gateway.networking.k8s.io/v1`) are served by Gateway API v1.6.3 and validate; `AgentgatewayParameters` validates against the v1.7.0 CRD | virtual test `crd-versions`, `schema` for steps `gateway`, `llm-d` | Verified by dry-run |
| B9 | Agentgateway handles `InferencePool` backends only with `inferenceExtension.enabled=true` (default `false`), which is also what the llm-d guide sets | [chart values](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/install/helm/agentgateway/values.yaml) (read from the published v1.7.0 chart); [llm-d agentgateway.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/infrastructure/gateway/agentgateway.md) | Verified by source |
| B10 | The llm-d + Agentgateway integration is documented upstream, but for older Agentgateway versions: the guide installs `v1.1.0`, the CI script defaults to `v1.4.1`, `artifacts.md` says `v1.4.x`, the v1.0.0 release notes say `v1.5.0`. None names v1.7.0 | [agentgateway.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/infrastructure/gateway/agentgateway.md); [install-agentgateway-crds.sh](https://github.com/llm-d/llm-d/blob/v1.0.0/.github/scripts/install-agentgateway-crds.sh); [artifacts.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/api-reference/artifacts.md); [release notes](https://github.com/llm-d/llm-d/releases/tag/v1.0.0) | Verified by source |
| B11 | **llm-d v1.0.0 works end to end behind Agentgateway v1.7.0.** Both sides are built against the same Inference Extension release (B2, B3), and v1.7.0 is in fact closer to llm-d's CRD pins than the v1.5.0 the release notes name (v1.5.0 is built against Inference Extension v1.5.0). No upstream test covers this pair | Reasoning from B2, B3, B10 | Inferred |
| B12 | With `provider.name=agentgateway` the llm-d chart renders no provider-specific resources | [recipes/router/README.md](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/recipes/router/README.md); virtual test `render` for step `llm-d` | Verified by source |
| B13 | A Gateway can be kept internal with `AgentgatewayParameters.spec.service.spec.type: ClusterIP` | [Agentgateway docs, "Internal-only ClusterIP service"](https://agentgateway.dev/docs/kubernetes/latest/documentation/setup/customize/configs/#clusterip-service). The CRD treats `service.spec` as a free-form overlay, so schema validation cannot confirm the field | Verified by source |

## C. vLLM versus llm-d, the model, CUDA and the driver

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| C1 | llm-d v1.0.0 ships `docker.io/vllm/vllm-openai:v0.31.0` in its NVIDIA GPU recipe. (The release notes are inconsistent: the component summary says v0.31.0, the image table says v0.30.0.) | [kustomization.yaml](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/recipes/modelserver/components/images/gpu-vllm/release/kustomization.yaml); [release notes](https://github.com/llm-d/llm-d/releases/tag/v1.0.0); virtual test `source: llm-d-guide-vllm-image` | Verified by source |
| C2 | vLLM v0.34.0 (the previous pin) with llm-d v1.0.0 | No source found. Reason for the downgrade, see above | Unknown |
| C3 | Every vLLM metric the llm-d EPP v1.0.0 reads exists in vLLM v0.31.0: `vllm:num_requests_waiting`, `vllm:num_requests_running`, `vllm:kv_cache_usage_perc`, `vllm:lora_requests_info`, `vllm:cache_config_info` | Metric names in [llm-d-router](https://github.com/llm-d/llm-d-router/tree/v1.0.0) source; defined in [`vllm/v1/metrics/loggers.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/v1/metrics/loggers.py) | Verified by source |
| C4 | vLLM v0.31.0 has the `hermes` tool-call parser and the `qwen3` reasoning parser | [`vllm/tool_parsers/__init__.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/tool_parsers/__init__.py); [`vllm/reasoning/__init__.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/reasoning/__init__.py) | Verified by source |
| C5 | llm-d v1.0.0 serves a Qwen3 model with `--enable-auto-tool-choice --tool-call-parser=hermes --reasoning-parser=qwen3` on this vLLM image | [optimized-baseline patch-vllm.yaml](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/optimized-baseline/modelserver/gpu/vllm/base/patch-vllm.yaml) (Qwen3-32B) | Verified by source |
| C6 | Qwen3-4B is supported by vLLM v0.31.0 | Model card: "`vllm>=0.8.5`" ([Qwen/Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B)) | Verified by source |
| C7 | Hermes tool calling works for **Qwen3-4B** specifically | C5 covers Qwen3-32B, the same model family and chat template. The 4B model was not tested by anyone we can cite | Inferred |
| C8 | The other flags in our manifest (`--revision`, `--max-model-len`, `--gpu-memory-utilization`, `--shutdown-timeout`, `--disable-access-log-for-endpoints`) exist in v0.31.0 | Present in the v0.31.0 source tree ([`vllm/config/`](https://github.com/vllm-project/vllm/tree/v0.31.0/vllm/config), [`vllm/entrypoints/launchers/cli_args.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/entrypoints/launchers/cli_args.py)); the last two are also used by C5 | Verified by source |
| C9 | The vLLM v0.31.0 image is built on CUDA 13.0.3 with PyTorch 2.13.0 | [`docker/Dockerfile`](https://github.com/vllm-project/vllm/blob/v0.31.0/docker/Dockerfile) (`ARG CUDA_VERSION=13.0.3`); [`requirements/cuda.txt`](https://github.com/vllm-project/vllm/blob/v0.31.0/requirements/cuda.txt) | Verified by source |
| C10 | CUDA 13.x needs NVIDIA Linux driver 580 or newer (580.65.06 for 13.0 GA) | [CUDA Toolkit 13.0 release notes](https://docs.nvidia.com/cuda/archive/13.0.0/cuda-toolkit-release-notes/) | Verified by source |
| C11 | An r580-branch driver supports the L40S | Not looked up in an NVIDIA support list; assumed from the L40S being a current data-centre GPU | Inferred |
| C12 | In v0.31.0 `--gpu-memory-utilization` defaults to 0.92 and is a per-instance fraction of the GPU memory the process sees | [`vllm/config/cache.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/config/cache.py) | Verified by source |
| C13 | The image `docker.io/vllm/vllm-openai:v0.31.0` exists | virtual test `image` | Verified by dry-run |

## D. HAMi versus driver, toolkit, containerd on K3s, Kubernetes and Kata

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| D1 | HAMi's default `envvar` strategy needs the NVIDIA runtime as the default runtime or selected through a RuntimeClass (`devices.nvidia.runtimeClassName`); for K3s it points to K3s's own containerd configuration | [HAMi prerequisites](https://project-hami.io/docs/installation/prerequisites) | Verified by source |
| D2 | K3s registers an `nvidia` containerd runtime when `nvidia-container-runtime` is on the node and ships a RuntimeClass named `nvidia` | [`runtimes.go`](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/pkg/agent/containerd/runtimes.go); [`manifests/runtimes.yaml`](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/manifests/runtimes.yaml) | Verified by source |
| D3 | D1 and D2 together make HAMi work on K3s containerd 2.3.7 with a host-installed driver and toolkit | Each half is sourced; the combination has not run. This is the first fallback trigger in the design | Inferred |
| D4 | HAMi 2.11.0 with an r580 driver | HAMi states no driver version: "a driver compatible with the GPU model and the workload's CUDA version". The changelog mentions fixes for "driver 570+" ([CHANGELOG.md](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/CHANGELOG.md)), nothing about 580 | Unknown |
| D5 | HAMi 2.11.0 with NVIDIA Container Toolkit v1.20.2 | HAMi requires the toolkit but states no version | Unknown |
| D6 | HAMi-core (the in-container limiter, submodule commit `17212525`) intercepts the CUDA calls vLLM/PyTorch use to allocate and query memory, including `cuMemAlloc_v2`, `cuMemGetInfo_v2` and the VMM calls (`cuMemCreate`, `cuMemMap`) | [HAMi-core at 17212525](https://github.com/Project-HAMi/HAMi-core/tree/17212525d27ac156955ab940c5d51df33d9e0d09/src/cuda) | Verified by source |
| D7 | HAMi-core works against the CUDA 13.0 user space inside the vLLM image | HAMi-core documents no CUDA 13 support; its README example shows driver 550 / CUDA 12.4 | Unknown |
| D8 | Our vLLM manifest uses HAMi's default resource names: `nvidia.com/gpu` (count) and `nvidia.com/gpumem` (MiB) | [chart values.yaml](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/charts/hami/values.yaml) | Verified by source |
| D9 | The scheduler image HAMi needs for this cluster, `registry.k8s.io/kube-scheduler:v1.37.2`, exists | virtual test `image` | Verified by dry-run |
| D10 | HAMi leaves pods without GPU resources alone (its webhook only acts when a HAMi resource is requested), and its device plugin runs only on nodes labelled `gpu=on` | [`pkg/scheduler/webhook.go`](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/pkg/scheduler/webhook.go); `devicePlugin.nvidiaNodeSelector` in [values.yaml](https://github.com/Project-HAMi/HAMi/blob/v2.11.0/charts/hami/values.yaml) | Verified by source |
| D11 | HAMi and Kata coexist in one cluster: different nodes (GPU VM versus bare metal) and different RuntimeClasses (`nvidia` versus `kata-qemu-runtime-rs`) | D10 plus the Kata `nodeSelector` and the rendered RuntimeClass names (virtual test output). No source describes the two together | Inferred |

## E. Kata Containers versus kernel/KVM, containerd, K3s and OpenSandbox

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| E1 | Kata needs bare metal or nested virtualization, with Intel VT-x or AMD SVM | [install/README.md](https://github.com/kata-containers/kata-containers/blob/4.4.0/docs/install/README.md); [README hardware requirements](https://github.com/kata-containers/kata-containers/blob/4.4.0/README.md) | Verified by source |
| E2 | A Vultr Bare Metal server exposes VT-x and `/dev/kvm` to the host OS | Vultr describes Bare Metal as "no virtualization layer" ([docs](https://docs.vultr.com/products/compute/bare-metal)); not checked on a server | Inferred |
| E3 | A Vultr Cloud GPU instance (a VM) offers nested virtualization | No Vultr statement found | Unknown |
| E4 | `kata-deploy` supports K3s (`k8sDistribution: k3s`), and upstream CI runs it on K3s with the `qemu-runtime-rs` shim, which is the chart default since 4.0 | [chart values.yaml](https://github.com/kata-containers/kata-containers/blob/4.4.0/tools/packaging/kata-deploy/helm-chart/kata-deploy/values.yaml); [helm-configuration.md](https://github.com/kata-containers/kata-containers/blob/4.4.0/docs/helm-configuration.md); [run-kata-deploy-tests.yaml](https://github.com/kata-containers/kata-containers/blob/4.4.0/.github/workflows/run-kata-deploy-tests.yaml) | Verified by source |
| E5 | E4 holds for K3s **v1.37.2+k3s1** in particular | Upstream CI installs whatever `get.k3s.io` serves, unpinned. K3s with containerd 2.x reads drop-ins from `config-v3.toml.d` ([templates.go](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/pkg/agent/templates/templates.go)); kata-deploy says it auto-detects the K3s layout | Inferred |
| E6 | The Kata guest kernel is v6.18.62 and ships with Kata; the host only needs KVM | [versions.yaml](https://github.com/kata-containers/kata-containers/blob/4.4.0/versions.yaml) (`assets.kernel`) | Verified by source |
| E7 | Ubuntu 24.04's stock kernel on the bare-metal node is sufficient as a Kata host | Kata states no minimum host kernel beyond KVM | Inferred |
| E8 | OpenSandbox puts sandbox pods on Kata through `[secure_runtime] type = "kata"` and `k8s_runtime_class = <RuntimeClass name>` | [secure-container.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/secure-container.md); [`config.py`](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/server/opensandbox_server/config.py) | Verified by source |
| E9 | That works with `kata-qemu-runtime-rs`. OpenSandbox's examples use `kata-qemu` (Go runtime); the setting is a free-form RuntimeClass name | Reasoning from E8 and E4 | Inferred |
| E10 | OpenSandbox's in-pod pieces (execd, the `dns+nft` egress sidecar) work inside a Kata guest | No source | Unknown |
| E11 | Experiment 2's `kata_shim_pod_overhead_*` metrics exist with the Rust runtime. They were verified in the Go shim's source; the Rust runtime has a `kata_shim` metrics namespace but no `pod_overhead` metric was found in it | [Go shim_metrics.go](https://github.com/kata-containers/kata-containers/blob/4.4.0/src/runtime/pkg/containerd-shim-v2/shim_metrics.go); [Rust shim_metrics.rs](https://github.com/kata-containers/kata-containers/blob/4.4.0/src/runtime-rs/crates/runtimes/src/shim_metrics.rs) | Unknown |

## F. OpenSandbox server, SDK and MCP server

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| F1 | Server, SDKs, MCP server, charts and images ship together at 1.2.1: `opensandbox-server==1.2.1`, `opensandbox==1.2.1`, `opensandbox-mcp==1.2.1`, images `docker.io/opensandbox/*:release-1.2.1` | [Release BOM 1.2.1.yaml](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/releases/1.2.1.yaml); [release notes](https://github.com/opensandbox-group/OpenSandbox/releases/tag/release-1.2.1); `opensandbox-mcp` 1.2.1 is on PyPI | Verified by source |
| F2 | The five OpenSandbox images we reference exist on Docker Hub | virtual test `image` | Verified by dry-run |
| F3 | The charts are not published to a chart repository; they are installed from the repository at the release tag | BOM comment: "Charts ship in-repo at the release tag"; [manifests/README.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/manifests/README.md) | Verified by source |
| F4 | The MCP server speaks stdio (default) or Streamable HTTP, and DeepSeek Harness 0.2.2-rc.2 can use either | [MCP README](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/sdks/mcp/sandbox/python/README.md); [DSH mcp-memory.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/mcp-memory.md) | Verified by source |
| F5 | DeepSeek Harness driving OpenSandbox through that MCP server works end to end | Neither project documents the other. Since 2026-11-27 Agentgateway sits between them; the gateway-to-server half was probed (N8), the harness half was not (N16) | Inferred |
| F6 | Reaching sandboxes through the lifecycle server (`--use-server-proxy`) over a `kubectl port-forward` works. Upstream moved this data path to maintenance mode in 1.2.1 and recommends the ingress gateway | [release notes](https://github.com/opensandbox-group/OpenSandbox/releases/tag/release-1.2.1), "Server" | Inferred |
| F7 | Every namespace a profile uses is created before it is used, and no chart renders a namespace that an earlier step created. A `namespaces` step is first in every profile, and the OpenSandbox chart is told not to create `opensandbox-system`. The namespace OpenSandbox uses only at runtime (`opensandbox`) is declared in the profile step, because no rendered manifest names it | virtual test `namespace`, all four profiles. Before the fix the same check failed in the Cloud profiles for `monitoring`, `agentgateway-system`, `inference`, `powercontext` and `kagent`, and, with the namespaces created but the chart value unset, with "chart renders Namespace 'opensandbox-system'". It does not see Secrets created at deploy time, and it cannot discover a runtime namespace that is not declared | Verified by dry-run |

## G. PowerContext, seekdb/OceanBase and the DeepSeek Harness plugin

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| G1 | PowerContext 1.6.0 embedded seekdb needs `pylibseekdb>=1.4.0.post2,<2`; 1.4.1.post2 is published | [pyproject.toml](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/pyproject.toml); [database-migrations.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/operate/database-migrations.md); PyPI | Verified by source |
| G2 | `pylibseekdb` 1.4.1.post2 is the embedded build of seekdb `v1.4.1` | Same version number; no document states the mapping | Inferred |
| G3 | The upstream Helm chart (0.1.0) cannot be used with embedded seekdb: it supports external OceanBase only and assumes no public image | [chart README](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/deploy/helm/powercontext/README.md) | Verified by source |
| G4 | Embedded seekdb supports only the single-process `all` role, so one replica | [configuration.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/operate/configuration.md) | Verified by source |
| G5 | There is no published PowerContext 1.6.0 container image, and the upstream Dockerfile does not install the `seekdb` extra | Docker Hub `oceanbase/powercontext` and `oceanbase/powercontext-server` return no tags (2026-11-26); [Dockerfile](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docker/Dockerfile) installs `cli`, `server`, `tracing-otlp` | Verified by source |
| G6 | An image built from that Dockerfile with the `seekdb` extra added runs embedded seekdb in a container on the bare-metal node | Upstream documents embedded seekdb for Linux hosts, not for its container image | Unknown |
| G7 | PowerContext 1.6.0 with OceanBase `v4.6.0_CE_BP1` (the alternative database). The docs mention behaviour on "OceanBase 4.6 or newer" and on CE 4.4.2.1 but state no supported range; Docker Hub `oceanbase/oceanbase-ce` has no 4.6 tag yet | [configuration.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/operate/configuration.md). Not used by any profile | Unknown |
| G8 | The PowerContext DeepSeek Harness plugin was accepted against DSH `0.2.2-rc.1`, and upstream says not to infer support for other DSH releases. The harness pin is now `0.2.2-rc.2` through the SDK, so this acceptance does not cover it (row L17) | [dsh.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/integrations/dsh.md) | Verified by source |
| G9 | The plugin (`powercontext-dsh`) at the 1.6.0 version is installable. It is not on npm (registry lookup returned nothing on 2026-11-26); the documented alternative is `powercontext setup dsh --source <checkout>` | [dsh.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/integrations/dsh.md); whether that path works at this tag was not tried | Inferred |
| G10 | DeepSeek Harness 0.2.2-rc.2 can use a custom OpenAI-compatible endpoint (`api: openai-completions`, `baseURL`) | [providers.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/providers.md) | Verified by source |
| G11 | DeepSeek Harness tool calling works against Qwen3-4B served by vLLM through Agentgateway | No source covers this chain | Inferred |
| G12 | PowerContext exposes Prometheus metrics at `/metrics`; in `enforced` access mode the scrape must authenticate | [observability.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/operate/observability.md) | Verified by source |
| G13 | Which generation and embedding models PowerContext should use in this lab. Vector search needs an embedding model, and the stack has none | [chart README](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/deploy/helm/powercontext/README.md), "Secrets and configuration" | Unknown |

## H. kagent (full profile only)

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| H1 | kagent's default model provider is OpenAI, and a `ModelConfig` (`api.kagent.dev/v1alpha3`) can point it at another OpenAI-compatible base URL (`openAI.baseUrl`) | Published chart 1.0.1 `values.yaml` and `templates/modelconfig.yaml`; CRD schema in `kagent-crds` 1.0.1 | Verified by source |
| H2 | Our kagent values (provider pointed at the in-cluster gateway) render, and the `ModelConfig` validates against the 1.0.1 CRD | virtual test `render`, `schema`, `crd-versions` for step `kagent` | Verified by dry-run |
| H3 | kagent 1.0.1 needs an external PostgreSQL: the read/write connection-string Secret is "Required" | Published chart 1.0.1 `values.yaml`, `database.postgres` | Verified by source |
| H4 | kagent's agents work acceptably with Qwen3-4B as the model | No source | Unknown |

## I. Monitoring

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| I1 | `kube-prometheus-stack` 93.11.1 ships Prometheus `v3.16.0-distroless` and Grafana `13.3.2` (grafana chart 14.6.1), the versions pinned | Published chart 93.11.1 (`values.yaml`, `charts/grafana/Chart.yaml`) | Verified by source |
| I2 | Every `ServiceMonitor`/`PodMonitor` in the stack (Agentgateway chart, llm-d chart, our vLLM, PowerContext, HAMi and kata-monitor manifests) uses `monitoring.coreos.com/v1`, is served by the operator CRDs of that chart, validates, and is applied after the CRDs exist | virtual test `crd-versions`, `schema` for steps `agentgateway`, `llm-d`, `vllm`, `powercontext`, `scrape-bootstrap` | Verified by dry-run |
| I3 | All monitoring images exist at the tags the chart renders | virtual test `image` | Verified by dry-run |
| I4 | OpenSandbox metrics reach Prometheus. It exports OTLP, not a scrape endpoint; no collector is planned yet. Jaeger, added for traces, is configured with a traces pipeline only and does not change this | [telemetry.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/telemetry.md) | Unknown |

## J. Infrastructure

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| J1 | Vultr lists a Cloud GPU plan with one L40S 48 GB: `vcg-l40s-16c-180g-48vram` (16 vCPU, 180 GB RAM, 1200 GB disk) | Vultr public API `GET /v2/plans`, read 2026-11-26 | Verified by source |
| J2 | That plan can be deployed today. On 2026-11-26 the public API listed it in **no** region (`locations: []`, and absent from every `/v2/regions/{id}/availability`) | Same API, anonymous. Account-specific availability may differ | Unknown |
| J3 | Vultr Cloud GPU and Bare Metal instances can both attach to a VPC network | [Cloud GPU docs](https://docs.vultr.com/products/compute/cloud-gpu); [Bare Metal docs](https://docs.vultr.com/products/compute/bare-metal) | Verified by source |
| J4 | A bare-metal server and a Cloud GPU VM in the same region can reach each other over one VPC, well enough for a K3s server/agent pair | Follows from J3; not stated for this pairing | Inferred |
| J5 | Terraform provider `vultr` v2.33.2 works with Terraform v1.17.2 | Provider README: "Terraform 0.12.x+" ([README](https://github.com/vultr/terraform-provider-vultr/blob/v2.33.2/README.md)) | Verified by source |

## K. Local option: the Mac Mini

Host: Mac Mini, Apple M4, 10 cores, 16 GB RAM, macOS 27.2. "Local probe" rows were executed
there on 2026-11-27 in a throwaway Lima VM and with a native model server, all from
temporary directories, and torn down afterwards
([`deployment-options.md`](deployment-options.md), section 9). They are arm64 under nested
virtualization: they support, but do not settle, the corresponding rows for the Vultr
target (A11, B11, E5, E9, E10, E11, F6), whose statuses are left as they were.

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| K1 | A container on this Mac has no access to the Apple GPU (Metal); a native process does | Linux guests of OrbStack 2.2.5 and Lima v2.3.0 (`aarch64`) expose no GPU device (`/dev/dri` absent); natively, `llama-server --list-devices` prints `MTL0: Apple M4` | Verified by local probe |
| K2 | The host supports nested virtualization | `VZGenericPlatformConfiguration.isNestedVirtualizationSupported` evaluated with `swift`: `true`; `sysctl kern.hv_support`: 1 | Verified by local probe |
| K3 | The OrbStack 2.2.5 VM does not expose KVM, and has no setting for it | In a privileged container: no `/dev/kvm`; guest kernel log `kvm [1]: HYP mode not available`; `orbctl config show` lists no virtualization key | Verified by local probe |
| K4 | A Lima v2.3.0 VM with `vmType: vz` and `nestedVirtualization: true` exposes KVM | `/dev/kvm` present (`crw-rw---- root kvm 10, 232`); guest kernel log `kvm [1]: Hyp nVHE mode initialized successfully` | Verified by local probe |
| K5 | K3s `v1.37.2+k3s1` runs as a single arm64 node in that VM | Node `Ready`; `containerd://2.3.7-k3s1`; Ubuntu 26.04.1, kernel `7.0.0-38-generic` | Verified by local probe |
| K6 | `kata-deploy` 4.4.0 installs on that node with this repository's values and creates RuntimeClass `kata-qemu-runtime-rs` | `helm install` completed; install Job `Complete`; RuntimeClass present. The chart lists `arm64` for the `qemu-runtime-rs` shim ([values.yaml](https://github.com/kata-containers/kata-containers/blob/4.4.0/tools/packaging/kata-deploy/helm-chart/kata-deploy/values.yaml)) | Verified by local probe |
| K7 | With the chart's default Kata configuration a Kata pod does not start there | First failure: QEMU exits with `Property 'host-arm-cpu.pmu' not found` (Kata passes `-cpu host,pmu=off`). After removing that: `failed to connect to Vsock ... ETIMEDOUT`; the same guest image booted by hand accepts the agent connection after 7.1 s, the default `reconnect_timeout_ms` is 3000 | Verified by local probe |
| K8 | With `cpu_features = ""` and `reconnect_timeout_ms = 60000`, set through the chart value `shims.qemu-runtime-rs.dropIn`, a Kata pod runs and is a VM with its own kernel | The chart wrote `config.d/50-user-overrides.toml`; pod `Running`; `uname -r` inside: `6.18.62`; on the node: `7.0.0-38-generic`; `/dev/kvm` absent inside the pod | Verified by local probe |
| K9 | Kata cold start there is about 20 s from pod creation to `Ready`; runc is under 1 s | Three Kata pods: 20.2, 19.6, 19.9 s; one runc pod: 0.6 s; image already on the node. Three samples, nested virtualization: not a benchmark | Verified by local probe |
| K10 | OpenSandbox 1.2.1 works on Kubernetes v1.37.2 with the Kata RuntimeClass: create, execute, delete | Create through the API returned `Running`; pod `runtimeClassName: kata-qemu-runtime-rs` with init container `execd-installer`; `uname -r` through the server proxy returned `6.18.62`, exit code 0; delete returned 204 and the pod and `BatchSandbox` were gone. One sandbox, then two at once. The egress sidecar was not exercised | Verified by local probe |
| K11 | The OpenSandbox 1.2.1 chart creates `opensandbox-system` and `opensandbox-dataplane` but not `opensandbox`, the namespace our values tell the server to use; and it cannot adopt a pre-created `opensandbox-system` unless `base.fastSandbox.namespaces.createSystem` is `false` | Create failed with `namespaces "opensandbox" not found` until the namespace existed; `helm install` into a pre-created namespace failed with "cannot be imported into the current release"; [base values.yaml](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/manifests/charts/base/values.yaml). Fixed in all four profiles afterwards (row F7) | Verified by local probe |
| K12 | Agentgateway v1.7.0 routes model traffic to a server outside the cluster through an `AgentgatewayModel` with `baseURL` | `AgentgatewayModel` `Accepted`; a chat completion sent to the Gateway's ClusterIP was answered by `llama-server` on the Mac (`system_fingerprint: b12774-...`), which listened on `127.0.0.1` and was reached as `host.lima.internal`; field documented in [agentgateway_model_types.go](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_model_types.go) | Verified by local probe |
| K13 | The llm-d EPP v1.0.0 works behind Agentgateway v1.7.0, with `llm-d-inference-sim` v1.2.0 pods as the pool | `HTTPRoute` `Accepted` and `ResolvedRefs`; 26 chat completions returned 200; `llm_d_epp_scheduler_attempts_total` showed 13 for each of the two endpoints; each simulator's `vllm:request_success_total` showed 13 | Verified by local probe |
| K14 | The simulator exports every vLLM metric the EPP reads (row C3) | [docs/metrics.md](https://github.com/llm-d/llm-d-inference-sim/blob/v1.2.0/docs/metrics.md) at v1.2.0 lists `vllm:num_requests_waiting`, `vllm:num_requests_running`, `vllm:kv_cache_usage_perc`, `vllm:lora_requests_info`, `vllm:cache_config_info` | Verified by source |
| K15 | The simulator's output is synthetic, and without a vLLM render service its tokenizer is approximate, which upstream says breaks prefix-cache-aware routing fidelity | [README.md](https://github.com/llm-d/llm-d-inference-sim/blob/v1.2.0/README.md); [docs/tokenization.md](https://github.com/llm-d/llm-d-inference-sim/blob/v1.2.0/docs/tokenization.md) | Verified by source |
| K16 | llama.cpp v1.1.0 (build b12774) serves Qwen3-4B `Q4_K_M` on this Mac through an OpenAI-compatible API and returns a well-formed tool call | Release `nightly-tag.txt` of v1.1.0 names b12774; with `--jinja` and two tool definitions, "make everyone fly" returned `finish_reason: tool_calls` and `edit_image({"image_id": "img_42", "prompt": "make everyone fly"})`. One request | Verified by local probe |
| K17 | That server used 3.42 GiB of resident memory with an 8192-token context in two slots, and generated at 28.9 tokens/s (prompt 238 tokens/s) | `ps` RSS; server timings for one request of 275 prompt and 36 completion tokens, 2.4 s wall time. One request while the machine was under memory pressure: not a benchmark | Verified by local probe |
| K18 | Every image the `local` profile renders or lists is published for `linux/arm64` | virtual test `image-arch` for profile `local` (all PASS except the PowerContext image, which is built on the node) | Verified by dry-run |
| K19 | The `local` profile renders and validates: its values overlays, the two-gateway manifest with `AgentgatewayModel` objects, the simulator Deployment and the llm-d chart pointed at them | virtual test `render`, `schema`, `crd-versions` for profile `local` | Verified by dry-run |
| K20 | PowerContext 1.6.0 with embedded seekdb runs on arm64. `pylibseekdb` 1.4.1.post2 publishes `manylinux_2_28_aarch64` wheels (PyPI), which is necessary; the image was not built and the server not started | PyPI file list; no run | Unknown |
| K21 | Memory of the `local` stack without PowerContext and the demo app, in a 6 GiB VM: 2056 Mi of requests; 2.9 GiB used idle and 3.7 GiB with two Kata sandboxes | `kubectl describe node` (allocated resources) and `free -m` in the VM; each sandbox's QEMU process 0.36 GiB resident. Minutes after start, no load | Verified by local probe |
| K22 | The whole Local option fits in 16 GB: 7 GiB VM, 3.5 GiB model server, 5 GiB for macOS | Budget in `deployment-options.md` section 3, from K17, K21 and the manifests' requests. PowerContext's real use is unknown, and during the probe the Mac already had 23.7 GB of swap in use from unrelated work | Inferred |
| K23 | HAMi's `mock-device-plugin` v1.0.1 cannot stand in for a GPU: it mirrors resources from the node annotation `hami.io/node-nvidia-register`, which the real device plugin writes | [README.md](https://github.com/Project-HAMi/mock-device-plugin/blob/v1.0.1/README.md); [nvidia/device.go](https://github.com/Project-HAMi/mock-device-plugin/blob/v1.0.1/internal/pkg/api/device/nvidia/device.go); HAMi 2.11.0 chart value `mockDevicePlugin` | Verified by source |
| K24 | A proxy setting on the Mac is inherited by the Lima VM and breaks API-server-to-kubelet calls until `NO_PROXY` covers the node | VM environment had `HTTPS_PROXY=http://192.168.5.2:7890`; `kubectl logs` returned `Get "https://192.168.5.15:10250/...": EOF`; `crictl logs` on the node worked | Verified by local probe |
| K25 | Under the Rust runtime, kata-monitor 4.4.0 exports `kata_shim_*` metrics but no `kata_shim_pod_overhead_*` | Scrape of kata-monitor `:8090/metrics` with two Kata sandboxes running: 62 `kata_shim` lines, none matching `pod_overhead` | Verified by local probe |
| K26 | Colima, k3d and kind would give the same KVM answer as the VM underneath them | Colima wraps Lima; k3d and kind run nodes as containers in the Docker VM. Not probed | Inferred |
| K27 | Ollama is a workable alternative runtime: Agentgateway v1.7.0 has an `Ollama` model provider | `ModelProviderOllama` in [agentgateway_model_types.go](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_model_types.go). Ollama was not installed or run | Verified by source |
| K28 | whisper.cpp v1.9.6's server can sit behind Agentgateway as an OpenAI-style transcription backend. Its request path is configurable (`--inference-path`); whether its response matches the OpenAI format was not checked | [examples/server/README.md](https://github.com/ggml-org/whisper.cpp/blob/v1.9.6/examples/server/README.md) | Unknown |

## L. The demo workload: images, speech, harness placement

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| L1 | Agentgateway v1.7.0 treats `/v1/images/edits`, `/v1/images/generations` and `/v1/audio/transcriptions` as model routes | Route table in [model_router.rs](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/llm/model_router.rs) | Verified by source |
| L2 | Agentgateway v1.7.0 has local rate limits and prompt guards (regex, webhook, provider moderation) as policy fields | `LocalRateLimit` in [agentgateway_policy_types.go](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_policy_types.go); `AIPromptGuard`, `PromptguardRequest` in [ai_policy.go](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/ai_policy.go). Rate-limit policies are now written and were probed (rows N17, N18); no prompt guard has been written | Verified by source |
| L3 | vLLM v0.31.0 serves Whisper models for transcription | "Transcription" table in [supported_models.md](https://github.com/vllm-project/vllm/blob/v0.31.0/docs/models/supported_models.md): `WhisperForConditionalGeneration`, `openai/whisper-large-v3-turbo` | Verified by source |
| L4 | llm-d v1.0.0 documents image-to-image serving on vLLM-Omni behind its router, answering `/v1/images/edits`, with image `docker.io/vllm/vllm-omni:v0.30.0`. The guide is marked "community" and its NVIDIA recipe serves Qwen-Image-Edit-2511 with an H100 80 GB as reference | [guides/omni-serving/README.md](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/omni-serving/README.md); [kustomization](https://github.com/llm-d/llm-d/blob/v1.0.0/guides/recipes/modelserver/components/images/gpu-vllm-omni/release/kustomization.yaml); virtual test `source: llm-d-guide-vllm-omni-image` | Verified by source |
| L5 | vLLM-Omni v0.30.0 supports FLUX.2 [klein] 4B on NVIDIA GPUs, with image input, and has an image edit API | `Flux2KleinPipeline` row in [supported_models.md](https://github.com/vllm-project/vllm-omni/blob/v0.30.0/docs/models/supported_models.md); `support_image_input = True` in [pipeline_flux2_klein.py](https://github.com/vllm-project/vllm-omni/blob/v0.30.0/vllm_omni/diffusion/models/flux2_klein/pipeline_flux2_klein.py); [image_edit_api.md](https://github.com/vllm-project/vllm-omni/blob/v0.30.0/docs/serving/image_edit_api.md) | Verified by source |
| L6 | FLUX.2 [klein] 4B is Apache-2.0, not gated, does generation and editing, is distilled to 4 steps, and its card states about 13 GB of VRAM | [Model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) at revision `e7b7dc27`; Hugging Face API (`license: apache-2.0`, `gated: false`) | Verified by source |
| L7 | Its weights are 14.9 GiB: transformer 7.22, text encoder 7.50, VAE 0.16 | File sizes from the Hugging Face API at that revision | Verified by source |
| L8 | Kept entirely on the GPU it needs more than the card's 13 GB; a quota of 16 to 18 GiB is assumed | L7 exceeds 13 GB, and the card's example enables CPU offload. Working memory for a 1024 x 1024 edit is not known | Inferred |
| L9 | vLLM-Omni v0.30.0 with FLUX.2 [klein] runs under a HAMi memory quota | No source. Same kind of gap as D7 | Unknown |
| L10 | The decided Cloud GPU budget (owner, 2026-11-27) fits one L40S: two LLM replicas at 11 GiB, the image model at 18 GiB and Whisper at 3 GiB | 43 GiB against 44.7 GiB if the card's "48 GB" is decimal. From L8, L23 and the weights and KV-cache arithmetic of `design.md` section 6; nothing measured | Inferred |
| L11 | Qwen-Image-Edit-2511 is Apache-2.0 and not gated, with a 53.8 GiB repository | Hugging Face API | Verified by source |
| L12 | The images `docker.io/vllm/vllm-omni:v0.30.0` and `ghcr.io/llm-d/llm-d-inference-sim:v1.2.0` exist | virtual test `image` | Verified by dry-run |
| L13 | Whisper `large-v3-turbo` is MIT-licensed with 1.51 GiB of weights | Hugging Face API at revision `41f01f3f` | Verified by source |
| L14 | How long a FLUX.2 [klein] 4B edit takes on an L40S, alone or beside the LLM replicas | No source for this GPU; the card's "sub-second" names no hardware | Unknown |
| L15 | Prices and latencies of the external image-editing API candidates | Only third-party comparison pages were read; no provider price list was checked, no account created, no call made | Unknown |
| L16 | DeepSeek Harness 0.2.2-rc.2 has a headless mode and an SDK mode over stdio JSON-RPC, and a Python SDK that bundles the runtime for Linux x64 and arm64 | [cli-help.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/cli-help.md) (`dsh headless`, `dsh --profile sdk`); [python-sdk.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/python-sdk.md) | Verified by source |
| L17 | The harness SDK `0.2.2rc2`, the pinned release, works for this use with the PowerContext plugin. The plugin's acceptance (row G8) was against the CLI `0.2.2-rc.1` only, and the SDK's minimal profile omits parts of the base profile | PyPI `deepseek-harness-sdk`; G8; [python-sdk.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/python-sdk.md). Never run | Unknown |
| L18 | The harness loop with Qwen3-4B plans this task reliably: the right tools (three since the three-act design, two before), in order, with usable prompts | One correct single tool call was seen (K16). No run of the loop | Unknown |
| L19 | PowerContext 1.6.0 has an HTTP API for scopes, sources, artifacts and prepared context | [http-api.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/develop/http-api.md); [interfaces.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/develop/interfaces.md) (`POST /v1/context/prepare`) | Verified by source |
| L20 | How the CNCF keynote photo demo the owner first referred to was built | No public description found (searched 2026-11-27). The design follows the owner's description. The owner's later reference, the KubeCon NA 2026 closing keynote, does have one: rows N48 and N49 | Unknown |
| L21 | Recording audio in a web page (`getUserMedia`) works only in a secure context (HTTPS) | [MDN, MediaDevices.getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia) | Verified by source |
| L22 | A Cloudflare Quick Tunnel needs no account, gives an HTTPS URL, is limited to 200 in-flight requests and does not support Server-Sent Events | [Cloudflare docs, Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) (read through a search result, 2026-11-27). Not tried | Verified by source |
| L23 | Whisper `large-v3-turbo` on vLLM fits a 3 GiB HAMi quota | 1.51 GiB of weights (L13) plus an assumed margin; how vLLM sizes memory for an encoder-decoder model under `--gpu-memory-utilization` was not checked | Inferred |
| L24 | FLUX.2 [klein] 9B and FLUX.1 Kontext [dev] are gated and under non-commercial licences | Hugging Face API: `flux-non-commercial-license`, `flux-1-dev-non-commercial-license`, `gated: auto` | Verified by source |
| L25 | The harness SDK's minimal profile uploads session-log events to DeepSeek by default and can be told not to | [python-sdk.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/python-sdk.md): "set `session-log-deepseek.enabled: false`" | Verified by source |
| L26 | vLLM v0.31.0 refuses to start when the KV cache cannot hold one request of `--max-model-len` tokens | `check_enough_kv_cache_memory` in [`vllm/v1/core/kv_cache_utils.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/v1/core/kv_cache_utils.py): "Raises: ValueError: If there is not enough memory available for the KV cache" | Verified by source |
| L27 | Inside an 11 GiB quota a Qwen3-4B replica has about 0.4 to 1.4 GiB of KV cache, against 1.13 GiB for one 8192-token context; so with L26 it may not start at `--max-model-len=8192` | 0.90 x 11 GiB, minus 7.5 GiB of weights, minus the 1 to 2 GiB `design.md` assumes for CUDA context and activations. The assumed overhead decides the outcome and was never measured | Inferred |
| L28 | The `vllm-openai:v0.31.0` image contains the audio dependencies Whisper serving needs | The Dockerfile at v0.31.0 was searched for an audio extra and none was found; what the published image contains was not inspected | Unknown |
| L29 | The Cloud profiles render with the decided quotas: `nvidia.com/gpumem` 11264 x 2, 18432 and 3072 MiB, with exact-path routes for `/v1/images/edits` and `/v1/audio/transcriptions` on the Gateway | virtual test `schema`, `crd-versions`, `namespace` for steps `vllm`, `image-model`, `speech` in `minimal` and `full`. A rendered quota says nothing about whether the workload fits in it | Verified by dry-run |
| L30 | `deepseek-harness-sdk` `0.2.2rc2` exists, requires `deepseek-harness-runtime-bin==0.2.2rc2`, and that runtime is published for `manylinux_2_28` x86_64 and aarch64 (and macOS, Windows). No SDK release `0.2.2rc1` exists: PyPI lists `0.2.1rc2`, then `0.2.2rc2` | PyPI JSON metadata of both packages, read 2026-11-27 | Verified by source |
| L31 | The runtime `0.2.2rc2` is the build of the upstream tag `dsh-v0.2.2-rc.2` | The tag exists and the version numbers match; no document states the mapping | Inferred |
| L32 | Startup time and resident memory of the harness SDK runtime, alone and with several concurrent sessions | The runtime wheel is about 95 MiB; nothing else is known | Unknown |
| L33 | The harness SDK's minimal profile can be run without its local execution tool. Upstream: the profile contains "local execution", "pins `danger-full-access`, so the platform-selected persistent shell can modify any path visible to the runtime; use a disposable checkout or container" | [python-sdk.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/python-sdk.md). Whether a profile patch can remove it was not looked up | Unknown |
| L34 | What rows F4, G10, L16, L25 and L33 cite from the harness documentation also holds at the pinned tag `dsh-v0.2.2-rc.2`. Those rows were first read at `dsh-v0.2.2-rc.1` | Re-read on 2026-11-27 at `dsh-v0.2.2-rc.2`: `cli-help.md` is identical; `providers.md` still documents `openai-completions` and `baseURL`; `mcp-memory.md` still documents stdio and Streamable HTTP; `python-sdk.md` still states Linux x64 and arm64, the minimal profile's local execution with `danger-full-access`, and `session-log-deepseek.enabled: false`. The links in those rows now point at this tag | Verified by source |

## M. Sandbox runtime and sandbox manager options

Background for [`sandbox-options.md`](sandbox-options.md). Since the owner's decisions of
2026-11-27 gVisor is the default sandbox runtime, so rows M8, M11 and M12 now concern the
default path. "Local probe" rows in this
section were executed on 2026-11-27 on the same Mac Mini, in a throwaway **OrbStack
machine** (Ubuntu 24.04, arm64, OrbStack's kernel `7.2.12-orbstack`, no `/dev/kvm`) with
K3s `v1.37.2+k3s1`, which was deleted afterwards. The same limits apply as in section K.

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| M1 | OpenSandbox 1.2.1 supports four sandbox runtime settings, chosen per server in its config file: none (runc), `gvisor`, `kata`, `firecracker` | [secure-container.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/secure-container.md), "Supported Runtime Types" and "Key Design Principle" | Verified by source |
| M2 | Upstream's own overhead figures: gVisor about 10 to 50 ms start and about 50 MB; Kata with QEMU about 500 ms and 20 to 50 MB. These are OpenSandbox's numbers, not measurements of this lab | [secure-container.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/secure-container.md), overview table | Verified by source |
| M3 | gVisor `release-20261123.1` runs pods on K3s `v1.37.2+k3s1` on arm64 without KVM, in an OrbStack machine. Needed on the node: `runsc`, `containerd-shim-runsc-v1`, the release's `gvisor-bin` directory beside them, the containerd drop-in in `components/gvisor/node/`, and a `RuntimeClass` with handler `runsc` | Pod `Running` with `runtimeClassName: gvisor`; inside it `uname -r` printed `4.19.0-gvisor` and `dmesg` began "Starting gVisor..."; the node's kernel is `7.2.12-orbstack`. Without `gvisor-bin` the pod failed with `sidecar "gvisor_sentry" not usable: stat /usr/local/bin/gvisor-bin/gvisor_sentry` | Verified by local probe |
| M4 | A gVisor pod is Ready about 1 s after creation there, the same as a runc pod, and costs about 60 MiB of runtime processes | Three gVisor pods: 0.9, 0.9, 1.1 s; one runc pod: 1.1 s; image on the node. `runsc` and `gvisor_sentry` processes for three pods: 180 MiB resident in total. Three samples: not a benchmark | Verified by local probe |
| M5 | OpenSandbox 1.2.1 works on Kubernetes v1.37.2 with gVisor: create, run a command, delete | With `runtime-gvisor.yaml`: create returned `Running`; pod `runtimeClassName: gvisor`; `uname -r` through the server proxy returned `4.19.0-gvisor`, exit code 0; delete returned 204 and nothing was left. The create call took 2.2 and 2.0 s with images on the node (43 s the first time, including pulls) | Verified by local probe |
| M6 | Under gVisor, OpenSandbox's egress sidecar cannot be used, and the server refuses a sandbox request that carries a network policy | [secure-container.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/secure-container.md), "Egress Sidecar Incompatible with gVisor"; in the probe such a request returned `SANDBOX::INVALID_PARAMETER: networkPolicy is not compatible with runtime 'gvisor'` | Verified by local probe |
| M7 | A Kubernetes `NetworkPolicy` in the sandbox namespace, enforced by K3s's built-in controller, closes egress for gVisor sandbox pods while the OpenSandbox server can still reach them | With `sandbox-network-policy.yaml`: `curl http://1.1.1.1` inside a sandbox failed (exit 7) and commands through the server proxy worked. Control with the policy deleted: the same request returned HTTP 301 | Verified by local probe |
| M8 | A command sent to a sandbox right after its create call reports `Running` can fail; a few seconds later it succeeds | `BACKEND_CONNECTION_FAILED: Could not connect to the backend sandbox <ip>:44772` twice when sent at once; success after a 4 s wait. Seen under gVisor; not tried under the other runtimes | Verified by local probe |
| M9 | K3s v1.37.2+k3s1 does not register a `runsc` runtime by itself, unlike `nvidia` or `crun` | No `runsc` or gVisor entry in [`runtimes.go`](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/pkg/agent/containerd/runtimes.go); the node's RuntimeClass list in the Lima probe had none | Verified by source |
| M10 | gVisor is built for x86_64 and ARM64 | [gVisor README](https://github.com/google/gvisor#readme); the release publishes `x86_64` and `aarch64` tarballs | Verified by source |
| M11 | gVisor works the same way on the cloud nodes: x86_64, Ubuntu 24.04, K3s, bare metal or a VM, without KVM | Follows from M3 and M10; the x86_64 build and that kernel were not run | Inferred |
| M12 | The demo's image-processing code (an image library with native code, reading and writing files) runs under gVisor | Only `uname`, `sleep` and `curl` were run. gVisor does not implement every system call | Unknown |
| M13 | `kubernetes-sigs/agent-sandbox` exists, is Apache-2.0, and is released: v1.0.12 on 2026-11-20, with a release about every week since October. Its API is `agents.x-k8s.io/v1beta1` | GitHub releases; release manifest `sandbox.yaml`; `kubectl api-resources` in the probe | Verified by source |
| M14 | agent-sandbox declares no maximum Kubernetes version: it requires 1.25 or later, recommends 1.29 or later, and v1.0.12 is built against `k8s.io/client-go` v0.37.1 | [README.md](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/README.md), "Requirements"; [go.mod](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/go.mod) | Verified by source |
| M15 | agent-sandbox v1.0.12 runs on K3s v1.37.2 on arm64 and creates a gVisor pod from a `Sandbox` object | Controller `Running`; a `Sandbox` with `runtimeClassName: gvisor` in its pod template was `Ready` 1.6 s after creation; `uname -r` in its pod printed `4.19.0-gvisor`; deleting the `Sandbox` removed the pod. One object; no SDK, router or extension was used | Verified by local probe |
| M16 | agent-sandbox's controller and router images at v1.0.12 are published for `linux/arm64` and `linux/amd64`; the tag `sandbox-router-go:latest` that the router's deploy manifest references does not exist | Registry manifest lookups at `registry.k8s.io` (the virtual test's own function); [deployment.yaml](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/sandbox-router/deploy/deployment.yaml) | Verified by source |
| M17 | agent-sandbox has no lifecycle server: sandboxes are Kubernetes objects (`Sandbox`; with the extensions `SandboxTemplate`, `SandboxClaim`, `SandboxWarmPool`). Commands and files go through its SDKs (Python, Go, TypeScript) to a runtime server inside the sandbox image, directly or through a `sandbox-router`. Its repository contains an MCP server that creates sandboxes from a warm pool | [README.md](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/README.md); [Python client README](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/clients/python/agentic-sandbox-client/README.md); [MCP server README](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.12/clients/integrations/mcp-server/README.md); PyPI `k8s-agent-sandbox` 1.0.12 | Verified by source |
| M18 | agent-sandbox's SDK or MCP server works as the execution path of this demo, with the DeepSeek Harness | No source; nothing beyond M15 was run | Unknown |
| M19 | gVisor at the pinned release works under K3s's containerd 2.3.7 on the cloud nodes with the same drop-in | M3 used the same K3s release on arm64 | Inferred |
| M20 | Every profile renders for each of the three sandbox runtimes; the OpenSandbox config names the selected runtime, the `RuntimeClass` it names is created by an earlier step, and the three `runtime-*.yaml` files differ only in `[secure_runtime]` | virtual test `sandbox-runtime`, `render`, `schema`, `namespace` for the 12 profile and runtime variants. It cannot see whether `runsc` is installed on a node | Verified by dry-run |
| M21 | The three runtimes isolate by different mechanisms: runc by namespaces and cgroups on the shared kernel, gVisor by a user-space kernel that intercepts system calls, Kata by a virtual machine | [secure-container.md](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/guides/secure-container.md), overview table. How much harder each makes an escape was not assessed by this lab | Verified by source |
| M22 | From a pod on K3s in an OrbStack machine, a process listening only on the Mac's `127.0.0.1` is reachable as `host.orb.internal` | Probe of 2026-11-27 in a throwaway OrbStack machine: the name resolved in a pod and `curl http://host.orb.internal:18080/` returned the body served by a listener bound to `127.0.0.1` on the Mac. K3s alone used 0.95 GiB there | Verified by local probe |
| M23 | The `local` profile as a whole works in OrbStack as it did under Lima: Agentgateway reaching the native model through `host.orb.internal`, the rest of the stack, and the memory budget under OrbStack's memory ceiling | K12, K13 and K21 were observed under Lima; in OrbStack only M3 to M8, M15 and M22 were. OrbStack's behaviour at a lowered `memory_mib` was not tried | Inferred |

## N. The three-act demo: MCP through the gateway, guardrails, tracing, the stage camera

Background for the second iteration of [`demo.md`](demo.md). "Local probe" rows in this
section were executed on 2026-11-27 on the same Mac Mini, in a third throwaway **OrbStack
machine** (Ubuntu 24.04, arm64) with K3s `v1.37.2+k3s1`: Gateway API CRDs v1.6.3,
Agentgateway v1.7.0 with this repository's values, Jaeger with this repository's values and
its `local` overlay, OpenSandbox 1.2.1 with the `runc` runtime file, and these manifests as
they are in the repository: the Gateway, `profiles/local/manifests/mcp.yaml`,
`components/demo/manifests/demo-entry.yaml`, `components/jaeger/manifests/tracing-wiring.yaml`
and the sandbox `NetworkPolicy`. Three things stood in for code that does not exist: a
40-line MCP server with two tools playing the demo application, the same server run as a
native process on the Mac playing the camera tool, and `opensandbox-mcp==1.2.1` started in
a `python:3.12-slim` pod. The machine was deleted afterwards. No model, no llm-d EPP, no
gVisor and no PowerContext were in this probe. The same limits apply as in sections K and M:
one run, arm64, not the Vultr target, no figure is a benchmark.

Source paths are in `agentgateway/agentgateway` at `v1.7.0` unless another repository is
named.

### MCP through Agentgateway

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| N1 | An MCP backend is an `AgentgatewayBackend` with `spec.mcp.targets`; a target is a static host (or a Service of the same namespace) with port, path and protocol, or a label selector over Services whose port has `appProtocol: agentgateway.dev/mcp`. An `HTTPRoute` names the backend in `backendRefs` | [`agentgateway_backend_types.go`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_backend_types.go) (`MCPBackend`, `McpTargetSelector`, `McpTarget`); [`testdata/mcp/static.yaml`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/test/e2e/testdata/mcp/static.yaml) | Verified by source |
| N2 | Towards an MCP server the Kubernetes API offers two transports, `StreamableHTTP` (default path `/mcp`) and `SSE` (default path `/sse`). There is no stdio target in it, so a stdio-only MCP server cannot sit behind the gateway | `MCPProtocol` and `McpTarget.path` in the same file | Verified by source |
| N3 | Several targets are served as one MCP endpoint. With more than one target, tool names are prefixed with the target name and `_`. `failureMode: FailOpen` skips a target that fails instead of failing the session (the default is `FailClosed`) | `PrefixMode`, `FailureMode` in the same file; `DELIMITER` in [`mcp/handler.rs`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/mcp/handler.rs) | Verified by source |
| N4 | Agentgateway authenticates with static API keys by itself: `traffic.apiKeyAuthentication`, keys in a Secret, each optionally with metadata that later policies read as `apiKey.<field>`. (JWT, basic and external authorisation exist as well; none is used) | `APIKeyAuthentication` in [`agentgateway_policy_types.go`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_policy_types.go); `apiKey` in [`schema/cel.md`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/schema/cel.md) | Verified by source |
| N5 | Authorisation per tool exists: `backend.mcp.authorization`, CEL over `mcp.tool.name` and `mcp.tool.target`. List operations are filtered item by item; a call to an item that does not pass is rejected | `BackendMCP.Authorization` in the same types file; `mcp.tool.*` in `schema/cel.md` | Verified by source |
| N6 | N1 to N5 work together with this repository's manifest. Without a key: HTTP 401 `authentication failed`. With the `agent` key: `tools/list` returned exactly `camera_capture_frame`, `sandbox_command_run`, `image_edit_image`, of the 25 tools the three servers offer. With the `operator` key: `sandbox_command_run` only. A call to a tool outside the rule: HTTP 400 with JSON-RPC error `-32602 unknown resource` | Probe, `profiles/local/manifests/mcp.yaml` as committed (the `image` target then on port 8080); both policies `Accepted` and `Attached` | Verified by local probe |
| N7 | The OpenSandbox MCP server 1.2.1 speaks stdio by default or Streamable HTTP (`--transport streamable-http`, port 8000, path `/mcp`), offers 21 tools, and is a Python package only: the repository has no Dockerfile for it and the release lists no image | [MCP README](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/sdks/mcp/sandbox/python/README.md); [`pyproject.toml`](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/sdks/mcp/sandbox/python/pyproject.toml); tree at `release-1.2.1` | Verified by source |
| N8 | `opensandbox-mcp` 1.2.1 over Streamable HTTP works behind Agentgateway v1.7.0: `sandbox_command_run` with `connect_if_missing: true`, on a sandbox created through the SDK, returned the command's output | Probe: `uname -r` returned the node's kernel, exit code 0. The sandbox ran under **runc** here, not gVisor; the SDK create call took 2.0 s with images on the node | Verified by local probe |
| N9 | A small custom MCP server outside the cluster can be a target of the same backend: a native process on the Mac, listening on `127.0.0.1`, stateless and answering with plain JSON, reached as `host.orb.internal`, with an `Authorization` header the gateway adds from a Secret | Probe: the stand-in (Python `mcp` 2.3.0) logged the gateway's requests with `auth=yes`; `camera_capture_frame` returned its JSON text. The client's own API key was not forwarded to the targets | Verified by local probe |
| N10 | With `FailOpen`, a target that is down does not take the others with it, but it can cost time. With the camera and the image target down, `tools/list` returned the sandbox tool alone and a call to the camera tool failed with JSON-RPC `-32603`. A target that refused the connection failed in about 20 ms; a target whose address accepted no connection cost **10 s on every `initialize` and `tools/list`** | Probe; span durations in the trace of that session | Verified by local probe |
| N11 | The stage-camera tool for Cloud: on a machine on stage, reached by the gateway through an outbound tunnel as a TLS target, with a 2 s connect timeout | Schema-valid (`mcp` step). Never tried. JSON-only responses are chosen because a Quick Tunnel does not carry Server-Sent Events [L22]; whether `tcp.connectTimeout` shortens the 10 s of N10 is not known | Unknown |
| N12 | Agentgateway's **egress-gateway role** in the keynote is Substrate actor egress. It needs Substrate's control API (`GetActor`, `GetActorEgressPolicy`) and is not available without agent-substrate | [`http/substrate/README.md`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/http/substrate/README.md): "Configure `substrateEgressActorResolution` on the CONNECT frontend. Its control API backend handles both `GetActor` ... and `GetActorEgressPolicy`"; the keynote post: "Egress gateway (as part of agent-substrate)" | Verified by source |
| N13 | Agentgateway could carry sandbox egress without Substrate, as an ordinary forward proxy with an allow-list | The API has a CONNECT frontend mode and a `dynamicForwardProxy` backend ([`FrontendConnect`, `DynamicForwardProxyBackend`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/controller/api/v1alpha1/agentgateway/agentgateway_backend_types.go)). Those two were not tried. What was tried later is a plain listener used as an HTTP proxy, which answers for plain HTTP and refuses `CONNECT` [O26]; an allow-list that also covers HTTPS stays open | Unknown |
| N14 | Routing MCP through the gateway leaves the sandbox `NetworkPolicy` unchanged. The MCP server sits in `opensandbox-system`, which that policy already admits; a new policy admits only the gateway's proxy pods to the MCP server, and another does the same for the demo application | Probe: from a pod in another namespace, connections to the MCP server and to the application stand-in failed, while the same calls through the gateway worked; commands reached the sandbox | Verified by local probe |
| N15 | The pinned harness can be an MCP client of this endpoint: it connects to a Streamable HTTP URL with configured `headers` and exposes tools as `mcp__<serverName>__<tool>` | [mcp-memory.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/user/guide/mcp-memory.md) at the pinned tag. The headers are static configuration | Verified by source |
| N16 | The harness, through its SDK, calls the three tools through the gateway and Qwen3-4B picks them by their prefixed names | Never run. Adds to L17, L18 and F5 | Unknown |

### Guardrails (Act 3)

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| N17 | A local rate limit is a traffic policy: requests (or tokens) per second, minute or hour, a burst, and an optional CEL key that gives each value its own bucket. Requests over it fail with 429 | `LocalRateLimit` in `agentgateway_policy_types.go` | Verified by source |
| N18 | What a client sees when it is rejected: HTTP 429, body `rate limit exceeded`, `content-type: text/plain`, headers `x-ratelimit-limit`, `x-ratelimit-remaining`, `x-ratelimit-reset` and `retry-after` | Probe with `demo-entry.yaml` as committed (`requests: 20`, `unit: Seconds`, `burst: 20`): of 120 requests sent at once, 40 reached the application (204) and 80 were rejected; first rejection carried `x-ratelimit-limit: 40`, `retry-after: 1` | Verified by local probe |
| N19 | The gateway counts rejections in `agentgateway_requests_total`, labelled `status`, `reason`, `route` and `listener` among others | Probe, proxy `/metrics` on port 15020: `agentgateway_requests_total{...,status="429",reason="RateLimit",...,listener="public",route="demo/demo-tap",...} 80`. Labels defined in [`telemetry/metrics.rs`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/telemetry/metrics.rs) (`HTTPLabels`), reasons in `proxy/mod.rs` (`ProxyResponseReason`) | Verified by local probe |
| N20 | A rejected request that is sampled appears as a span with `http.response.status_code` 429, `reason` `RateLimit` and `error.type` `RateLimit` | Probe: two such spans in Jaeger for the 120 requests, at the 2% sampling of that route (N33) | Verified by local probe |
| N21 | K3s enforces `NetworkPolicy` with the kube-router network policy controller (v2.11.1-k3s1 in the pinned K3s). A packet a policy does not allow is rejected, and logged through NFLOG group 100 at no more than 10 a minute. It produces no Kubernetes Event and no per-policy drop counter | [K3s docs, Network Policy Controller](https://docs.k3s.io/networking/networking-services); [`go.mod`](https://github.com/k3s-io/k3s/blob/v1.37.2%2Bk3s1/go.mod) of the pinned K3s; [`netpol/pod.go`](https://github.com/k3s-io/kube-router/blob/v2.11.1-k3s1/pkg/controllers/netpol/pod.go) (`NFLOG`, `--nflog-group 100`, `--limit 10/minute`, `REJECT`); [`metrics_controller.go`](https://github.com/k3s-io/kube-router/blob/v2.11.1-k3s1/pkg/metrics/metrics_controller.go) lists only sync-time and chain-count metrics | Verified by source |
| N22 | A blocked upload attempt comes back through the gateway as an ordinary tool result that carries the failure. To a literal address: `exit_code` 7, `curl: (7) Failed to connect to 1.1.1.1 port 80 after 0 ms`. To a name: `exit_code` 28, `curl: (28) Resolving timed out after 5008 milliseconds` (DNS is closed too) | Probe: `sandbox_command_run` through the gateway, in a sandbox under the committed `NetworkPolicy`; `curl -m 5`. Under runc; the same block was seen under gVisor without the MCP path [M7] | Verified by local probe |
| N23 | The Gateway's second listener keeps the audience away from the model and tool routes: on `public` (port 8080) `/v1/models` and `/v1/chat/completions` answered 404, and on `default` (port 80) `/api/tap` answered 404 | Probe, Gateway and routes as committed. The Gateway was `Programmed` and its Service carried both ports | Verified by local probe |
| N24 | The demo application must not serve its MCP tool on the port its public routes point at. In the probe the stand-in served both on 8080, and a request to `/mcp` on the public listener reached its MCP endpoint through the catch-all route | Probe. The manifests were changed afterwards: the `image` target and the `NetworkPolicy` name a second port, 8081. That arrangement was not probed | Inferred |

### Tracing

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| N25 | Jaeger v2.23.0 receives OTLP over gRPC (4317) and HTTP (4318) itself: it is built as an OpenTelemetry Collector distribution, with receivers, processors and exporters in its configuration. One image runs everything; traces can be kept in memory, bounded by `max_traces` | [`all-in-one.yaml`](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/internal/all-in-one.yaml) at v2.23.0; chart `jaeger` 4.20.1 (`appVersion: 2.23.0`, one Deployment) | Verified by source |
| N26 | The Jaeger chart renders with this repository's values in every profile, accepts Kubernetes 1.37 (`>= 1.21-0`), and its image exists, for `linux/arm64` too | virtual test `kube-version`, `render`, `schema`, `image`, `image-arch` for step `tracing` | Verified by dry-run |
| N27 | Jaeger runs with these values on arm64 and stays small: 30 Mi with 26 traces stored, 48 Mi with the store at the `local` overlay's limit of 2000 traces (two spans each) | Probe: `kubectl top pod` after 4000 requests through the gateway; no restart. Memory depends on spans per trace and attribute size; this is one observation | Verified by local probe |
| N28 | What the big screen can query in Jaeger 2.23.0: `GET /api/v3/services`, `GET /api/v3/traces` (search; OTLP JSON) and `GET /api/traces/{id}` answered. `GET /api/services` and the search form `GET /api/traces?service=...` answered 404 | Probe, against the Service on port 16686 | Verified by local probe |
| N29 | The Tempo alternative: the single-binary chart in `grafana/helm-charts` is marked deprecated (1.24.4, Tempo 2.9.0); its successor is in a community repository (`grafana-community/helm-charts`, 3.2.1, Tempo 3.1.1). Tempo has no interface of its own; traces are read in Grafana | `helm show chart tempo` against both repositories, 2026-11-27 | Verified by source |
| N30 | llm-d v1.0.0's own tracing guide uses Jaeger (`jaegertracing/jaeger:2.15.0`), behind an OpenTelemetry Collector (contrib 0.120.0) that drops `/metrics` spans and batches | [tracing.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/operations/observability/tracing.md); [`guides/recipes/observability/tracing/`](https://github.com/llm-d/llm-d/tree/v1.0.0/guides/recipes/observability/tracing) | Verified by source |
| N31 | Using Jaeger 2.23.0 without that Collector is equivalent for the lab's purposes | Jaeger takes OTLP itself (N25) and the gateway and vLLM exported to it or are documented to export OTLP/gRPC. Nobody ran the EPP or vLLM against it | Inferred |
| N32 | Agentgateway v1.7.0 traces through a `frontend.tracing` policy: OTLP over gRPC or HTTP, sampling by CEL. It reads an incoming W3C `traceparent`, emits one server span per request and a child span per outbound call (model, MCP, ext-proc callout, plain HTTP), and writes `traceparent` into the upstream request, HTTP headers or gRPC metadata | `Tracing` in `agentgateway_policy_types.go`; [`telemetry/trc.rs`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/telemetry/trc.rs); `start_outbound_span`, `start_grpc_span` in [`proxy/httpproxy.rs`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/proxy/httpproxy.rs); `start_mcp_outbound_span` in [`mcp/upstream/mod.rs`](https://github.com/agentgateway/agentgateway/blob/v1.7.0/crates/agentgateway/src/mcp/upstream/mod.rs) | Verified by source |
| N33 | N32 holds with this repository's policy. Spans reached Jaeger through a `url:` in another namespace; a request sent with a `traceparent` was continued (its span is a child of the supplied parent); both MCP stand-ins received a `traceparent` carrying the trace id of the request; and `randomSampling: 'request.path == "/api/tap" ? 0.02 : 1.0'` kept 2 of 120 tap requests while every other request was traced | Probe, `tracing-wiring.yaml` as committed; policy `Accepted` and `Attached` | Verified by local probe |
| N34 | For a tool call, the span to read is the gateway's **server** span `tools/call`, with `gen_ai.tool.name` and `mcp.target`: it lasted as long as the tool (228 ms to 5.2 s in the probe). The child span to the target ended after about 1 ms and does not show the tool's duration | Probe: three `sandbox_command_run` traces | Verified by local probe |
| N35 | The gateway can name the replica that served one request: its log and trace fields include `inferencepool.selected_endpoint` | `telemetry/log.rs` at v1.7.0. Not seen: the probe had no `InferencePool` | Verified by source |
| N36 | The llm-d EPP v1.0.0 emits spans (`request`, `request_orchestration`, `run_scheduler_profile`, `filter_endpoints`, `scoring`, `pick_endpoints` and others) when `router.tracing.enabled` is set, exports OTLP/gRPC, and takes its parent from the `traceparent` among the request headers it is sent | Chart `llm-d-router-gateway` v1.0.0 (`router.tracing.*`, `--tracing`); [`pkg/epp/handlers/server.go`](https://github.com/llm-d/llm-d-router/blob/v1.0.0/pkg/epp/handlers/server.go) ("Re-parent the server span to the upstream trace context"); span names in [tracing.md](https://github.com/llm-d/llm-d/blob/v1.0.0/docs/operations/observability/tracing.md) | Verified by source |
| N37 | The EPP's spans land in the gateway's trace for the same request | N32 and N36 fit together. The pair was not run | Inferred |
| N38 | vLLM v0.31.0 emits a span `llm_request` per request when started with `--otlp-traces-endpoint`; the OpenTelemetry packages are among its base requirements; it takes its parent from the request's `traceparent`, on the transcription endpoint as well; the exporter defaults to gRPC | [`vllm/tracing/otel.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/tracing/otel.py); [`requirements/common.txt`](https://github.com/vllm-project/vllm/blob/v0.31.0/requirements/common.txt); [`vllm/engine/arg_utils.py`](https://github.com/vllm-project/vllm/blob/v0.31.0/vllm/engine/arg_utils.py); `speech_to_text/base/serving.py` | Verified by source |
| N39 | vLLM keeps serving when the trace endpoint is unreachable | The exporter is a batch processor in the background. Not tried | Inferred |
| N40 | vLLM-Omni v0.30.0 does **not** emit traces: `is_tracing_enabled()` returns `False`, and the image endpoints pass no trace headers on | [`vllm_omni/entrypoints/async_omni.py`](https://github.com/vllm-project/vllm-omni/blob/v0.30.0/vllm_omni/entrypoints/async_omni.py); `vllm_omni/entrypoints/openai/images/` | Verified by source |
| N41 | OpenSandbox 1.2.1 does **not** emit traces from its server, controller or `execd`: they install a no-op tracer provider, and upstream's instrumentation proposal puts distributed tracing out of scope. They export OTLP metrics only; the SDK can trace pool warm-up, nothing else | [`components/internal/telemetry/init.go`](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/components/internal/telemetry/init.go); [OSEP-0010](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/oseps/0010-opentelemetry-instrumentation.md); [SDK observability](https://github.com/opensandbox-group/OpenSandbox/blob/release-1.2.1/docs/sdks/observability.md) | Verified by source |
| N42 | PowerContext 1.6.0 emits traces with `POWERCONTEXT_SERVER_TRACING_ENABLED=true` and the `tracing-otlp` extra, which the upstream Dockerfile installs; it exports OTLP over HTTP and continues a W3C context found on an incoming HTTP request. Upstream does not claim that host integrations, such as the harness plugin, pass a context on | [observability.md](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docs/en/docs/operate/observability.md), "Tracing" and "Worker execution traces and integration coverage"; [Dockerfile](https://github.com/oceanbase/powercontext/blob/powercontext-v1.6.0/docker/Dockerfile) | Verified by source |
| N43 | PowerContext starts and traces in this lab's image when the optional ConfigMap `tracing-env` is present, and starts without it | The server has never been run here (G6, K20) | Unknown |
| N44 | The DeepSeek Harness at `dsh-v0.2.2-rc.2` neither emits trace spans nor sends `traceparent`. Its OpenTelemetry channels carry log events; the headers it can be given for a model provider or an MCP server are static | The source tree at the tag contains no `traceparent` and no tracer provider (searched); [otel.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/subsystems/otel.md); [config-catalog.md](https://github.com/deepseek-ai/deepseek-harness/blob/dsh-v0.2.2-rc.2/docs/config-catalog.md) (`headers?: Record<string, string>`) | Verified by source |
| N45 | So one audience request is **not** one trace. The trace context breaks at the harness: what the demo application calls itself stays in the request's trace; each model call and each tool call the harness makes starts a trace of its own at the gateway. The application can line them up by time, exactly only while one job runs | Follows from N32, N44 and the design of `demo.md` section 10. Nothing was run with the harness | Inferred |
| N46 | Whether the Local model server (llama.cpp v1.1.0) emits traces or continues a `traceparent` | Not looked up. The gateway's span around the call shows its duration either way | Unknown |
| N47 | Every profile renders with tracing, and the `local` profile also without: with it, every OTLP endpoint a manifest names is a Service and port the Jaeger chart renders; without it, nothing is rendered into the `tracing` namespace and no manifest names an endpoint there. Every route, policy target and in-cluster MCP target resolves to a rendered object, or to a Service declared as not built yet | virtual test `tracing` and `gateway-refs`, 13 profile variants (12 runtime variants and `local+tracing`; in `local` tracing is off by default) | Verified by dry-run |

### The stage camera, the keynote and the probe itself

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| N48 | What the reference keynote used, as far as its author says: agents on agent-substrate and kagent; Agentgateway as LLM gateway (rate limiting, model access), egress gateway "as part of agent-substrate", and MCP gateway (authentication and authorisation of tool calls with an identity provider, "for example, Keycloak"); OpenTelemetry and Jaeger showing "rate-limiting errors, the duration of each tool call, and where agents spend most of their time" | [CNCF blog, 2026-11-25](https://www.cncf.io/blog/2026/11/25/%F0%9F%9A%80-the-story-behind-drone-2-my-kubecon-cloudnativecon-north-america-2026-keynote/) | Verified by source |
| N49 | What the agents made the drone do on stage | The post does not say. A recording is listed ([YouTube](https://www.youtube.com/watch?v=Ec2Dm5de8Ys), found through a search result with the session abstract); it was not watched | Unknown |
| N50 | A camera plugged into the Mac can be read by a pod in the OrbStack machine | Not tried. The design avoids the question: the camera tool is a native process, like the model server [K1] | Unknown |
| N51 | The camera tool can capture a frame on macOS unattended. macOS asks for camera permission per application the first time | Not tried; nothing was written | Unknown |
| N52 | The Local option still fits in 16 GB with the three-act demo: 128 Mi more in requests for the OpenSandbox MCP server, and, only when tracing is switched on (it is off by default there), another 128 Mi for Jaeger and a machine ceiling of 6.75 GiB instead of 6.5 | Arithmetic in `deployment-options.md` section 3, from the manifests' requests and N27; the MCP server used 66 Mi and the gateway proxy 35 Mi in the probe. Inherits every unknown of K22 | Inferred |
| N53 | A proxy setting inherited into the K3s service environment (`HTTP_PROXY`, `HTTPS_PROXY`) stops K3s v1.37.2+k3s1 from starting in an OrbStack machine; with only `CONTAINERD_HTTP_PROXY`, `CONTAINERD_HTTPS_PROXY` and `CONTAINERD_NO_PROXY` set, it starts and pulls images through the proxy | Probe: with the first, K3s restarted in a loop with `failed waiting on CRD 'addons.k3s.cattle.io'`; after a clean install with the second, the node was Ready and system pods ran. Sharpens K24 | Verified by local probe |

## O. Observability options: agent-substrate and the fixes in place

For [`observability-options.md`](observability-options.md). Sources read at the tags named; the probe rows are from two throwaway OrbStack machines on 2026-11-27, deleted afterwards.

| ID | Claim | Evidence | Status |
| --- | --- | --- | --- |
| O1 | agent-substrate is a real upstream project. It is a runtime for sandboxed workloads that maps many "actors" onto fewer warm worker pods with snapshot, suspend and resume; in its words "a low-opinion runtime, not an agent SDK" and "framework and agent harness agnostic" | [README](https://github.com/agent-substrate/substrate/blob/v1.0.1/README.md); [architecture](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/concepts/architecture.md) | Verified by source |
| O2 | Its releases: v1.0.0 on 2026-11-05 and v1.0.1 on 2026-11-20, Apache-2.0. The README says "the project is VERY young" | [Releases](https://github.com/agent-substrate/substrate/releases); [README](https://github.com/agent-substrate/substrate/blob/v1.0.1/README.md) | Verified by source |
| O3 | Substrate contains no agent loop and no MCP gateway. It covers sandbox management, the sandbox runtime, per-actor identity, an ingress router and an egress gateway | [overview](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/get-started/overview.md); [architecture](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/concepts/architecture.md) | Verified by source |
| O4 | Its sandbox classes are gVisor and a microVM class | [sandbox-classes.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/reference/sandbox-classes.md); `sandboxconfig-gvisor.yaml` and `sandboxconfig-microvm.yaml.tmpl` in [`manifests/ate-install`](https://github.com/agent-substrate/substrate/blob/v1.0.1/manifests/ate-install) | Verified by source |
| O5 | Substrate v1.0.1 aims to support the latest stable Kubernetes release and the previous minor. Its cluster script switches on the feature gates `ClusterTrustBundle`, `ClusterTrustBundleProjection` and `PodCertificateRequest` and the API `certificates.k8s.io/v1beta1`. K3s is not documented | [README](https://github.com/agent-substrate/substrate/blob/v1.0.1/README.md), "latest stable release"; [`hack/create-kind-cluster.sh`](https://github.com/agent-substrate/substrate/blob/v1.0.1/hack/create-kind-cluster.sh) | Verified by source |
| O6 | Its images are published as `ghcr.io/agent-substrate/substrate/<image>:v1.0.1` for amd64 and arm64 | Image index of the published tags, read on 2026-11-27; the arm64 images ran [O15] | Verified by source |
| O7 | Substrate has no Helm chart. It is installed by `ate-setup`, which is run from a checkout and needs Go; releases ship only the `kubectl-ate` plugin; the manifests are Kustomize | [operator-install.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/operator-install.md); [`manifests/ate-install`](https://github.com/agent-substrate/substrate/blob/v1.0.1/manifests/ate-install); release assets | Verified by source |
| O8 | Substrate needs PostgreSQL (the bundled manifest requests 1 Gi of memory), an object store for snapshots, and its own pod-certificate controller. It does not need kagent or an external identity provider (it ships its own issuer for actor tokens) | [postgres.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/postgres.md); [`manifests/ate-install`](https://github.com/agent-substrate/substrate/blob/v1.0.1/manifests/ate-install) (`postgres`, `pod-certificate-controller.yaml`, `ate-idp-server.yaml`); [architecture](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/concepts/architecture.md) | Verified by source |
| O9 | Egress in Substrate: actor traffic leaves through an egress gateway; an `EgressPolicy` belongs to one actor and is a set of allow rules (`http`, `https` with interception, `tls_passthrough`); without one everything is denied, HTTP with `403`, a name with NXDOMAIN ("Nothing logs the denied name"); nothing applies a policy by default | [network-egress.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/network-egress.md); [egress-traffic.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/egress-traffic.md); [observability.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/observability.md) ("nothing applies one by default today") | Verified by source |
| O10 | Substrate emits OpenTelemetry traces, metrics and logs with `ate.*` attributes. Traces are head-sampled by default, 10% on the control plane and 1% at the router, parent-based, and the ratio can be overridden with `OTEL_TRACES_SAMPLER`. Upstream lists actor-level correlation as roadmap | [observability.md](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/guides/observability.md) | Verified by source |
| O11 | Substrate can run Agentgateway instead of Envoy as its router and egress dataplane (`--atenet-dataplane`); that overlay pins Agentgateway `v1.7.0` and runs it standalone from a config file. The egress config sets no tracing policy; the router config samples 1% | [`manifests/ate-install/components/agentgateway`](https://github.com/agent-substrate/substrate/blob/v1.0.1/manifests/ate-install/components/agentgateway), `agentgateway-egress`, `agentgateway-router` | Verified by source |
| O12 | kagent v1.0.1, pinned here as an optional step of the `full` profile, requires Substrate v1.0.0: its sessions run in Substrate actors. The profile does not install Substrate | [credential-injection.md](https://github.com/kagent-dev/kagent/blob/v1.0.1/docs/architecture/credential-injection.md) ("Kagent requires Substrate v1.0.0"); [configuration-and-compilation.md](https://github.com/kagent-dev/kagent/blob/v1.0.1/docs/architecture/configuration-and-compilation.md). Extends H3 | Verified by source |
| O13 | kagent v1.0.1 has a telemetry contract: spans `invoke_agent`, `chat <model>`, `execute_tool <tool>` and `a2a.request`; runtimes default to `OTEL_PROPAGATORS=tracecontext`; it documents its own blind spots. It can host its own runtimes, Codex, Claude and bring-your-own images | [telemetry.md](https://github.com/kagent-dev/kagent/blob/v1.0.1/docs/architecture/telemetry.md); [configuration-and-compilation.md](https://github.com/kagent-dev/kagent/blob/v1.0.1/docs/architecture/configuration-and-compilation.md) | Verified by source |
| O14 | A separate repository, `agent-substrate/env`, offers command execution, file operations and MCP tools on top of Substrate. It is alpha (`v0.0.10`) | [agent-substrate/env](https://github.com/agent-substrate/env), README and releases | Verified by source |
| O15 | Substrate v1.0.1 installs and runs on K3s v1.37.2+k3s1 on arm64 with the feature gates of O5, with the Agentgateway dataplane and the gVisor class | Probe, OrbStack machine: `ate-setup deploy ate-system --kind --sandbox-classes=gvisor --atenet-dataplane agentgateway` returned 0; 15 pods Running. Without `--kind` it stopped asking for a Google Cloud service account. `--kind` also installs an object store, an OpenTelemetry Collector, Jaeger and Prometheus | Verified by local probe |
| O16 | Substrate idle with one actor: about 290 Mi in use for its own 12 pods (PostgreSQL 51, object store 75, two API servers 31 each, controller 22, node agent 22, egress 15, router 13, two issuers 10 each, certificate controller 10), about 500 Mi with its telemetry stack. Memory requests: 2304 Mi (PostgreSQL 1024, one worker pod 1024 as set in the probe, node agent 128, Prometheus 128) | Probe: `kubectl top pod` and the pods' requests | Verified by local probe |
| O17 | An actor runs under gVisor on that cluster: the template snapshot was ready in about 30 s; the first request resumed the actor and returned kernel `4.19.0-gvisor` in 1.07 s; a second actor took 0.30 s to create and 0.68 s to resume. The template image must be pinned by digest | Probe: a `python:3.12-alpine` template with a small HTTP command runner, called through the router | Verified by local probe |
| O18 | An actor with no `EgressPolicy` cannot reach out: `wget http://1.1.1.1/` got `HTTP/1.1 403 Forbidden`, a name got `bad address`. The egress gateway (Agentgateway) logged the decision with `http.status=403`, `reason=Authorization`, `ate.actor.name`, `ate.atespace` and `error="actor egress policy denied: ... EgressPolicy for actor ... not found"` | Probe: commands run in the actor; the egress pod's log | Verified by local probe |
| O19 | A request sent to an actor with a `traceparent` is one trace across Substrate: 107 spans from the router (`agentgateway`), `ateapi`, `atelet`, the object-store plugin and the worker for a request that resumed the actor; 2 router spans for a warm request. The actor received a `traceparent` with the same trace id | Probe: the two traces read from the Jaeger that `--kind` installs | Verified by local probe |
| O20 | A denied egress appears as a span | Not seen and not looked for; the egress config has no tracing policy [O11] | Unknown |
| O21 | The egress gateway's `agentgateway_requests_total` is available for the denials. In the probe's Prometheus that metric was present for the router only | Not queried on the egress pod | Unknown |
| O22 | Substrate runs next to this repository's Gateway API CRDs and Agentgateway controller install | Not tried; the probe machine had only Substrate | Unknown |
| O23 | The DeepSeek Harness runs as a kagent bring-your-own runtime or inside a Substrate actor, and PowerContext's harness plugin works there | Not tried, no source found | Unknown |
| O24 | A sandbox tool for the agent on Substrate: `agent-substrate/env`, or a server of our own in the actor image reached through the MCP gateway | Not tried. The probe used a stand-in called through Substrate's router | Unknown |
| O25 | Substrate on x86_64, with more than two actors, under load, with the microVM class, with suspend, an allow rule or credential injection | Not tried | Unknown |
| O26 | Agentgateway v1.7.0 answers as an HTTP forward proxy on an ordinary `Gateway` listener: a client with `http_proxy` set got `200` for a host name an `HTTPRoute` matches and `404 route not found` for any other; an HTTPS URL got `405` on `CONNECT`. Each is logged and counted (`agentgateway_requests_total` with `reason="NotFound"`, `status="404"`; `method="CONNECT"`, `status="405"`), and the log line carries the trace id that was sent | Probe, second OrbStack machine: K3s v1.37.2+k3s1, this repository's chart and values, one listener, one route, a client pod. The plain-HTTP half of N13; its CONNECT mode and `dynamicForwardProxy` backend were not used | Verified by local probe |
| O27 | The demo app can make one request one trace without changing the harness: it opens a span per job and starts that job's harness session with a `traceparent` header for the model provider and for each MCP server; the gateway then parents every call of the job under it | The static `headers` fields exist [N44]; the gateway continues an incoming `traceparent` [N33]. Not run with the harness; assumes one session per job | Inferred |
| O28 | O26 works from an OpenSandbox sandbox under gVisor once the sandbox `NetworkPolicy` allows the gateway's egress listener | The probe's client was an ordinary pod with no policy | Inferred |
| O29 | vLLM-Omni v0.34.0 can trace: a tracer provider with OTLP export, spans `omni.pipeline` and `omni.stage`, parent taken from captured trace headers; `is_tracing_enabled()` returns whether a provider is set | [`vllm_omni/tracing.py`](https://github.com/vllm-project/vllm-omni/blob/v0.34.0/vllm_omni/tracing.py); [`async_omni.py`](https://github.com/vllm-project/vllm-omni/blob/v0.34.0/vllm_omni/entrypoints/async_omni.py). Compare N40 for v0.30.0 | Verified by source |
| O30 | OpenTelemetry auto-instrumentation or a sidecar gives useful spans for vLLM-Omni v0.30.0 or OpenSandbox 1.2.1 | Not researched; both would need custom images | Unknown |
| O31 | The image-edit endpoint of vLLM-Omni v0.34.0 continues an incoming `traceparent` | The files under `entrypoints/openai/images/` and `image_api_utils.py` at the tag do not mention tracing; the path through the engine was not read | Unknown |
| O32 | Substrate in the Local option adds about 0.75 GiB of memory requests at upstream's values (PostgreSQL 1024 Mi and node agent 128 Mi, against 384 Mi for the OpenSandbox server and MCP server it would replace; worker pods taken as equal to the two sandboxes), which puts the Local total over 16 GiB unless PostgreSQL's request is cut | Arithmetic from O16 and `deployment-options.md` section 3 | Inferred |

## Unknowns

Each of these needs a real run to settle. None blocks writing the automation; several
are fallback triggers in [`design.md`](design.md).

| ID | Unknown | Settled by |
| --- | --- | --- |
| A11 | OpenSandbox 1.2.1 at runtime on Kubernetes 1.37 (declared maximum 1.34; gap G1, accepted by owner decision on 2026-11-27) | The early OpenSandbox check in P0 of [`roadmap.md`](roadmap.md): create, use and delete a sandbox on the real cluster |
| C2 | vLLM v0.34.0 with llm-d v1.0.0 | Only matters if the pin is raised again |
| D4 | HAMi 2.11.0 with an r580 driver | P0 infrastructure: HAMi device plugin registers the GPU |
| D5 | HAMi 2.11.0 with NVIDIA Container Toolkit v1.20.2 | Same |
| D7 | HAMi-core against the CUDA 13.0 user space in the vLLM image | P0 inference: a vLLM replica starts under a 20 GiB quota and `hami_vgpu_memory_*` reports it |
| E3 | Nested virtualization on a Vultr Cloud GPU VM | Only matters if Kata were moved to the GPU node; not planned |
| E10 | OpenSandbox execd and egress sidecar inside a Kata guest | P0 execution path |
| E11 | Kata overhead metrics under the Rust runtime | P1: read `kata-monitor` output on the node |
| G6 | PowerContext with embedded seekdb inside a container | P0 context path |
| G7 | PowerContext with OceanBase v4.6.0_CE_BP1 | Only if the owner picks OceanBase |
| G13 | PowerContext generation and embedding models | Owner decision |
| H4 | kagent quality with Qwen3-4B | P2 |
| I4 | OpenSandbox OTLP metrics into Prometheus | P1 |
| J2 | Availability of the L40S plan | Owner checks the Vultr console or API with the account |
| K20 | PowerContext with embedded seekdb on arm64 | Build the image in the Lima VM and start it |
| K28 | whisper.cpp's server as an OpenAI-style transcription backend | Only if the owner picks native speech to text for Local |
| L9 | vLLM-Omni with FLUX.2 [klein] under an 18 GiB HAMi quota | P0 inference |
| L28 | Audio dependencies for Whisper in the `vllm-openai` image | P0 inference: start `whisper-turbo` and transcribe a clip |
| L14 | Image-edit latency on the L40S | Same |
| L15 | External image API prices and latency | Owner reads the chosen provider's price list; a first paid call |
| L17 | Harness SDK `0.2.2rc2` with the PowerContext plugin | First run of the demo app's agent loop |
| L32 | Startup time and memory of the harness SDK runtime | Same, measured at 1 and at 4 concurrent sessions |
| M12 | The demo's image code under gVisor, now the default runtime | Run the demo's two sandbox scripts in a gVisor sandbox; possible in the Local option |
| M18 | agent-sandbox as the demo's execution path | Only if the owner picks it |
| L33 | Removing the shell tool from the harness SDK profile | Read the bundle reference at the runtime's tag; try a profile patch |
| L18 | Reliability of the harness loop with Qwen3-4B | Same, over a fixed set of instructions |
| L20 | Implementation of the keynote demo the owner refers to | Owner, if a reference exists |
| N11 | The stage-camera tool for Cloud, behind a tunnel, and whether a connect timeout bounds a dead target's cost | A rehearsal with the camera tool on a second machine; then stop it and time `tools/list` |
| N16 | The harness calling the three tools through the gateway, with Qwen3-4B | First run of the demo app's agent loop, with L17 and L18 |
| N43 | PowerContext with and without the tracing ConfigMap | P0 context path, once the image is built |
| N46 | Tracing in llama.cpp | Read its documentation at the pinned release; only matters for the Local trace view |
| N49 | What the agents did with the drone in the reference keynote | Watching the recording; does not change the design |
| N50 | A USB camera from inside the OrbStack machine | Not needed by the design |
| N51 | Unattended camera capture on macOS | Writing the camera tool; a rehearsal on the stage machine |
| N13 | Agentgateway's CONNECT mode and `dynamicForwardProxy` backend for sandbox egress, including HTTPS | Only if the owner takes decision 2 of `observability-options.md` further than plain HTTP |
| O20 | A denied egress as a span in Substrate | Add a tracing policy to its egress config and read the trace; only if V2 is chosen |
| O21 | The egress gateway's request counter in Substrate's install | Query the egress pod; only if V2 is chosen |
| O22 | Substrate next to this repository's gateway install | Install both in one probe machine; only if V2 is chosen |
| O23 | The DeepSeek Harness and the PowerContext plugin on kagent or in a Substrate actor | Only if V2 is chosen |
| O24 | A sandbox tool on Substrate | Only if V2 is chosen |
| O25 | Substrate on x86_64, under load, and its features not exercised | Only if V2 is chosen |
| O30 | Auto-instrumentation or a sidecar for vLLM-Omni and OpenSandbox | Not recommended; only if spans inside those hops are wanted |
| O31 | Trace context on the image-edit endpoint of vLLM-Omni v0.34.0 | Only if the pin is raised |

## Counts by status

<!-- counted by: grep -cE '\| (Verified by source|Verified by dry-run|Verified by local probe|Inferred|Unknown) \|$' -->

| Status | Rows A to J | Rows K to M | Rows N | Rows O | All |
| --- | --- | --- | --- | --- | --- |
| Verified by source | 49 | 31 | 22 | 15 | 117 |
| Verified by dry-run | 15 | 5 | 2 | 0 | 22 |
| Verified by local probe | 0 | 26 | 15 | 6 | 47 |
| Inferred | 19 | 10 | 6 | 3 | 38 |
| Unknown | 14 | 13 | 8 | 8 | 43 |
| **Total** | 97 | 85 | 53 | 32 | 267 |
