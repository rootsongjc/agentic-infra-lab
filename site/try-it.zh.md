---
title: 动手试一试
source_hash: e27115e15c692971
---

Local 方案可以在一台 Mac 上把整套栈拉起来，不花云上费用，用完再删掉。仓库目前还没有公开，下面是拿到代码之后的步骤。

## 需要什么

- 一台 Apple 芯片的 Mac。实际跑过的是一台 Mac Mini（Apple M4，16 GB）。请用一台没有其他负载的 Mac。
- [OrbStack](https://orbstack.dev)。`make deploy` 会用 Mac 上的 Docker 引擎构建演示应用的镜像，OrbStack 自带这个引擎。
- `helm`、带 PyYAML 的 `python3`，以及 `curl`。

不会在系统范围内安装任何东西。`kubectl`、K3s、gVisor、llama.cpp 和模型文件（2.5 GB）都按固定的版本和校验和下载到被 git 忽略的 `.out/` 目录里。校验和对不上，目标就会停下。

<!-- source: docs/local.md "Needed on the Mac: OrbStack, `helm`, `python3` with PyYAML, `curl`." -->
<!-- source: docs/local.md "On the owner's Mac Mini (Apple M4, 16 GB, macOS 27.2, OrbStack 2.2.5)" -->

## 命令

```sh
make provision PROFILE=local   # create the OrbStack machine `ail-local`
make bootstrap PROFILE=local   # K3s and gVisor in it, CRDs, the model server on the Mac
make deploy    PROFILE=local   # the deploy steps of profiles/local/profile.yaml
make verify    PROFILE=local   # one line per layer; non-zero exit on any failure
make destroy   PROFILE=local   # stop the model server, delete the machine
```

五条命令依次是：创建 OrbStack 虚拟机；在里面装 K3s 和 gVisor，并在 Mac 上启动模型服务；部署各个组件；逐层检查；全部删掉。每个目标都是幂等的，失败了重跑一遍就行。给 `deploy` 和 `verify` 加上 `TRACING=on` 就会装上 Jaeger 并开启链路追踪。默认关闭，是为了省内存。

第一次运行的耗时如下。当时那台 Mac 还在做别的事，所以这些不是干净的测量值：`provision` 96 秒，`bootstrap` 111 秒，另加下载模型文件的 139 秒，`deploy` 459 秒（其中 383 秒花在监控 chart 上），`verify` 10 到 11 秒。

<!-- source: docs/local.md "| `provision` | 154 s | 96 s the first time |" -->
<!-- source: docs/local.md "The first time 111 s, plus 139 s for the 2.5 GB model file" -->
<!-- source: docs/local.md "| `deploy` | 459 s | 383 s of it is the monitoring chart; everything else 76 s |" -->
<!-- source: docs/local.md "| `verify` | 10 to 11 s |" -->
<!-- source: docs/local.md "had 26 GB of swap in use throughout, so these are not clean measurements" -->

## 应该看到什么

`make verify` 每项检查输出一行，有一项失败就以非零状态退出：

| 检查项 | 通过的条件 |
| --- | --- |
| node、pods | 节点 Ready，所有 Pod 都在运行 |
| gateways | 两个网关都已就绪（Programmed） |
| model through gateway | 发给 Agentgateway 的一次 chat completion，由 Mac 上的 `llama-server` 回答 |
| mcp endpoint auth | 工具端点 `/mcp` 在没有密钥时返回 401 |
| sandbox | OpenSandbox 创建出一个沙箱，它的内核是 gVisor 的 |
| egress | 在沙箱里访问外部主机，网关返回 403；绕过代理的请求失败 |
| simulated routing | 请求经 llm-d 的 endpoint picker 得到回答，回答来自模拟器 |
| tracing | 加了 `TRACING=on` 时，Jaeger 里有来自网关的 span。否则是 SKIP |
| powercontext | SKIP：它没有部署 |

不适用的检查会报告为 SKIP 并说明原因，不会报告为 PASS。

然后就在这台 Mac 上打开演示：

```sh
make demo PROFILE=local
```

它先检查整套栈，再把网关转发到 localhost，然后打印一个地址：主持人的页面，投到大屏上的也是它。在这台 Mac 上，页面可以直接用 Mac 的摄像头；从文件选一张照片则在哪里都可以。它不会访问这台 Mac 之外的任何地方。

<!-- source: docs/local.md "`make demo PROFILE=local` does the same after a health check and prints the URL." -->

## 图像这一步

没有凭证时，图像这一步是桩（stub）：它在本地给照片换个颜色，并在图上打上 "STUB: no image model was called" 的横幅。不会调用任何收费 API。想要真实的编辑，就把图像服务商的凭证写进 `.env.local`（被 git 忽略，可用的设置列在 `profiles/local/env.example` 里），再跑一次 `make deploy PROFILE=local`。之后每个任务都会调用收费 API，费用记在你的账号上。

## 常见故障

- **第一次拉镜像失败**，报 short read 或 "not found"：重跑 `make deploy PROFILE=local`。
- **Mac 内存不够**：大量换页时，K3s 重启过，一个沙箱要 30 到 60 多秒才能启动，正常是 3 到 5 秒。请提前把栈拉起来，并用一台没有其他负载的 Mac。`AIL_SKIP_STEPS` 可以跳过用不到的步骤。
- **镜像或模型下载很慢**：`AIL_REGISTRIES_YAML` 可以装入一份带有自己镜像源的 K3s `registries.yaml`，`AIL_MODEL_URL` 可以给模型文件换一个下载地址。无论从哪里下载，都会核对固定的校验和。
- **`SANDBOX_RUNTIME=kata` 会被拒绝**：Kata 需要一台支持嵌套虚拟化的 Lima 虚拟机，这部分没有自动化。
- **没有记忆**：PowerContext 被跳过了，因为它没有公开发布的镜像，在 arm64 上的构建也还没试过。

<!-- source: docs/local.md "a gVisor sandbox took 30 to over 60 s to start instead of 3 to 5 s" -->
<!-- source: apps/demo/README.md "A local recolouring with the banner" -->

下一步：[一个请求怎样走过整套栈](how-it-works.md)。
