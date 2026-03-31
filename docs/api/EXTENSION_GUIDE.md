# AI-Help 扩展开发指南

版本：2026-04-03

本文档说明当前阶段新增能力、接口和扩展时，应优先落在哪一层，以及当前统一扩展协议应如何使用。

## 1. 新增场景工具

推荐步骤：

1. 在 [tool_protocol.py](/d:/AI-Help/backend/core/tool_protocol.py) 注册工具契约。
2. 检查它的能力事实是否应出现在统一能力目录中。
3. 如需 Neo Python 执行，在 `backend/core/tool_scripts.py` 增加脚本。
4. 在能力分组处理器中落地执行：
   - [execution_scene_handlers.py](/d:/AI-Help/backend/core/execution_scene_handlers.py)
   - [execution_external_handlers.py](/d:/AI-Help/backend/core/execution_external_handlers.py)
   - [execution_host_handlers.py](/d:/AI-Help/backend/core/execution_host_handlers.py)
   - [execution_platform_handlers.py](/d:/AI-Help/backend/core/execution_platform_handlers.py)
5. 如需 mock 路由支持，在 [mocks.py](/d:/AI-Help/backend/provider_planner/mocks.py) 增加规则。
6. 补 smoke test。
7. 更新 `docs/reference/` 和 `docs/api/`。

## 2. 新增原生 Skill

推荐步骤：

1. 先判断它应当是工具还是技能包。
2. 如果是平台原生 skill，统一使用目录式原生规范：
   - `metadata.toml`
   - `permissions.toml`
   - `config.schema.json`
   - `implementation/`
3. 原生 skill 规范详见：
   - [原生 Skill 开发规范](/d:/AI-Help/docs/api/NATIVE_SKILL_SPEC.md)
4. skill 解析、执行、发布统一落在 `backend/skill_runtime/`：
   - [builder.py](/d:/AI-Help/backend/skill_runtime/builder.py)
   - [catalog.py](/d:/AI-Help/backend/skill_runtime/catalog.py)
   - [execution.py](/d:/AI-Help/backend/skill_runtime/execution.py)
   - [runtime.py](/d:/AI-Help/backend/skill_runtime/runtime.py)
   - `backend/skill_runtime/native.py`
5. 如果来源是外部 skill，当前不强兼容、不归一化成平台原生 skill，只做发现与一次性审批运行。
6. 补 smoke test。
7. 更新 `docs/reference/` 和 `docs/api/`。

## 3. 三类扩展来源

当前统一存在以下三类来源：

1. `generated`
   由平台任务、缺口回流、技能构建链路生成。
2. `external`
   由外部开发者直接编写并由平台发现，但不进入原生 skill 主干。
3. `internal_patch`
   为后续迭代层内部产物预留的受控来源类型。

其中只有原生 skill 进入平台 skill 主干。外部 skill 当前不强兼容原生规范。

补充说明：

- 平台原生 skill 当前使用目录式原生规范，而不是旧作者侧重协议
- 外部 skill 当前不直接兼容 OpenClaw、ClawHub、Agent Skills 等外部市场原生格式
- 外部 skill 当前只做发现、展示和一次性审批运行

## 4. 当前统一扩展字段

所有 skill 和扩展事实应优先使用以下字段：

- `sourceKind`
- `sourceRef`
- `lifecycle`
- `routeLabels`

不要绕开这些字段重新增加另一套“来源、状态、可见性”表达方式。

## 5. 新增管理接口

推荐步骤：

1. 先判断它属于列表接口、详情接口还是动作接口。
2. 如果是详情接口，优先落到 `backend/app/management/details.py`。
3. 如果是动作目录或动作执行，优先落到 `backend/app/management/actions.py`。
4. 如果是服务控制、配置管理或 provider 管理，优先补到对应管理服务，而不是直接塞进路由层。
5. 在 `backend/app/api/route_groups/` 对应分组模块中新增控制器。
6. 如需统一动作入口，优先复用 `/api/actions` 与 `/api/actions/execute`，不要再新增一套独立动作协议。

## 6. 当前扩展约束

- 不要直接把新逻辑堆回中心文件。
- 不要让路由层承担业务规则。
- 不要为某类资源单独发明另一套详情封套或动作封套。
- 不要让计划文档承担当前现状说明。
- 新增接口或能力后，必须同步更新文档。
- 不要绕开新的原生 skill 目录规范继续追加旧 skill 重字段。
- 不要在 `public/app.js` 或其他薄入口文件继续堆业务逻辑。
- 如果新增的是 agent runtime 级能力，优先进入 `backend/agent_runtime/`，不要继续把 loop、压缩、proposal 或隔离逻辑塞回 scene/platform 主干文件。
