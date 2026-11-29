---
title: profiles/minimal
source_hash: d797bf0ced0a5d2d
---

默认 profile，也是 meetup 演示所用的：CPU + 1 块 GPU，带推理、执行和上下文三条路径。GPU 上有两个 LLM 副本（各 11 GiB）、图像编辑模型（18 GiB）和语音转文字（3 GiB）。不包含 kagent。

状态：在 [`profile.yaml`](profile.yaml) 里做了纸面定义，这是按顺序排列的安装步骤列表，由 `make virtual-test` 检查。**未在真实硬件上验证**；`make deploy` 还不存在。
