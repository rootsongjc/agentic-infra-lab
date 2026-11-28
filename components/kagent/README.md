# components/kagent

[kagent](https://github.com/kagent-dev/kagent) is the Agent Control Plane. It is an
optional module, deployed only in the `full` profile, and is not on the harness's
required path.

**kagent 1.0.1 requires Agent Substrate** and shares a PostgreSQL with it; the `full`
profile installs both ([`../agent-substrate/`](../agent-substrate/); owner decision,
2026-11-27).

Status: configuration on paper. `values.yaml` (charts `kagent-crds` and `kagent` 1.0.1; P2, `full` profile only): this lab's model provider, and the Substrate settings `kagent install --dry-run` exports. [`install-config.yaml`](install-config.yaml) is the kagent CLI's configuration: `make deploy-kagent PROFILE=full` (`hack/deploy-kagent.sh`) installs Agent Substrate and kagent with it. That script ran once against a throwaway local K3s with these values: the `ModelConfig` for Qwen3-4B behind the gateway was accepted; no agent was run and there was no gateway or model behind it (`docs/compatibility.md`, Q5, P29). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**. See [`../../docs/design.md`](../../docs/design.md), sections 3.10 and 3.10a.
