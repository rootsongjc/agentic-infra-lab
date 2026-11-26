# docs

Design documentation.

- [architecture.md](architecture.md): layers and request paths.
- [design.md](design.md): the concrete plan: topology, node baseline, per-component
  install, install order, request paths with ports, GPU memory budget, risks, open
  decisions.
- [compatibility.md](compatibility.md): the compatibility matrix for the pinned versions,
  every row with its evidence and status.
- [roadmap.md](roadmap.md): the P0/P1/P2 phases.

Status: describes the planned design, checked on paper and by an offline render
(`make virtual-test`). Nothing here has been deployed or measured.
