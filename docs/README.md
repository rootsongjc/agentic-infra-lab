# docs

Design documentation.

- [architecture.md](architecture.md): layers and request paths.
- [design.md](design.md): the concrete plan: topology, node baseline, per-component
  install, install order, request paths with ports, GPU memory budget, risks, open
  decisions.
- [deployment-options.md](deployment-options.md): the two options, Local (Mac Mini) and
  Cloud (Vultr): per layer what is real, simulated, substituted or absent; the Local
  memory budget; the Cloud GPU budget with the image model; the local feasibility probe.
- [sandbox-options.md](sandbox-options.md): the runtime under the sandbox (Kata, gVisor,
  runc) and the sandbox manager (OpenSandbox, agent-sandbox) compared, with a
  recommendation and the open decisions.
- [demo.md](demo.md): the live photo-editing demo, client to backend: pages, request
  sequence, reachability, risks, privacy, the thin demo app, open decisions.
- [compatibility.md](compatibility.md): the compatibility matrix for the pinned versions,
  every row with its evidence and status.
- [roadmap.md](roadmap.md): the P0/P1/P2 phases.

Status: describes the planned design, checked on paper and by an offline render
(`make virtual-test`). Nothing here has been deployed. The only executed checks are the
one-off local feasibility probe recorded in `deployment-options.md`, section 9.
