# components/kagent

[kagent](https://github.com/kagent-dev/kagent) is the Agent Control Plane. It is an
optional module, deployed only in the `full` profile, and is not on the harness's
required path.

Status: configuration on paper. `values.yaml` (charts `kagent-crds` and `kagent` 1.0.1; P2, `full` profile only; needs an external PostgreSQL). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
