---
title: components/powercontext
source_hash: 941b5e552574591c
---

[PowerContext](https://github.com/oceanbase/powercontext) 是上下文运行时：单个实例，harness 直接访问它。它的数据库配置也放在这里：首选嵌入式的 [seekdb](https://github.com/oceanbase/seekdb)，备选是 [OceanBase](https://github.com/oceanbase/oceanbase)。

状态：纸面上的配置。`manifests/powercontext.yaml`（单副本，带嵌入式 seekdb；上游的 Helm chart 只支持外部 OceanBase，镜像要从固定的 tag 自行构建）。它由 `make virtual-test` 渲染并做 schema 检查，**未在真实硬件上验证**；什么都没有部署。见 [`../../docs/design.md`](../../docs/design.md)。
