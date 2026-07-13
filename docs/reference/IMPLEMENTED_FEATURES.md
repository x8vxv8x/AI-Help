# AI-Help 已实现功能清单

版本：2026-04-03

本文档只记录当前已经实现的能力，不记录未来计划。

## 1. 基础运行能力

- Python 后端可启动并提供 HTTP API
- WebUI 可作为当前过渡验证面
- 原生 `/chat` Web 聊天前端已落地
- 运行态数据统一写入 `runtime/`
- 调试与 smoke 输出统一写入 `debug/`
- 开发期执行统一走本机 `subprocess`

## 2. 平台层能力

- 创建任务
- 上传外部 skill zip 并创建转换任务
- 创建情报事件
- 将情报事件转为任务
- 启动、暂停、恢复、取消、删除运行
- 审批通过、拒绝、删除
- 生成技能构建、验证、发布闭环
- `skill_build` 已拆成蓝图规划与文件物化两阶段
- 外部导入物可作为 `skill_build` 前置输入进入同一验证、审批与发布链
- 可按任务元数据开启 planner debug trace，并在运行详情中回看 prompt / response 留痕

## 3. 场景层能力

- 直接回答
- 工具调用
- 已发布技能调用
- 缺口识别与情报回流
- 记忆读取与写入
- 工具结果作答
- planning mode
- knowledge-on-demand
- `/memory on|off|status`
- `/compress`

## 4. 当前工具与条件能力

- 常驻工具：`weather_query`、`web_search`、`http_fetch`、`file_read_text`、`file_write_text`、`directory_list`、`file_stat`、`browser_exec`
- 条件暴露工具：`memory_recall`、`memory_write`
  仅在长期记忆启用时进入场景可见工具集合

## 5. 当前已实现的架构与控制面能力

- 组合根已收口到 `backend/app/runtime.py`
- 管理面应用服务已收口到 `backend/app/management/`
- 平台编排已拆成薄入口 + 工作流执行器 + 支撑服务
- 已落地 `backend/agent_runtime/` 基线模块，承接统一 loop、上下文压缩、task graph、sub-agent 记录、proposal pipeline 与隔离 worktree
- 能力执行已拆成薄分发器 + 分组处理器
- 场景层已拆成主干编排 + 场景细分服务
- 模型规划已拆成多个明确规划器
- API 已拆成薄聚合入口 + 分组路由包，并单独拆出统一控制动作分组
- 路由层已改为依赖注入应用服务，不再直接拼装管理查询细节
- 已提供服务状态、运行配置、provider 目录、模型选择与运行维护摘要接口
- 已提供统一动作目录与统一动作执行入口
- 已提供任务、情报、运行、审批、会话、provider、服务、技能稳定详情接口
- 已提供服务动作边界，区分 `backend`、`host_bridge`、`informational` 三种执行模式

## 6. 当前已实现的统一管理接口能力

- 聚合管理查询
- 会话列表、记忆状态、记忆事件、记忆追踪查询
- 本机执行状态、能力目录、工具契约查询
- provider 列表、配置保存、配置测试、模型选择元数据查询
- 生成技能列表与已发布技能列表查询
- 任务、情报、运行、审批、会话、provider、服务、技能详情查询
- 统一动作目录查询与统一动作执行
- action audit、task graph、proposal、sub-agent 查询
- 宿主机 bridge 待处理请求与回填完成接口
- 局域网直连 scene chat 与 scene command 接口
- 单个运行的事件回放与实时事件流

## 7. 当前已实现的统一控制面协议

- `run`、`task`、`approval`、`session`、`intel`、`skill`、`provider` 显式状态视图
- `action_audit`、`task_graph`、`proposal`、`subagent_run` 已进入统一控制面事实
- 统一详情封套
- 统一动作描述封套
- 统一管理动作返回封套
- 统一运行日志事件封套
- 审批待处理与审批决策事件封套
- 记忆事件统一事件视图
- 服务动作结果可返回 `executionMode`、`hostBridgeRequest`、`audit`
- action audit 可沉淀 `pending_bridge`、`bridge_completed`、`bridge_failed` 状态

## 8. 当前已实现的统一扩展能力

- 内建能力与已发布技能进入同一能力目录事实
- 已生成但未发布的技能包进入同一管理能力目录事实
- 技能包统一支持 `sourceKind`、`sourceRef`、`lifecycle`、`routeLabels`
- 技能包统一支持 `generated`、`external`、`internal_patch` 三类来源描述
- 已发布技能默认按 `lifecycle.sceneVisible` 决定是否进入场景层路由可见能力

## 9. 当前已实现的 agent runtime 基线

- 场景消息处理已接入 `SceneAgentLoop`
- 场景查询主干已接入 `HeadlessQueryEngine`
- 平台运行已接入 `PlatformAgentLoop`
- 已支持 planning mode 基线
- 已支持 knowledge-on-demand 基线
- 已支持局域网直连 scene chat API 基线
- 已支持原生 scene chat API 基线
- 任务运行会持久化 task graph
- planner role 调用会持久化 sub-agent run 记录
- 运行完成后会生成 proposal 封套与 snapshot worktree
- 记忆上下文会经过多层压缩服务处理
- 工具契约已补充 `riskLevel`、`readOnly`、`destructive`、`concurrencySafe`、`needsNetwork`
- 权限决策已支持静态规则、运行时规则、hook 和工具约束基线

## 10. 当前已验证的关键链路

- `python test/smoke_backend.py`
- `python test/config_bootstrap_smoke.py`
- `python test/provider_config_smoke.py`
- `python test/management_query_smoke.py`
- `python test/memory_facade_smoke.py`
- `python test/memory_tool_route_smoke.py`
- `python test/tool_protocol_smoke.py`
- `python test/scene_tool_result_answer_smoke.py`
- `python test/skill_boundary_smoke.py`
- `python test/live_scene_skill_folder_smoke.py`
