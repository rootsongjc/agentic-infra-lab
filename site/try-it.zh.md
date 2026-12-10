---
source_hash: 04eb42678d68cb8f
title: 动手试一试
description: >-
  在装有 OrbStack 的 Apple 芯片 Mac 上搭建 Agentic Infra Lab，运行照片编辑和 Kubernetes 发布排障演示。
---

# 动手试一试

准备一台 Apple 芯片 Mac，启动 OrbStack，并安装 Helm、带 PyYAML 的 Python 3 和 curl。首次安装会下载固定版本的工具、模型和镜像，需要网络和磁盘空间。

## 启动本地环境

在仓库根目录执行：

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

`verify` 会检查环境并提交一个示例照片任务。保持 `make demo` 运行，打开它打印的目录页。默认回环地址为 `http://127.0.0.1:8088/`。能访问该入口的人可以操作演示，包括确认修复。

如果需要 Jaeger，在 `deploy` 和 `verify` 两条命令中都加上 `TRACING=on`。

<!-- source: docs/local.md "The default is `http://127.0.0.1:8088/`." -->

## 安装发布演示

部署本地环境后，在仓库根目录运行以下命令，然后刷新目录页：

```sh
hack/local/release-demo.sh deploy
```

打开 **Kubernetes 发布排障**。诊断和确认后的修复都针对脚本创建的 checkout Deployment。按照[演示步骤](demo.md#kubernetes-发布故障排查)验证发布。基础环境的 `verify` 会运行照片任务并检查 Pod 是否就绪。安装发布演示后，先修复 checkout 的就绪故障再重复执行 `verify`。

## 选择图像后端

照片演示可在没有服务凭证的情况下运行，结果会标记为占位图。要实际编辑照片，在仓库根目录下的 Git 忽略文件 `.env.local` 中填好图像服务凭证，然后重新部署。照片会发给对应的服务。演示任务和 `make verify` 提交的示例任务都可能产生费用。

## 不启动集群，预览页面

在仓库根目录执行以下命令，使用当前 Python 环境安装所需依赖：

```sh
cd apps/demo
python -m pip install -r requirements-test.txt uvicorn websockets
python -m ail_demo.simulate
```

打开模拟器打印的地址。照片流程按脚本运行，生成的是占位图。发布页面提供只读的调用拓扑预览。

## 清理环境

按 **Ctrl+C** 关闭浏览器入口。执行 `make destroy PROFILE=local` 删除实验虚拟机并停止模型服务。下载缓存默认保留。
