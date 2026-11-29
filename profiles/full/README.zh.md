---
title: profiles/full
source_hash: a11ad2d24fb0c0b2
---

`minimal` 里的一切，加上 kagent、Agent Substrate（kagent 1.0.1 依赖它；只作为它的依赖）和全部三个实验。K3s 必须带着 Substrate 需要的三个 feature gate 启动（[`../../docs/design.md`](../../docs/design.md) 第 2 节和第 3.10a 节）。

状态：在 [`profile.yaml`](profile.yaml) 里做了纸面定义，这是按顺序排列的安装步骤列表，由 `make virtual-test` 检查。**未在真实硬件上验证**；`make deploy` 还不存在。
