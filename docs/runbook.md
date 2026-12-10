# Local demo runbook

Follow [Local deployment](local.md), including the separate release install. Keep the `make demo PROFILE=local` session open. From the machine running the browser, check the same URL you will use for the demo.

```sh
hack/preshow.sh http://127.0.0.1:8088/
```

Add `--job` to exercise a generated test card. With a real image provider configured, this is a billed photo job. Read the individual checks and the final `GO` or `NO-GO`. Use the release page for a separate diagnosis and repair check.

## Browser access

The default entry is the SSH tunnel opened by `make demo` from macOS loopback to the Agentgateway Service in OrbStack. The script checks `/healthz` and can reopen the tunnel after repeated failures. For a remote presentation, Tailscale Serve can forward the trusted tailnet hostname to that same loopback port. Use the command printed by `make demo` and verify access in the actual browser. Everyone with access to that entry can operate both demos.

Browser camera capture requires a secure context, such as loopback or trusted HTTPS. Select a known test file if the browser cannot access the camera. On 2026-12-08 direct tailnet HTTPS worked during rehearsal while the system proxy reset the browser connection. Bypassing the full tailnet hostname in the Wi-Fi and Tailscale proxy settings restored browser access. Venue network access needs its own check.

## Rehearse both demos

- **Photo editing.** Open the photo page, wait for the prepared runtime if available, and submit a test image. Confirm that the picture's label matches the backend in use. Run the rate-limit and egress drills and inspect their results. With tracing enabled, check the job in Jaeger.
- **Release troubleshooting.** Inject the readiness fault, run diagnosis, compare the independent snapshot with the agent's tool calls and approve the proposed repair. Check the replicas, EndpointSlice and HTTP response. Diagnose the repaired release again to check the healthy state.
- **Model metrics.** In both demos, after the first model call completes, check **Agent model usage** for totals and per-call token counts, TTFT and generation rate. With tracing on, the timeline or Jaeger can help locate a slow step in the full workflow. [Metric definitions](demo.md#agent-model-usage)

## Troubleshoot

| Symptom | Check |
| --- | --- |
| Catalog unreachable | Check the `make demo` terminal, the gateway's Programmed condition and the health check. Confirm any remote entry points to the loopback port. |
| Release controls are unavailable | Install the release services with `hack/local/release-demo.sh deploy` and refresh the catalog. The standalone simulator always uses preview mode. |
| Checkout stays unready after approval | Inspect Deployment status, Pods, events and endpoints. If the Deployment version changed, rerun diagnosis against the current state. |
| Sandbox setup is slow or a job times out | Inspect node pressure, pending Pods, image pulls and K3s logs. During previous runs, heavy memory pressure and cold image pulls slowed sandbox creation. |
| Image result is marked as a stub | Check the desired image settings in `.env.local` and redeploy. For a provider failure, inspect the app's timeline and logs for the selected backend or fallback. |
| Missing gateway spans | Check `TRACING=on` deployment and Jaeger access. The application still records its own timings. |
| Model metrics headings show `model_usage.*` after deploy | Hard-refresh the page to reload the language tables. The completed run remains visible while the application process is still running. |

Use the lab's kubeconfig from [Local deployment](local.md) for these checks:

```sh
kubectl -n opensandbox get pods -w
kubectl -n demo logs deploy/demo-app --tail=100
kubectl -n demo logs deploy/release-console --tail=100
kubectl -n release-demo get deploy checkout
kubectl -n release-demo describe pods -l app=release-checkout
kubectl -n release-demo get endpointslice -l kubernetes.io/service-name=checkout
```

## Recorded runs

- **2026-11-28, local stub and tracing.** Photo jobs, gateway rate limiting, the sandbox egress refusal and Jaeger spans were exercised on a Mac Mini. In one 200-request burst, 40 calls passed and 160 returned HTTP 429. The egress drill returned 403 through the proxy with zero arrivals at the receiver. Counts vary by run.
- **2026-11-29, Azure.** A stage job took 17.5 to 21 s (eight jobs, median 18.4 s) with a synthetic test picture and an idle Mac. This measurement used the earlier three-request race. The default since 2026-12-08 sends one edit request.
- **2026-12-08, rollout drill.** The local K3s run showed that a ready Pod could retain a prior `Unhealthy` event. The reader now reports readiness failures for currently unready, non-terminating checkout Pods. The approved fix was verified with ready replicas and endpoints and a successful `/ready` response from the Service.

- **2026-12-09, read-only entry check.** The local catalog, both demo pages, and the release state endpoint returned HTTP 200. The release state was idle and the photo health check reported Azure as the configured backend. No job or rollout mutation was submitted for this check.

On 2026-12-10, both Demo deployments were restarted from the rebuilt image in local K3s. A generated test card completed an Azure edit. The release demo injected the readiness fault, diagnosed it, applied the approved fix and verified one ready replica, one ready endpoint and HTTP 200 from `/ready`. Browser values matched the application API for each recorded `qwen3-4b` call.

| Run | Model calls | Input / output tokens | TTFT (ms) | Generation (token/s) |
| --- | ---: | ---: | ---: | ---: |
| Photo editing | 6 | 10,696 / 329 | 746–1,312 | 16.4–169.1 |
| Release diagnosis | 4 | 3,899 / 225 | 660–2,422 | 26.8–30.1 |

Each range covers the calls in that single run. The photo counts cover local model inference during the job.

The earlier rehearsal log, host measurements and access notes are available with `git show 30c5890:docs/runbook.md` and `git show 30c5890:docs/local.md`.
