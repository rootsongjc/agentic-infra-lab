---
title: components/namespaces
source_hash: 84e2b94b856a6339
---

不是上游组件：这里是各 profile 用到的命名空间，写成一份清单，是每个 profile 的第一步。为什么要预先创建它们，而不用 `helm --create-namespace`，见 [`manifests/namespaces.yaml`](manifests/namespaces.yaml) 的文件头。

状态：由 `make virtual-test` 检查（检查项 `namespace`：步骤用到的每个命名空间都必须由更早的步骤创建）。在本地验证期间，在一台一次性的虚拟机里应用过一次，用的是 `local` profile 当时的形式。未在云上目标环境验证。
