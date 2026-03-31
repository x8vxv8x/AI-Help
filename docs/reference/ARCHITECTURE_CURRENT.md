# AI-Help 当前架构现状

版本：2026-04-03

本文档只描述当前代码已经落地的结构事实，不描述未来计划。

## 1. 当前顶层结构

- `backend/app/`
  接入层、组合根、统一管理服务、HTTP API。
- `backend/scene_core/`
  场景层消息主干、反馈回流、能力执行编排、场景服务。
- `backend/platform_core/`
  平台任务、运行、审批、技能发布相关编排。
- `backend/core/`
  能力契约、执行出口、权限、工具协议、控制面协议。
- `backend/agent_runtime/`
  统一 loop、上下文压缩、task graph、sub-agent、worktree 与 proposal pipeline 基线。
- `backend/provider_planner/`
  模型规划门面、协议、内置样板与 mock 规划支撑。
- `backend/skill_runtime/`
  原生 skill 目录扫描、解析投影、运行时策略、执行服务与发布目录管理。
- `backend/memory/`
  工作记忆、长期记忆桥接、记忆观测。
- `backend/repositories/`
  文件化持久化。
- `public/app/`
  WebUI 浏览器原生模块目录，负责状态、请求、渲染与启动绑定。
- `public/chat.html`
  原生场景聊天前端，面向手机和其他设备访问。
- `skills/`
  已发布技能目录。

## 2. 当前组合根

真实组合根入口：

- [runtime.py](/d:/AI-Help/backend/app/runtime.py)
- `backend/app/management/`

当前职责：

- `runtime.py`
  负责对象装配、运行时初始化、暴露 `ServiceContainer`。
- `backend/agent_runtime/`
  当前已经显式承担：
  - `SceneAgentLoop`
  - `PlatformAgentLoop`
  - `HeadlessQueryEngine`
  - `PlanningModeService`
  - `KnowledgeOnDemandService`
  - `ContextCompressionService`
  - `ExecutionTaskGraphService`
  - `SubAgentCoordinator`
  - `IsolatedWorktreeManager`
  - `ProposalPipelineService`
- `backend/app/management/`
  当前已拆成管理服务包，内部包括：
  - 能力目录服务
  - 运行时状态服务
  - 服务控制服务
  - 配置管理服务
  - 模型接口管理服务
  - 管理详情视图服务
  - 管理动作目录与执行服务
  - 管理聚合查询服务

## 3. 当前平台编排结构

- [orchestrator.py](/d:/AI-Help/backend/platform_core/orchestration/orchestrator.py)
  只保留运行启动入口。
- [worker.py](/d:/AI-Help/backend/platform_core/orchestration/worker.py)
  负责平台运行工作流执行。
- [services.py](/d:/AI-Help/backend/platform_core/orchestration/services.py)
  负责日志、控制、决策、产物、审批支撑。
- 分析类任务
  当前在 worker 中按 `discovery -> evaluation -> sandbox_probe -> implementation -> artifacts -> verification -> decision` 顺序执行。
- `skill_build`
  当前在 worker 中按 `discovery -> sandbox_probe -> skill_blueprint -> skill_files -> skill_spec -> artifact_build -> validation -> verification -> decision` 顺序执行，但已开始向目录式原生 skill 规范收口。
- planner role 调用
  当前会同步写入 `subagent_runs` 记录，并投影到 task graph 节点。
- proposal 基线
  当前在 run 完成后会生成 proposal 封套，并创建 snapshot worktree。

## 4. 当前能力执行结构

- [executor.py](/d:/AI-Help/backend/core/executor.py)
  只负责权限校验与能力分发。
- [execution_handlers.py](/d:/AI-Help/backend/core/execution_handlers.py)
  只保留统一注册出口。
- [execution_scene_handlers.py](/d:/AI-Help/backend/core/execution_scene_handlers.py)
  负责场景能力处理。
- [execution_external_handlers.py](/d:/AI-Help/backend/core/execution_external_handlers.py)
  负责外部工具与扩展能力处理。
- [execution_host_handlers.py](/d:/AI-Help/backend/core/execution_host_handlers.py)
  负责宿主机受控动作。
- [execution_platform_handlers.py](/d:/AI-Help/backend/core/execution_platform_handlers.py)
  负责平台管理动作。
- [platform_artifacts.py](/d:/AI-Help/backend/core/platform_artifacts.py)
  负责平台文档产物写入，不再内嵌在 handler 中。

当前场景层本地文件工具的默认直通安全区固定为：

- `local/user_files/`

超出该安全区的宿主机文件路径不会默认执行，而是转成 `tool approval request` 等待人工审核。

## 5. 当前场景层结构

- [kernel.py](/d:/AI-Help/backend/scene_core/kernel.py)
  保留 route -> execute -> reply 主干。
- [message_support.py](/d:/AI-Help/backend/scene_core/message_support.py)
  负责路由归一化、提示构建、消息支撑。
- [message_feedback.py](/d:/AI-Help/backend/scene_core/message_feedback.py)
  负责缺口、情报、反馈回流。
- [message_execution.py](/d:/AI-Help/backend/scene_core/message_execution.py)
  负责工具与技能执行编排、基于结果作答。
- [message_services.py](/d:/AI-Help/backend/scene_core/message_services.py)
  当前只作为场景消息服务导出入口。
- [services.py](/d:/AI-Help/backend/scene_core/services.py)
  负责会话服务、路由器、对话服务。
- 场景查询当前已经通过 `HeadlessQueryEngine` 进入：
  `context_build -> knowledge_preload -> planning -> route -> knowledge_enrich -> execute`
- planning mode 当前以会话 metadata 形式进入场景状态，不再只靠外部文档约束。
- chat access 当前采用局域网开发期免绑定模式，不再维护绑定记录和设备记录。

## 6. 当前模型规划结构

- [__init__.py](/d:/AI-Help/backend/provider_planner/__init__.py)
  只暴露规划门面导入入口。
- [facade.py](/d:/AI-Help/backend/provider_planner/facade.py)
  负责组合各类规划器。
- [protocols.py](/d:/AI-Help/backend/provider_planner/protocols.py)
  负责原生 skill 规划协议与共享结构。
- [mocks.py](/d:/AI-Help/backend/provider_planner/mocks.py)
  负责 mock 路由与 mock 对话逻辑。
- [skill_specs.py](/d:/AI-Help/backend/provider_planner/skill_specs.py)
  负责默认技能规格、蓝图拆分和样板引用。
- `trace.py`
  负责 planner debug trace 截断与失败封装。
- `skill_build_prompts.py`
  负责原生 skill 蓝图规划与实现文件物化提示词构建。
- `backend/provider_planner/templates/`
  存放内置技能包模板，不再以内嵌大字符串存在 Python 文件中。
- [provider_planner_services.py](/d:/AI-Help/backend/provider_planner_services.py)
  保留平台角色规划器、普通对话规划器、场景路由规划器、技能输入填充器、技能蓝图规划器与技能文件物化规划器。

## 7. 当前技能运行时结构

- [__init__.py](/d:/AI-Help/backend/skill_runtime/__init__.py)
  只暴露 `SkillRuntime` 门面。
- [runtime.py](/d:/AI-Help/backend/skill_runtime/runtime.py)
  只保留组合与门面职责。
- `native.py`
  负责 `metadata.toml` / `permissions.toml` 读取、校验与内部 projection。
- [builder.py](/d:/AI-Help/backend/skill_runtime/builder.py)
  负责原生 skill 目录构建。
- [catalog.py](/d:/AI-Help/backend/skill_runtime/catalog.py)
  负责已发布原生 skill 目录扫描、解析与能力导出。
- `external.py`
  负责外部 skill 扫描、最小元数据整理与一次性审批运行。
- [runtime_policy.py](/d:/AI-Help/backend/skill_runtime/runtime_policy.py)
  负责运行时环境注入与网络策略控制。
- [execution.py](/d:/AI-Help/backend/skill_runtime/execution.py)
  负责验证执行与原生 skill 场景执行。

当前 `SkillRuntime` 显式暴露：

- 原生 skill 构建
- 原生 skill 测试
- 已发布原生 skill 扫描
- 外部 skill 扫描
- 场景可用能力导出
- 原生 skill 执行
- 运行时环境准备

## 8. 当前 API 结构

- [routes.py](/d:/AI-Help/backend/app/api/routes.py)
  只保留总路由聚合。
- `backend/app/api/route_groups/`
  当前已拆成分组路由包：
  - `system.py`
  - `control.py`
  - `task.py`
  - `intel.py`
  - `run.py`
  - `approval.py`
  - `common.py`

当前系统接口已显式暴露：

- 聚合管理查询
- 统一动作目录与统一动作执行入口
- 外部 skill zip 上传并转成 `skill_build` 任务的导入入口
- 服务状态与服务清单
- 服务详情、provider 详情、会话详情
- 运行配置摘要与运行目录维护摘要
- 会话、记忆状态、记忆事件与记忆追踪查询
- 聚合事件查询与单个运行事件流
- action audit、task graph、proposal、sub-agent 查询
- host bridge pending 查询与完成回填
- 原生 scene chat / scene command / chat device 绑定与激活接口
- profiles 与沙箱状态查询
- provider 目录与模型选择元数据查询
- 能力目录与工具契约查询
- provider 配置测试与模型接口查询
- 任务、情报、运行、审批、生成技能、已发布技能稳定详情接口
- 运行详情中的阶段输出与 planner debug trace 调试留痕

## 9. 当前统一控制面协议

- [control_protocol.py](/d:/AI-Help/backend/core/control_protocol.py)
  当前控制面共享协议入口。
- [extension_protocol.py](/d:/AI-Help/backend/core/extension_protocol.py)
  当前技能包与扩展事实共享协议入口。

当前统一输出五类结构：

- `state`
  面向 `run`、`task`、`approval`、`session`、`intel`、`skill`、`provider` 的显式状态视图。
- `event`
  面向运行日志、审批事件、记忆事件、action audit 的统一事件封套。
- `action result`
  面向任务、情报、运行、审批、provider、服务动作的统一返回封套。
- `detail view`
  面向任务、情报、运行、审批、会话、provider、服务、技能详情的统一详情封套。
- `action descriptor`
  面向系统、任务、情报、运行、审批、provider、服务动作的统一动作描述封套。

## 10. 当前运行与审批事件链路

- 平台运行日志通过 `RunLogService` 统一写入事件封套。
- 待审批创建通过 `approval.pending` 事件进入运行日志与事件总线。
- 审批处理通过 `approval.decided` 事件进入运行日志与事件总线。
- 运行控制动作通过 `run.control_changed` 事件进入运行日志与事件总线。
- action audit 当前可投影为 `action.*` 事件进入聚合查询视图。
- WebUI 当前已经消费统一 `state` 与 `event` 结构，但页面装配仍主要依赖 `/api/dashboard`。
- 当任务启用 `metadata.debugPlanner=true` 时，run stages 会携带 planner prompt / raw response trace。

## 11. 当前 WebUI 结构

- [app.js](/d:/AI-Help/public/app.js)
  当前只保留薄入口。
- [context.js](/d:/AI-Help/public/app/context.js)
  负责全局状态、视图元数据、页面元素绑定。
- [api.js](/d:/AI-Help/public/app/api.js)
  负责统一请求封装。
- [helpers.js](/d:/AI-Help/public/app/helpers.js)
  负责通用卡片、列表、状态辅助函数。
- [renderers.js](/d:/AI-Help/public/app/renderers.js)
  负责页面渲染和业务视图映射。
- [main.js](/d:/AI-Help/public/app/main.js)
  负责启动、事件绑定、管理动作、日志流与页面初始化。
- WebUI 当前主要通过 `/api/dashboard` 获取页面所需聚合数据。
- WebUI 当前已通过 `/api/actions/execute` 执行管理动作，并通过 `/api/runs/{run_id}` 与 `/api/runs/{run_id}/events` 读取运行详情与日志流。
- WebUI 当前详情按钮会直接请求独立 detail 接口，而不是只展开 dashboard 中的摘要字段。
- WebUI 当前已提供普通任务 / 外部导入任务的 planner debug 开关，并在运行页展示 trace。
- 原生聊天前端当前使用独立 `/chat` 页面，并仅调用 `/api/scene/*`。
- 控制台当前展示局域网聊天入口状态，不再提供聊天绑定链接和设备管理。

## 12. 当前服务控制与配置出口

当前已经显式整理出的控制面对接事实包括：

- `service health`
  提供系统服务健康摘要。
- `services`
  提供服务清单、支持动作、脚本入口、可用运行配置。
- `runtime config`
  提供服务端口、沙箱连接、默认运行配置、内存后端、关键路径摘要。
- `runtime maintenance`
  提供运行目录清理脚本、启动脚本、清理模式、托管目录摘要。
- `provider catalog`
  提供默认 provider 目录与本地配置来源摘要。
- `model selection`
  提供当前 provider 模型选择元数据与推荐模型视图。
- `detail views`
  提供任务、情报、运行、审批、会话、provider、服务、技能的稳定详情视图。
- `action catalog`
  提供统一动作目录、风险级别、确认语义、执行模式和输入结构。
- `service action boundary`
  区分后端可直接执行的服务动作与需要宿主机桥接的服务动作。
- `host bridge baseline`
  服务动作结果已经能回填 `executionMode`、`hostBridgeRequest` 与基础 `audit` 负载，并支持 `pending -> complete` 回填闭环。

## 13. 当前统一扩展事实

当前已经统一的扩展事实包括：

- `sourceKind`
  用于区分 `generated`、`external`、`internal_patch`。
- `sourceRef`
  用于记录来源任务、运行、情报或内部提案引用。
- `lifecycle`
  用于统一表达验证、发布、禁用、退役、场景可见性、管理面可见性。
- `routeLabels`
  用于统一技能包在场景层和管理面的可见标签。

当前能力目录与技能运行时的关系已经变为：

- 内建能力通过 `CapabilitySpec` 注册。
- 已发布外部技能通过 `SkillRuntime` 进入统一能力目录。
- 已生成但未发布的技能包通过管理能力目录进入统一扩展事实，但默认不进入场景可见能力。
- 三类来源共享同一套技能包协议语言。

## 14. 当前运行治理基线

当前已经落地的运行治理事实包括：

- 上下文会经过多层压缩服务处理
- task graph 会持久化运行阶段与 sub-agent 节点
- sub-agent run 会记录输入、输出、trace 和父运行关系
- proposal 封套会记录 decision、artifact、worktree 和元数据
- snapshot worktree 已作为当前默认隔离模式
- 局域网开发期访问默认放开，`/chat` 与控制台 API 均可在同网段访问
- chat 入口的绑定链接、cookie 生命周期和公网隧道配置已移除
