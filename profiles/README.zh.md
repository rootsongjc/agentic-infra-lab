---
title: profiles
source_hash: 677bf818822ddb43
---

profile 决定部署哪些组件。用 `make <target> PROFILE=<name>` 选择；默认是 `minimal`。

| Profile | 方案 | 硬件 | 内容 |
| --- | --- | --- | --- |
| [local/](local/) | **Local** | 负责人的 Mac Mini，没有 NVIDIA GPU | 一台 OrbStack 虚拟机里的单节点 K3s（选用 Kata 时用 Lima 虚拟机）；小模型在 macOS 上原生运行，图像编辑是外部 API，llm-d 路由到模拟器；没有 HAMi |
| [minimal/](minimal/) | **Cloud** | Vultr，CPU + 1 块 GPU | 默认 |
| [full/](full/) | Cloud | Vultr，CPU + 1 块 GPU | `minimal` 加上 kagent、Agent Substrate（kagent 的依赖）和全部实验 |
| [external-api/](external-api/) | - | Vultr，只有 CPU | 没有本地推理；模型是外部 API |

每个 profile 都提供三种沙箱运行时（它的 `profile.yaml` 里的 `sandbox_runtimes`：默认的 `gvisor`，以及 `kata` 和 `runc`）；用 `SANDBOX_RUNTIME=<name>` 选择。见 [`../docs/sandbox-options.md`](../docs/sandbox-options.md)。

Cloud 的各 profile 始终安装链路追踪（Jaeger）。在 `local` 里它默认关闭，以节省内存，用 `TRACING=on` 加上；其他 profile 不提供这个开关。

两种部署方案以及各自能展示什么，见 [`../docs/deployment-options.md`](../docs/deployment-options.md)。`minimal` 和 `full` 带有 [`../docs/demo.md`](../docs/demo.md) 里的图像模型和语音转文字。每个 profile 都带有 Gateway 这一侧的演示配置（步骤 `mcp` 和 `demo-entry`：工具端点、公开路由、限流）；演示应用本身只由 `local` profile 部署（步骤 `demo-app`），摄像头工具已取消，没有写（它在工具端点里的 target 已在 2026-11-30 删除）。

状态：每个 profile 都有一份 `profile.yaml`，按顺序列出它的安装步骤。`make virtual-test` 渲染并检查它们；目前还没有东西部署它们，也没有一个在它的目标硬件上运行过。`local` 的大部分步骤在 Mac Mini 上的一台一次性虚拟机里运行过一次，作为可行性验证（`docs/deployment-options.md` 第 9 节）。
