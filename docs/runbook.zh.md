---
source_hash: ab7d16713c051e2e
title: 本地演示运行手册
---

# 本地演示运行手册

按[本地部署](local.md)启动环境并单独安装发布演示。保持 `make demo PROFILE=local` 运行，在演示浏览器所在机器上检查实际要用的地址。

```sh
hack/preshow.sh http://127.0.0.1:8088/
```

加 `--job` 可用生成的测试卡运行一张照片。配置真实图像服务时，这个任务会计费。查看每项检查及最后的 `GO` 或 `NO-GO`，另外在发布页面检查诊断和修复。

## 浏览器访问

`make demo` 默认建立 SSH 隧道，将 macOS 上的回环端口转发给 OrbStack 中的 Agentgateway Service。脚本检查 `/healthz`，连续失败时可重开隧道。远程演示可按 `make demo` 打印的命令，用 Tailscale Serve 把可信尾网主机名转发到同一回环端口，并用实际浏览器验证访问。所有能访问入口的人都可以操作两个演示。

浏览器拍照需要回环地址或可信 HTTPS 等安全上下文。无法访问摄像头时，改用准备好的测试图片。2026-12-08 演练中，尾网 HTTPS 直连正常，但系统代理使浏览器连接重置。将完整尾网主机名加入 Wi-Fi 和 Tailscale 的代理绕过列表后恢复访问。演示现场的网络仍需单独检查。

## 演练两个流程

- **照片编辑。** 打开照片页，条件允许时等预热完成，提交测试图。确认结果标签与使用的后端一致。运行限流和出站检查，查看结果。开启追踪时，再在 Jaeger 查看该任务。
- **发布故障排查。** 引入就绪故障，运行诊断，将独立快照与 Agent 的工具调用对照，并确认拟议修复。检查副本、EndpointSlice 和 HTTP 响应。对已修复的发布再诊断一次，检查健康分支。

## 故障排查

| 现象 | 检查 |
| --- | --- |
| 目录页打不开 | 查看 `make demo` 终端、Gateway 的 Programmed 状态和健康检查。确认远程入口转发到正确的回环端口。 |
| 发布页无法操作 | 运行 `hack/local/release-demo.sh deploy` 安装发布服务，再刷新目录。独立模拟器始终只提供预览。 |
| 确认后 checkout 仍未就绪 | 查看 Deployment、Pod、事件和端点。如果 Deployment 的版本已变化，就以当前状态重新诊断。 |
| 沙箱启动慢或任务超时 | 查看节点资源压力、挂起的 Pod、镜像拉取和 K3s 日志。此前运行中，内存压力大或首次拉取镜像时启动变慢。 |
| 编辑结果标为占位图 | 检查 `.env.local` 配置，再部署。外部服务失败时，看应用时间线和日志中的后端及回退信息。 |
| 缺少网关 span | 检查是否已用 `TRACING=on` 部署，以及 Jaeger 是否可访问。应用仍会记录自己的耗时。 |

使用[本地部署](local.md)中的实验 kubeconfig 执行以下检查：

```sh
kubectl -n opensandbox get pods -w
kubectl -n demo logs deploy/demo-app --tail=100
kubectl -n demo logs deploy/release-console --tail=100
kubectl -n release-demo get deploy checkout
kubectl -n release-demo describe pods -l app=release-checkout
kubectl -n release-demo get endpointslice -l kubernetes.io/service-name=checkout
```

## 实测记录

- **2026-11-28，本地占位后端，启用追踪。** 在 Mac Mini 上运行了照片任务、网关限流、沙箱出站检查和 Jaeger 追踪。一次 200 个请求的突发测试中，40 个通过，160 个收到 HTTP 429。出站检查经代理返回 403，接收端收到零次请求。计数会随运行变化。
- **2026-11-29，Azure。** 在空闲 Mac 上用合成图片运行了八个任务，耗时 17.5 至 21 秒，中位数 18.4 秒。当时使用三路竞速，自 2026-12-08 起默认只发一次编辑请求。
- **2026-12-08，发布故障演示。** 在本地 K3s 上，已就绪的 Pod 仍保留之前的 `Unhealthy` 事件。读取服务现只报告尚未就绪且未在终止的 checkout Pod 的就绪失败事件。经确认修复后，副本和端点就绪，并通过 Service 成功访问 `/ready`。

- **2026-12-09，入口只读检查。** 本地目录、两个演示页面和发布状态接口均返回 HTTP 200。发布状态为空闲，照片健康检查显示配置了 Azure。此次仅查看状态，未提交任务，也未修改发布资源。

以往演练日志、宿主机数据和入口配置可用 `git show 30c5890:docs/runbook.md` 和 `git show 30c5890:docs/local.md` 查阅。
