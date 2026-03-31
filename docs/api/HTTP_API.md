# AI-Help HTTP API 文档

版本：2026-04-03

本文档描述当前后端实际暴露的 HTTP API。接口前缀统一为 `/api`。

## 1. 系统接口

- `GET /api/health`
  基础健康检查
- `GET /api/service-health`
  服务健康摘要
- `GET /api/services`
  服务清单、支持动作与脚本入口摘要
- `GET /api/services/{service_id}`
  服务详情，包含健康摘要、运行配置、维护信息与可用动作
- `GET /api/runtime-config`
  运行配置摘要
- `GET /api/runtime-maintenance`
  运行目录维护摘要
- `GET /api/provider-catalog`
  provider 默认目录与配置来源摘要
- `GET /api/model-selection`
  provider 模型选择元数据视图
- `GET /api/dashboard`
  当前 WebUI 仍在使用的聚合快照接口
- `GET /api/sessions`
- `GET /api/sessions/{session_id}`
- `GET /api/memory/status`
- `GET /api/memory/events`
- `POST /api/memory/trace`
- `GET /api/events`
- `GET /api/action-audits`
- `GET /api/action-audits/{audit_id}`
- `GET /api/task-graphs`
- `GET /api/task-graphs/{graph_id}`
- `GET /api/proposals`
- `GET /api/proposals/{proposal_id}`
- `GET /api/subagents`
- `GET /api/subagents/{subagent_id}`
- `GET /api/providers`
- `GET /api/providers/{provider_id}/models`
- `GET /api/providers/{provider_id}`
- `GET /api/profiles`
- `GET /api/sandbox`
- `GET /api/capabilities`
- `GET /api/tool-contracts`

## 2. 场景聊天接口

- `POST /api/scene/chat`
  原生场景聊天入口
- `GET /api/scene/sessions/{session_id}`
  读取原生聊天会话消息
- `POST /api/scene/commands`
  处理轻量命令，目前支持：
  - `/memory status`
  - `/memory on`
  - `/memory off`
  - `/compress`
  - `/help`
- `GET /api/scene/access/me`
  读取当前局域网访客设备状态

## 3. 统一控制接口

- `GET /api/actions`
  读取统一动作目录，可按 `targetType`、`targetId` 过滤
- `POST /api/actions/execute`
  按统一协议执行控制面动作
- `GET /api/host-bridge/pending`
  读取当前待宿主机处理的 bridge 请求
- `POST /api/host-bridge/complete`
  回填宿主机执行结果

当前动作目标覆盖：

- `task`
- `intel`
- `intel_collection`
- `run`
- `approval`
- `provider`
- `service`

## 3. 任务与情报接口

- `GET /api/tasks`
- `POST /api/tasks`
- `GET /api/tasks/{task_id}`
- `GET /api/intel`
- `POST /api/intel`
- `GET /api/intel/{intel_id}`

## 4. 运行接口

- `GET /api/runs`
- `POST /api/runs`
- `GET /api/runs/{run_id}`
  返回统一详情封套；`entity.stages` 会包含阶段输出，若任务启用 `metadata.debugPlanner=true`，阶段输出中会包含 planner trace
- `GET /api/runs/{run_id}/events`
  返回单个运行的事件回放与实时事件流

## 5. 审批与技能接口

- `GET /api/approvals`
- `GET /api/approvals/{approval_id}`
- `GET /api/generated-skills`
- `GET /api/generated-skills/{skill_id}`
- `GET /api/published-skills`
- `GET /api/published-skills/{skill_id}`
- `GET /api/external-skills`
- `GET /api/external-skills/{skill_id}`
- `GET /api/tool-approval-requests`
- `GET /api/tool-approval-requests/{request_id}`
- `POST /api/tool-approval-requests/{request_id}/approve`
- `POST /api/tool-approval-requests/{request_id}/reject`

当前 `tool approval request` 同时覆盖：

- 外部 skill 运行审批
- 超出 `local/user_files/` 安全区的宿主机文件访问审批

## 6. 当前接口设计原则

- 路由层只做收参与响应返回
- 管理查询、详情视图、动作目录、动作执行、服务控制、配置管理、provider 管理统一下沉到 `backend/app/management/`
- 原生聊天入口当前统一通过 `/chat` 与 `/api/scene/*` 进入场景核主干
- 列表查询、详情查询、动作目录和动作执行共享同一管理控制面
- 当前 WebUI 仍主要依赖 `/api/dashboard` 做页面装配，但动作执行和运行日志链路已经开始直接消费独立接口
- 后续桌面控制台应优先复用独立详情接口、动作接口与事件接口
- 开发期局域网访问默认放开，聊天入口不再要求设备绑定
- Cloudflare Tunnel、绑定链接有效期与 cookie 生命周期配置已移除

## 7. 当前统一返回约定

管理动作接口默认返回统一封套，核心字段包括：

- `ok`
- `action`
- `target`
- `message`
- `entity`
- `state`
- `data`

服务动作的 `data` 当前还会补充：

- `executionMode`
- `hostBridgeRequest`
- `audit`
- `auditId`

详情接口统一使用以下封套：

- `ok`
- `entityType`
- `entityId`
- `entity`
- `state`
- `related`
- `events`
- `availableActions`

动作目录统一使用以下封套：

- `actionId`
- `label`
- `description`
- `targetType`
- `targetId`
- `executionMode`
- `riskLevel`
- `available`
- `reason`
- `requiresConfirmation`
- `confirmationText`
- `inputSchema`
- `metadata`

事件相关接口当前约定：

- `GET /api/events`
  返回聚合后的控制面事件数组
- `GET /api/memory/events`
  返回统一记忆事件数组
- `GET /api/runs/{run_id}/events`
  返回单个运行的回放与实时事件流

能力与技能相关接口当前补充事实：

- 能力目录响应会补充 `sourceType`、`sourceKind`、`lifecycle`
- 生成技能与已发布技能响应会补充 `sourceKind`、`sourceRef`、`lifecycle`
- 外部 skill 当前通过独立 `external-skills` 接口暴露，不进入原生 skill 发布主干
- 外部 skill 运行审批当前通过 `tool-approval-requests` 接口暴露

当前约束说明：

- 资源型变更动作统一经 `/api/actions` 与 `/api/actions/execute`
- 服务型宿主机动作统一经 host bridge pending/complete 闭环
