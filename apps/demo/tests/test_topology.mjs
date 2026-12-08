import test from "node:test";
import assert from "node:assert/strict";
import {imageEvidence, releaseEvidence} from "../ail_demo/static/topology-data.mjs";

test("photo edges require evidence from the displayed job", () => {
  const job = {
    trace_id: "job",
    origin: "page",
    sandbox_id: "box",
    backend_real: false,
    pipeline: [{id: "sandbox", state: "done"}, {id: "image", state: "done"}],
  };
  const trace = {id: "old", data: {rows: [{label: {k: "tl.turn"}, status: "200"}]}};
  assert.deepEqual(imageEvidence(job, trace).edges, {entry: "observed", provision: "observed"});
  const current = imageEvidence(job, {
    ...trace, id: "job",
    data: {rows: [{label: {k: "tl.turn"}, status: "200"}, {label: {k: "tl.edit"}, status: "403"}]},
  });
  assert.equal(current.edges.model, "observed");
  assert.equal(current.edges.imageTool, "failed");
  assert.equal(current.edges.provider, undefined);
  assert.equal(current.sandbox, "box");
});

test("without Jaeger the harness records a tool attempt without claiming upstream success", () => {
  const {edges} = imageEvidence({sandbox_id: "warm", prepared: true, steps: [{tool: "sandbox_command_run"}]});
  assert.deepEqual(edges, {agent: "attempted", sandboxTool: "attempted"});
});

test("release topology uses verification evidence and never infers a call from readiness alone", () => {
  const evidence = {pods: {pods: [{name: "checkout-old", ready: false}]}, endpoints: {ready_endpoints: 0}};
  assert.deepEqual(releaseEvidence({evidence}).pods, evidence.pods.pods);
  assert.equal(releaseEvidence({evidence}).readyEndpoints, 0);
  const result = {ready_endpoints: 1, pod_endpoints: [{name: "checkout-new", ready: true}]};
  const verified = releaseEvidence({evidence, result, timeline: [{kind: "patch", state: "done"}]});
  assert.deepEqual(verified.pods, result.pod_endpoints);
  assert.equal(verified.edges.write, "observed");
  assert.equal(verified.edges.checkout, undefined);
  assert.equal(releaseEvidence({result: {...result, http_status: 200}}).edges.checkout, "observed");
});

test("a rejected release read only marks the attempted call as failed", () => {
  const {edges} = releaseEvidence({timeline: [{kind: "reader", state: "failed"}]});
  assert.equal(edges.read, "failed");
  assert.equal(edges.readApi, undefined);
});
