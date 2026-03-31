# AI-Help 数据与事件模型

版本：2026-04-03

本文档描述当前已经落地的领域对象、状态视图和控制面封套。

## 1. 主要领域对象

- `task`
  任务定义，包含标题、目标、风险等级、偏好 provider、状态等
- `run`
  一次任务执行实例，包含阶段、日志、产物、控制状态、决策等
- `approval`
  审批对象，关联 run 与 task
- `session`
  场景会话，包含消息、会话元数据与最近桥接结果
- `intel`
  情报记录，可独立存在，也可提升为任务
- `generated_skill`
  平台生成并验证后的技能记录
- `skill_package`
  统一描述生成技能、外部技能和后续内部产物的协议对象
- `action_audit`
  控制面动作的持久化审计记录
- `task_graph`
  一次运行的执行图、阶段节点和依赖边
- `proposal`
  运行完成后沉淀出的提案封套
- `subagent_run`
  planner role 或其他子 agent 调用记录

## 2. 当前统一扩展字段

`skill_package` 当前统一使用以下关键字段：

- `sourceKind`
  `generated` / `external` / `internal_patch`
- `sourceRef`
  指向任务、运行、情报或后续内部提案引用
- `lifecycle`
  统一表达验证、发布、禁用、退役、场景可见性、管理面可见性
- `routeLabels`
  统一表达技能包在场景层与管理面的可见标签
- `packageType`
  当前默认为 `scene_skill`

## 3. 当前统一状态视图

当前控制面会为以下对象补充统一 `state`：

- `run`
- `task`
- `approval`
- `session`
- `intel`
- `skill`
- `provider`

其中：

- `run.state`
  统一表达运行状态、控制状态、决策、是否终态、最新阶段
- `task.state`
  统一表达是否可运行、是否有活跃运行、是否有待审批
- `approval.state`
  统一表达是否待处理、是否已处理、处理结果
- `session.state`
  统一表达最近意图、最近处理方、最近技能、缺口情况
  当前也会表达 planning mode 是否激活和当前 planning goal

## 4. 当前运行关键字段

`run` 当前关键字段包括：

- `status`
- `decision`
- `controlState`
- `stages`
- `artifacts`
- `logs`
- `workspacePath`

## 5. 当前统一事件封套

当前事件统一使用以下语义字段：

- `eventId`
- `stream`
- `type`
- `timestamp`
- `entity`
- `message`
- `payload`
- `final`
- `state`

当前已统一的事件来源包括：

- 运行日志事件
- 运行控制事件
- 待审批创建事件
- 审批决策事件
- 记忆事件视图
- action audit 事件视图

## 6. 当前动作返回封套

当前管理动作统一使用以下语义字段：

- `ok`
- `action`
- `target`
- `message`
- `entity`
- `state`
- `data`

其中服务动作的 `data` 当前还会补充：

- `executionMode`
- `hostBridgeRequest`
- `audit`
- `auditId`

## 7. 当前统一详情封套

当前详情接口统一使用以下语义字段：

- `ok`
- `entityType`
- `entityId`
- `entity`
- `state`
- `related`
- `events`
- `availableActions`

## 8. 当前统一动作描述封套

当前动作目录统一使用以下语义字段：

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

这让不同资源类型的动作可以共享同一套控制面语言。
