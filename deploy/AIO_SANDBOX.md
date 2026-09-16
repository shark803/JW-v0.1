# AIO Sandbox（all-in-one 沙箱）接入说明

精卫平台的 Agent 托管执行（`hosted` 任务）支持两种沙箱运行时，由**沙箱策略的 `mode`** 决定：

| mode | 运行时 | 说明 |
| --- | --- | --- |
| `light_container`（默认） | 每条命令一个 `docker run --rm --network=none` | 现状，轻量、逐命令隔离 |
| `aio_sandbox` | 常驻的 **AIO Sandbox 容器**（agent-infra，Apache-2.0） | 单容器捆绑 shell + 隔离 Python/Node 执行 + Jupyter + 文件 + MCP，经 HTTP API :8080 执行 |

平台侧只做**读**式调用（shell exec 跑 build/test/lint），不引入 AIO 的 browser/vscode 进治理执行流。

## 1. 准备镜像（内网优先）

公共镜像：`ghcr.io/agent-infra/sandbox:latest`。内网离线环境下先拉取并推进 Harbor：

```bash
# 有临时外网的机器上
docker pull ghcr.io/agent-infra/sandbox:latest
docker tag ghcr.io/agent-infra/sandbox:latest harbor.local/devai/aio-sandbox:latest
docker push harbor.local/devai/aio-sandbox:latest
```

`deploy/aio-sandbox.yml` 默认用 `harbor.local/devai/aio-sandbox:latest`；纯联网调试可临时改回公共 tag。

## 2. 起容器

```bash
sudo docker compose -f deploy/aio-sandbox.yml up -d
# 健康检查
curl -sf http://localhost:8080/v1/sandbox >/dev/null && echo AIO OK
```

- `--security-opt seccomp=unconfined`：AIO 内嵌隔离执行/浏览器需要。
- 端口 `8080`：nginx 网关，后端 `aio_sandbox_url` 指向它。

## 3. 后端配置

`backend/.env`（或环境变量）：

```
AIO_SANDBOX_ENABLED=true
AIO_SANDBOX_URL=http://localhost:8080
```

- `aio_sandbox_enabled=false`（默认）时，`aio_sandbox` 策略的任务会**优雅失败**并提示未部署，不会误跑。
- 未配置时 `light_container` 策略不受影响，仍走原 docker 运行时。

## 4. 共享 workspace 卷（关键约束）

后端在**受信任宿主侧** clone / 调模型改码 / `git diff`（`sandbox_workspace_root`，默认 `/tmp/jw-sandbox`），
只有 build/test/lint 进 AIO 容器。MVP 依赖**后端与 AIO 共享同一 workspace 卷**（`jw_sandbox_ws:/workspace`），
使 AIO 内 `/workspace/<task_id>` 与宿主路径一致、无需逐文件传输。

- 单机部署：把后端的 `sandbox_workspace_root` 也挂到同一卷（或后端与 AIO 同宿主共享该目录）。
- 跨主机部署：当前 MVP 不支持，后续可迭代为 AIO file API 传输。

## 5. 使用

1. 在「沙箱策略」中选用 `Python AIO 沙箱（all-in-one）`（种子 `sandbox_aio_python`）或自建 `mode=aio_sandbox` 策略。
2. 项目绑定该沙箱策略 + 对应环境包（镜像/命令来自环境包）。
3. 建 `hosted` 任务 → 批准计划 → 执行：命令在 AIO 容器内运行，日志/测试结果/Diff 与原流程一致。

## 离线说明

AIO Sandbox 可完全离线运行（镜像入 Harbor 后无需外网）。平台执行流对 AIO 只用 shell/jupyter 执行 API，
不依赖其联网能力；沙箱策略的网络仍受 `network.public_access` 治理约束。
