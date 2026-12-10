# The two demos

Start the deployed Local stack and open the catalog as described in [Local deployment](local.md). `/` and `/demos/` show the same catalog. The photo demo lives at `/demos/image/` and the release demo at `/demos/release/`. Both have **Call topology** with selectable components, and share the language and theme controls.

## Agent model usage

In photo editing, look below **Run progress**. In release troubleshooting, look inside **Execution trace**. **Agent model usage** updates as each model call completes and shows the call count and reported input, output and total tokens for the run.

| Per-call metric | What it measures |
| --- | --- |
| Input, cached input, output and total tokens | Counts reported in the model response. Cached input is part of the input count. |
| Time to first token (TTFT) | Time from the application's request to Agentgateway until its first streamed text, reasoning or tool-call output. |
| Prefill and generation rate | Time spent processing the prompt and output tokens generated per second, as reported by llama.cpp. |

The panel works with tracing off. It covers the run's Harness turns, excluding prewarming and external image-provider requests. Unreported fields appear as a dash and totals sum the reported counts. The photo simulator labels its sample metrics as simulated. [Live rehearsal results](runbook.md#recorded-runs) · [Query the model directly](local.md#use-the-local-model)

## Photo editing

![Photo editing sequence. The image tool starts the edit and the sandbox waits for the result before labeling it.](assets/diagrams/photo-workflow.svg)

1. Import a JPEG, PNG or WebP with **P**, or capture a photo with **C** in a secure browser context. Select a theme and press **Enter**.
2. Follow **Run progress**. The sandbox prepares the input, the image tool starts the edit, and the sandbox labels the result. Open **Timeline** or press **T** to see when steps ran. Use **F** to enlarge the original and result.
3. Open **Guardrail drills**. **B** runs the request burst and shows which requests passed and which got HTTP 429. **D** runs the sandbox egress check with a generated card. Check the proxy refusal and the receiver count.
4. With tracing enabled, compare the timeline with the job in Jaeger. The UI uses application timings when the trace is unavailable.

Without provider credentials, the photo job produces a labeled placeholder. Using a supported provider performs a billed edit on the submitted photo. [Image settings](../apps/demo/README.md#the-image-step)

## Kubernetes rollout troubleshooting

![Rollout repair workflow. The console validates the evidence, waits for approval, then verifies the repair through the checkout Service.](assets/diagrams/rollout-workflow.svg)

Install the demo with `hack/local/release-demo.sh deploy` after deploying Local. On the first install, the checkout fixture listens on port **8080** and its readiness probe points to **8081**. The workload is real and dedicated to the exercise.

1. Open **Kubernetes rollout troubleshooting**. Select **Inject readiness fault** to return a healthy fixture to the fault. The first install already starts with that fault.
2. Select **Diagnose rollout**. Expand the tool calls in **Execution trace**, then compare their results with the console's evidence. The reader surfaces current unready Pods and their probe failure events, along with the Deployment and endpoints.
3. Inspect the proposed change from **8081** to **8080**. Select **Approve fix** to let the console apply it.
4. Look for **1/1 ready replicas**, a ready endpoint and **HTTP 200** from `/ready` through the checkout Service. The execution trace covers tool calls, sandbox validation, approval, patch and verification. With Jaeger enabled, recorded gateway spans also show the individual model requests.
5. Run the diagnosis again while checkout is healthy to exercise the healthy branch.

The release demo does not need photo credentials. The standalone photo simulator offers a read-only release topology. To exercise the release diagnosis and repair, use the Local stack.

[Rehearsal and troubleshooting](runbook.md) · [Implementation details](design.md)
