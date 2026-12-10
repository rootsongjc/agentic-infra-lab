---
title: 两个演示
description: >-
  体验两个 Agent 演示：在沙箱中调用工具编辑照片，以及经操作员批准后修复 Kubernetes 发布故障。
---

# 两个演示

打开 `make demo PROFILE=local` 打印的目录页地址。在任一演示中打开**调用拓扑**，即可查看各组件的职责和调用关系。

每轮模型调用完成后，两个演示的 **Agent 模型用量**都会更新。面板显示任务 token 合计，以及逐轮的输入、缓存输入、输出 token、首 token 延迟（TTFT）、预填充耗时和生成速率。关闭追踪时也能查看。

## 照片编辑

![照片编辑时序。图像工具启动编辑，沙箱等待结果并为图片添加标记。](../docs/assets/diagrams/photo-workflow-zh.svg)

1. 打开 `/demos/image/` 下的**图片生成**。用 **P** 选取照片，也可以在浏览器中拍照。选择主题后按 **Enter**。
2. 在**任务进度**中打开**时间线**，任务结束后对比原图与结果。
3. 打开**护栏演练**。突发请求测试会统计收到 HTTP 429 的请求。沙箱出站检查会显示代理的拒绝响应，以及测试接收端是否收到请求。

默认图像后端生成带标记的本地占位图。配置受支持的图像服务凭证后，照片会发给该服务编辑。Agent 的语言模型仍在本机运行。

## Kubernetes 发布故障排查

![发布排障流程。控制台校验证据，等待人工批准，随后通过 checkout Service 验证修复。](../docs/assets/diagrams/rollout-workflow-zh.svg)
<!-- source: docs/demo.md "the checkout fixture listens on port **8080** and its readiness probe points to **8081**" -->

1. 按[动手试一试](try-it.md)安装发布演示，打开 `/demos/release/` 下的 **Kubernetes 发布排障**。
2. 选择**引入就绪探针故障**，然后选择**诊断发布**。查看证据，在**执行轨迹**中展开工具调用，了解 Agent 读取了什么。首次安装时，演示工作负载已处于故障状态。
3. 查看拟议的就绪探针改动并确认修复。检查就绪副本、就绪的 EndpointSlice，以及 Service 返回的 HTTP 200。恢复后可再诊断一次，观察健康发布的结果。

发布演示使用专用的 checkout 工作负载，无需图像服务凭证。控制台独立采集证据，在沙箱中校验，并把已确认的变更交给权限受限的写入服务。开启链路追踪后，模型请求的 span 到达后会出现在执行轨迹中。
