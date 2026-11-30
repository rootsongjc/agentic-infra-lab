# profiles

A profile selects which components are deployed. Choose one with
`make <target> PROFILE=<name>`; the default is `minimal`.

| Profile | Option | Hardware | Contents |
| --- | --- | --- | --- |
| [local/](local/) | **Local** | The owner's Mac Mini, no NVIDIA GPU | One K3s node in an OrbStack machine (a Lima VM for the Kata opt-in); the small model runs natively on macOS, image editing is an external API, llm-d routes to simulators; no HAMi |
| [minimal/](minimal/) | **Cloud** | Vultr, CPU + 1 GPU | The default |
| [full/](full/) | Cloud | Vultr, CPU + 1 GPU | `minimal` plus kagent, Agent Substrate (kagent's dependency) and all experiments |
| [external-api/](external-api/) | - | Vultr, CPU only | No local inference; the model is an external API |

Every profile offers three sandbox runtimes (`sandbox_runtimes` in its `profile.yaml`:
`gvisor`, the default, `kata` and `runc`); select one with
`SANDBOX_RUNTIME=<name>`. See [`../docs/sandbox-options.md`](../docs/sandbox-options.md).

The Cloud profiles always install tracing (Jaeger). In `local` it is off by default, to
save memory, and `TRACING=on` adds it; the other profiles do not offer the switch.

The two deployment options and what each can show are in
[`../docs/deployment-options.md`](../docs/deployment-options.md). `minimal` and `full`
carry the image model and speech to text of [`../docs/demo.md`](../docs/demo.md). Every
profile carries the Gateway's side of the demo (steps `mcp` and `demo-entry`: the tool
endpoint, the public routes, the rate limits); the demo app itself
is deployed by the `local` profile only (step `demo-app`), and the camera tool was
dropped and is not written (its target in the tool endpoint was removed on 2026-11-30).

Status: each profile has a `profile.yaml` listing its install steps in order. `make virtual-test` renders and checks them; nothing deploys them yet, and none has run on its target hardware. Most steps of `local` were run once in a throwaway VM on the Mac Mini as a feasibility probe (`docs/deployment-options.md`, section 9).
