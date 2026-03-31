# AI-Help 当前项目介绍

版本：2026-04-03

本文档只回答一件事：

`AI-Help 现在是什么。`

更细的结构事实看 [当前架构现状](/d:/AI-Help/docs/reference/ARCHITECTURE_CURRENT.md)，项目级硬边界看 [项目级护栏](/d:/AI-Help/docs/reference/PROJECT_GUARDRAILS.md)。

## 1. 当前定位

AI-Help 当前是一个面向个人开发期的双层智能体原型。

- 场景层
  面向用户，负责对话、路由、记忆、工具、技能和回答生成。
- 平台层
  面向系统治理，负责任务、运行、审批、技能构建与发布。

当前主线不是继续扩张能力数量，而是把这两层之间的控制面、执行面和扩展面收口清楚。

## 2. 当前产品形态

当前项目同时包含四类入口：

1. 管理入口
   通过 WebUI 作为当前过渡验证面进入控制面。
2. 后端统一入口
   通过 FastAPI 暴露 detail / action / event / audit / bridge 等接口。
3. 原生聊天入口
   通过 `/chat` 提供轻量 Web 聊天前端，直接对接场景核。

当前 WebUI 仍是过渡验证面，不是最终产品形态。

## 3. 当前默认运行方式

当前执行底座已经统一为：

- 应用侧不再维护 Docker 驱动
- Python、Shell 执行默认直接走本机 `subprocess`
- Browser 执行入口保留，但当前开发期未接入真实浏览器自动化驱动
- 长期记忆默认关闭，仅保留工作记忆与上下文压缩
- 局域网访问默认放开，不再维护 Cloudflare Tunnel 和聊天设备绑定
- 运行态文件统一收敛到 `runtime/`
- 调试和 smoke 输出统一收敛到 `debug/`

## 4. 当前已经落地的系统主干

当前已经落地的主干包括：

- `backend/agent_runtime/`
  统一 loop、headless QueryEngine、planning mode、按需知识加载、上下文压缩、task graph、sub-agent 记录、proposal pipeline 和 snapshot worktree 基线。
- `backend/app/management/`
  统一管理查询、详情、动作、治理查询与 bridge 回填。
- `backend/core/`
  能力契约、工具生命周期、权限链路、状态迁移和控制面协议。
- `backend/skill_runtime/`
  内部技能包构建、校验、执行、扫描与发布底座。

这意味着当前项目已经不再是“只有分层，没有统一主干”的状态。

## 5. 当前场景层能力

场景层当前已经支持：

- 直接回答
- 工具调用
- 已发布技能调用
- 缺口识别与情报回流
- 记忆读取与写入
- 基于工具结果作答
- 进入计划态、回看计划、退出计划态再执行
- 按需加载项目、架构、技能相关知识片段

当前场景体验已经开始走统一 `SceneAgentLoop + HeadlessQueryEngine`，但仍处于“主干已建立、体验仍待产品化”的阶段。

## 6. 当前平台层能力

平台层当前已经支持：

- 创建任务
- 创建情报事件并转成任务
- 启动、暂停、恢复、取消、删除运行
- `skill_build` 两阶段规划与技能包构建
- 审批通过 / 拒绝 / 删除
- 已生成技能与已发布技能统一纳入控制面

当前分析链路按：

`discovery -> evaluation -> sandbox_probe -> implementation -> artifacts -> verification -> decision`

当前 `skill_build` 链路按：

`discovery -> sandbox_probe -> skill_blueprint -> skill_files -> skill_spec -> artifact_build -> validation -> verification -> decision`

## 7. 当前控制面默认路径

当前控制面默认路径已经切到：

- 概览
  `/api/dashboard`
- 详情
  独立 detail 接口
- 动作
  `/api/actions` 与 `/api/actions/execute`
- 运行事件
  `/api/runs/{run_id}` 与 `/api/runs/{run_id}/events`
- 审计与治理
  `/api/action-audits`、`/api/task-graphs`、`/api/proposals`、`/api/subagents`
- 宿主机桥接
  `/api/host-bridge/pending` 与 `/api/host-bridge/complete`
- 原生聊天
  `/chat` 与 `/api/scene/*`

当前 WebUI 仍主要依赖 `/api/dashboard` 做页面装配，但默认视角已经开始转向 audit / task graph / proposal / host bridge。

当前聊天入口的局域网访问策略是：

- 原生聊天前端只暴露 `/chat`
- 聊天 API 只暴露 `/api/scene/*`
- `chat.allow_public=true` 时，局域网设备可直接访问 `/chat`
- 聊天设备绑定、二维码、cookie 续期和 Cloudflare Tunnel 已移除
- 控制台与治理接口在开发期也允许局域网访问

## 8. 当前扩展与技能边界

当前原生技能统一使用目录式 skill 规范。

当前目录式原生规范包括：

- `metadata.toml`
- `permissions.toml`
- `config.schema.json`
- `implementation/`

当前来源统一使用：

- `generated`
- `external`
- `internal_patch`

这里的 `external` 当前只表示：

`平台发现到的本机外部 skill / 扩展`

它不表示项目当前已经直接兼容外部市场原生 skill 协议，也不表示外部 skill 会进入原生 skill 主干。

当前外部 skill 默认通过仓库级 `external_skills/` 目录被发现，并以散养方式接入。

它们默认不直接进入原生 skill 运行时，也不进入平台发布主干。

当前外部 skill 的运行治理方式是：

- 平台可以发现并展示外部 skill
- AI 尝试调用外部 skill 时，会先创建一次审批请求
- 用户批准后，平台才会在本机执行该外部 skill
- 每次调用都单独审批，风险由用户自行判断并承担

## 9. 当前默认边界

当前应这样理解项目边界：

- 场景层优先面向用户体验，不直接理解底层执行细节
- 平台层优先面向治理，不直接面向用户交互
- 控制面优先输出统一事实，不继续输出隐式聚合字段
- 执行面优先做受控适配，不承担业务编排

## 10. 当前验证入口

当前关键 smoke 包括：

- `python test/smoke_backend.py`
- `python test/management_query_smoke.py`
- `python test/tool_protocol_smoke.py`
- `python test/skill_boundary_smoke.py`
- `python test/provider_config_smoke.py`

这些 smoke 当前主要验证：

- 统一 runtime 主干
- 管理查询与治理查询
- 工具生命周期与权限基线
- 技能边界
- provider 配置链路
