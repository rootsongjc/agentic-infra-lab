# components/demo

Not a component of the stack: the **gateway side** of the demo application, kept apart
from the application's code, which does not exist yet
([`../../docs/demo.md`](../../docs/demo.md), section 6).

[`manifests/demo-entry.yaml`](manifests/demo-entry.yaml), namespace `demo`:

- the application's routes on the Gateway's `public` listener, the only listener the
  audience reaches;
- the rate limit the third act of the demo stages on `/api/tap` (20 requests a second
  for the whole room), and a standing limit on new jobs;
- a `NetworkPolicy`: only the gateway's proxy pods and Prometheus may connect to the
  application.

[`manifests/demo-limits.yaml`](manifests/demo-limits.yaml): the limits the application's
queue reads, first of all how many jobs run at once. Cloud: 4. The local profile has its
own copy with **1** (owner decision, 2026-11-28); the virtual test fails if the rendered
number is not the one the profile declares.

The routes point at a Service `demo-app` that nothing creates yet; the profiles declare it
as `unbuilt`, which is how `make virtual-test` accepts the reference. The agent's tool
endpoint is not here: it is on the internal listener, in
[`../agentgateway/manifests/mcp.yaml`](../agentgateway/manifests/mcp.yaml).

Status: configuration on paper, rendered and schema-checked by `make virtual-test`. The
routes and the tap limit were applied once in a throwaway local VM with a stand-in for
the application: of 120 requests sent at once, 40 passed and 80 were answered 429
(`docs/compatibility.md`, rows N18, N19, N23). **Unvalidated on real hardware.**
