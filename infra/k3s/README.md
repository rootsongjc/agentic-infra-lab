# infra/k3s

Kubernetes bootstrap for the two servers: K3s with Traefik disabled, single-replica
control plane. Used by `make bootstrap`.

If Kata Containers or HAMi misbehave on K3s containerd, the fallback is kubeadm.

Status: planned. There are no install scripts or configuration yet. The intended K3s
flags and node labels are described in [`../../docs/design.md`](../../docs/design.md).
