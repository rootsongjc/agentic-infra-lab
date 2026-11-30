---
title: 常见问题
source_hash: ddf5975843d21f25
---

## 为什么选这些项目？

每一层只用一个项目，层与层之间靠官方集成、标准协议和 Helm chart 衔接，这样就不用自己写适配器。下面几层（Kubernetes、gVisor、Kata Containers、vLLM）已经成熟。上面几层，也就是 harness 和上下文运行时，选它们是因为在各自的生态里有代表性，也容易集成，并不是因为它们已经定型。这不是对其他方案的评价。

## 需要 GPU 吗？

只是试用的话不需要。Local 方案跑在一台没有 NVIDIA GPU 的 Mac 上，小模型由 llama.cpp 直接在 Mac 上运行。Cloud 方案是围绕一块 L40S 48 GB GPU 设计的，通过 HAMi 共享。它还没有部署过。

## 模型真的是本地的吗？

负责规划和调用工具的模型是本地的：llama.cpp 上的 Qwen3-4B，是 Mac 上的一个进程，经 Agentgateway 访问。图像模型不是。在 Local 里，照片由外部 API 编辑。自托管的图像模型 FLUX.2 [klein] 4B 属于 Cloud 的设计，还没有跑过。

## 运行它要花多少钱？

Local 没有云上费用。只有在你提供了凭证时，图像这一步才会调用收费 API。没有凭证时运行的是桩（stub），大屏会写明。Cloud 需要租两台服务器，其中一台带 GPU。它还没有跑过，所以没有实测的数字。

## 现场演示是写死的脚本吗？

不是。工具调用由模型自己决定、自己发起，应用会检查是否真的产出了图片。如果 agent 漏掉最后一步，应用会提醒它一次，再不行就由应用执行这一步，并在大屏上说明。有两处是事先准备的：每个任务开始前，沙箱和 agent 运行时已经提前启动，为的是省时间；第三幕里被拦截的上传是一次由应用发起的演练。

## 为什么只有第一幕和第三幕？

设计里有三幕和一个结尾。第二幕是观众上传自己的照片，还没有做。结尾需要记忆，记忆需要 PowerContext，而它还没有部署。[演示](demo.md)一页写明了哪些是真的，哪些不是。

## 出一张图要多久？

从点 "Start" 到图片出现大约 20 秒：八个任务用了 17.5 到 21 秒，在一台空闲的 Mac 上用合成测试图片测得。其中大部分时间花在外部图像模型上。

<!-- source: README.md "A stage job took 17.5 to 21 s (eight jobs, median 18.4 s; 2026-11-29, an idle Mac, a synthetic test picture)" -->
<!-- source: apps/demo/README.md "a job takes 17.5 to 21 s with it, against 8 to 12 s with" -->

## 沙箱里的代码为什么上不了外网？

靠两样东西。沙箱唯一的代理是网关，没有路由放行的目的地，网关一律拒绝。不走代理的流量，则由 Kubernetes 的 `NetworkPolicy` 拒绝。[工作原理](how-it-works.md)一页有图。

## 能在 Linux 或 Intel Mac 上运行吗？

Local 方案是为一台装了 OrbStack 的 Apple 芯片 Mac 写的，也只在这样一台机器上跑过。其他环境都没有试过。

## 可以用于生产吗？

不可以，它也不是为生产设计的。所有组件都只有一个副本，没有高可用，没有身份提供方（IdP）。它是一个实验环境，用来看清各层是怎样衔接的。

回到[概览](index.md)。
