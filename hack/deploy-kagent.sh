#!/usr/bin/env bash
# UNVALIDATED ON REAL HARDWARE. Run once, as written, against a throwaway single-node K3s
# on the Mac Mini (docs/compatibility.md, section Q); never against the Vultr target.
#
# The `full` profile's install of Agent Substrate and kagent (docs/design.md section
# 3.10a; `make deploy-kagent PROFILE=full`). It runs against the current kubeconfig
# context, after the rest of the profile, and is safe to run again.
#
# What it does, in order:
#   1. checks that the cluster serves the APIs behind the three feature gates Substrate
#      needs (infra/k3s/README.md);
#   2. checks that every GPU node (label gpu=on) carries the taint that keeps Substrate's
#      node agent off it: the chart has no node selector, so the taint is the control;
#   3. applies the profile's extra namespaces;
#   4. runs `kagent install` (the released kagent CLI, fetched into .out/bin) with
#      components/kagent/install-config.yaml. The CLI creates Substrate's certificate
#      authorities, the object-store Secret, a development PostgreSQL shared by Substrate
#      and kagent (not for production), its logins and schemas, and then installs six
#      Helm releases: kagent-crds, substrate-crds, substrate-podcert, substrate-atelet,
#      substrate, kagent;
#   5. checks the result, including that no node-agent pod runs on a GPU node.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GPU_SELECTOR="gpu=on"
GPU_TAINT_KEY="nvidia.com/gpu"
TIMEOUT="${KAGENT_INSTALL_TIMEOUT:-20m}"

for tool in kubectl helm python3 curl; do
  command -v "$tool" >/dev/null || { echo "error: $tool not found on PATH" >&2; exit 2; }
done

echo "== 1. Kubernetes feature gates"
served="$(kubectl api-resources --api-group=certificates.k8s.io -o name)"
for resource in podcertificaterequests clustertrustbundles; do
  echo "$served" | grep -q "^${resource}\." || {
    echo "error: the cluster does not serve ${resource}.certificates.k8s.io." >&2
    echo "       Start K3s with the feature gates in infra/k3s/README.md." >&2; exit 1; }
done

echo "== 2. Taint on GPU nodes"
gpu_nodes="$(kubectl get nodes -l "$GPU_SELECTOR" -o name)"
if [ -z "$gpu_nodes" ]; then
  echo "   no node is labelled $GPU_SELECTOR; nothing to check"
else
  for node in $gpu_nodes; do
    kubectl get "$node" -o jsonpath='{range .spec.taints[*]}{.key}={.effect}{"\n"}{end}' \
      | grep -q "^${GPU_TAINT_KEY}=NoSchedule$" || {
        echo "error: $node has no ${GPU_TAINT_KEY}:NoSchedule taint; Substrate's node agent would run on it." >&2
        echo "       kubectl taint ${node} ${GPU_TAINT_KEY}=present:NoSchedule" >&2; exit 1; }
  done
fi

echo "== 3. Namespaces"
kubectl apply -f "$ROOT/profiles/full/manifests/namespaces.yaml"

echo "== 4. kagent install"
KAGENT="$("$ROOT/hack/fetch-kagent.sh")"
# The model endpoint is vLLM behind the gateway, which does not check the key.
export OPENAI_API_KEY="${OPENAI_API_KEY:-placeholder}"
"$KAGENT" install --config "$ROOT/components/kagent/install-config.yaml" --timeout "$TIMEOUT"

echo "== 5. Checks"
kubectl -n ate-system rollout status daemonset/atelet --timeout=5m
kubectl -n kagent rollout status deployment/kagent-controller --timeout=5m
for node in $gpu_nodes; do
  on_node="$(kubectl -n ate-system get pods -l app=atelet --field-selector "spec.nodeName=${node#node/}" -o name)"
  [ -z "$on_node" ] || { echo "error: Substrate's node agent runs on GPU node ${node#node/}: $on_node" >&2; exit 1; }
done
kubectl -n kagent get workerpools.ate.dev,harnesses.api.kagent.dev
echo "done: Agent Substrate and kagent are installed"
