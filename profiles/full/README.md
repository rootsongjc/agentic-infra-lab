# profiles/full

Everything in `minimal`, plus kagent, Agent Substrate (which kagent 1.0.1 requires; only
as its dependency) and all three experiments. K3s must be started with three feature
gates for Substrate ([`../../docs/design.md`](../../docs/design.md), sections 2 and 3.10a).

Status: defined on paper in [`profile.yaml`](profile.yaml), the ordered list of install steps that `make virtual-test` checks. **Unvalidated on real hardware**; `make deploy` does not exist yet.
