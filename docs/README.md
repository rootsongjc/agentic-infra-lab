# docs

Design documentation. These documents are internal: they are not on the public site,
which is built from the short pages in [`../site/`](../site/)
([`../website/README.md`](../website/README.md), "Internal and external").

- [architecture.md](architecture.md): layers and request paths.
- [design.md](design.md): the concrete plan: topology, node baseline, per-component
  install, install order, request paths with ports, GPU memory budget, risks, open
  decisions.
- [deployment-options.md](deployment-options.md): the two options, Local (Mac Mini) and
  Cloud (Vultr): per layer what is real, simulated, substituted or absent; the Local
  memory budget; the Cloud GPU budget with the image model; the local feasibility probe.
- [local.md](local.md): running the Local option: the `make` targets, optional settings,
  what `make verify` checks, what is missing, and what was observed.
- [runbook.md](runbook.md): running the reduced live demo from a Mac at home: the show,
  how the venue reaches it and what the owner must approve, the pre-show check, risks,
  and when to switch to the recording.
- [sandbox-options.md](sandbox-options.md): the runtime under the sandbox (Kata, gVisor,
  runc) and the sandbox manager (OpenSandbox, agent-sandbox) compared, with a
  recommendation and the open decisions.
- [demo.md](demo.md): the live photo-editing demo, a show in three acts: the acts and a
  timed script, pages, the agent's tools through Agentgateway, request sequence,
  reachability, the two staged interceptions and the trace, the stage camera and the
  vote, risks, privacy, the two pieces of new code, the failure ladder and rehearsal
  checklist, open decisions.
- [observability-options.md](observability-options.md): ways to get one trace per request
  and a visible egress decision: the stack as it is, fixes in place, agent-substrate with
  or without kagent, a newer vLLM-Omni; what agent-substrate is. The owner chose the
  fixes in place (V1); the document records that, what the probes of V1 showed, and what
  stays open.
- [compatibility.md](compatibility.md): the compatibility matrix for the pinned versions,
  every row with its evidence and status.
- [roadmap.md](roadmap.md): the P0/P1/P2 phases.
- [assets/logos/README.md](assets/logos/README.md): the logos used in the diagrams, with
  each one's source and terms. The diagrams themselves (draw.io sources and their SVG
  exports) are in `assets/diagrams/`.

Status: describes the planned design, checked on paper and by an offline render
(`make virtual-test`). Nothing has been deployed on the cloud target. The Local option
can be brought up (`local.md`); the other executed checks are the one-off local
feasibility probes recorded in `deployment-options.md`, section 9.
