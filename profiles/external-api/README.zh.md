---
title: profiles/external-api
source_hash: b427ee8b1e2bd473
---

只有 CPU，没有 GPU。模型由外部 API 提供，不走本地推理路径，所以不部署 HAMi、vLLM 和 llm-d。用于不租 GPU 就试一试 agent 的执行路径和上下文路径。

状态：在 [`profile.yaml`](profile.yaml) 里做了纸面定义，这是按顺序排列的安装步骤列表，由 `make virtual-test` 检查。**未在真实硬件上验证**；`make deploy` 还不存在。
