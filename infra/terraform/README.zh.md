---
title: infra/terraform
source_hash: 11aa166b2dbe1736
---

创建和销毁两台 Vultr 服务器（其中一台带 GPU）及其网络的 Terraform 配置。由 `make provision` 和 `make destroy` 使用。

不用 Vultr VKE，因为它不能接入裸金属 worker。

状态：计划中。还没有 Terraform 代码。state 文件和 `*.tfvars` 已被 git 忽略；凭据绝不能提交。
