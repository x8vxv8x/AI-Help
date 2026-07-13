# AI-Help 原生 Skill 开发规范

版本：2026-04-04

本文档描述 AI-Help 当前生效的原生 skill 开发规范。

原生 skill 使用目录式结构，不再使用旧的作者侧重协议。

## 1. 目录结构

每个原生 skill 目录固定包含：

- `metadata.toml`
- `permissions.toml`
- `config.schema.json`
- `implementation/`

运行时私有数据目录由平台分配，不写入源码目录。

## 2. metadata.toml

`metadata.toml` 负责描述：

- `skill.id`
- `skill.title`
- `skill.purpose`
- `skill.version`
- `skill.author`
- `skill.runtime`
- `skill.execution_profile`
- `skill.implementation_kind`
- `skill.entry`
- `skill.validation`
- `skill.source_kind`
- `skill.status`

以及：

- `route.description`
- `route.labels`
- `route.examples`
- `inputs`
- `outputs`

最小示例：

```toml
[skill]
id = "local_text_file_read"
title = "Local Text File Read Skill"
purpose = "读取允许目录内的文本文件内容。"
runtime = "python"
execution_profile = "python-default"
implementation_kind = "local_module"
entry = "runner/main.py"
validation = "tests/validate.py"
source_kind = "native"
status = "published"

[route]
description = "读取用户文件目录中的文本文件内容。"
labels = ["local_text_file_read", "local_file_access"]
examples = ["读取 local/user_files/notes.txt 的内容"]

[inputs]
type = "object"
required = ["path"]

[inputs.properties.path]
type = "string"
description = "优先使用 local/user_files/ 内路径；若超出该安全区，将触发宿主机文件访问审核。"

[outputs]
type = "object"
required = ["ok"]

[outputs.properties.ok]
type = "boolean"
```

## 3. permissions.toml

`permissions.toml` 负责描述 skill 的权限意图。

当前主要支持三类：

- `host_access`
- `network_access`
- `python_dependency_access`

### 3.1 host_access

用于声明宿主机文件访问意图。

示例：

```toml
[[host_access]]
field = "path"
mode = "read"
policy = "user_files"
target = "implementation/inputs/requested_file.txt"
required = true
```

字段说明：

- `field`
  来自 skill 输入中的字段名
- `mode`
  当前建议只使用 `read`
- `policy`
  当前受控目录策略名
- `target`
  绑定后在 skill 工作区中的目标路径
- `required`
  是否为必需绑定

### 3.2 network_access

用于声明网络访问意图。

示例：

```toml
[[network_access]]
profile = "weather"
hosts = ["api.open-meteo.com", "geocoding-api.open-meteo.com"]
methods = ["GET"]
timeout_seconds = 15
max_response_bytes = 262144
```

### 3.3 python_dependency_access

用于声明对受控本机 Python 依赖环境的访问意图。

示例：

```toml
[[python_dependency_access]]
profile = "science-stack"
```

注意：

- `permissions.toml` 是权限意图声明，不是最终授权结果。
- 平台会对其做规则化投影，再由 `PermissionEngine` 判定是否允许。

## 4. config.schema.json

`config.schema.json` 用于描述 skill 的用户可配置项。

最小示例：

```json
{
  "type": "object",
  "properties": {
    "defaultEncoding": {
      "type": "string",
      "default": "utf-8",
      "description": "默认文本编码"
    }
  },
  "required": []
}
```

它的职责是：

- 描述配置字段
- 支持控制面生成配置表单

它不负责：

- skill 元数据
- 权限声明
- 实现代码

## 5. implementation/

`implementation/` 存放 skill 的真实实现：

- 入口文件
- 模块代码
- 测试与验证脚本
- 可选 `requirements.txt`

示例：

```text
implementation/
  runner/
    main.py
  tests/
    validate.py
  requirements.txt
```

约束：

- `entry` 和 `validation` 必须位于 `implementation/` 内
- 不允许使用逃逸路径

## 6. requirements.txt

`requirements.txt` 可以作为原生 skill 的可选配套文件存在。

它只表示：

- 依赖声明
- 风险提示
- 本机 Python 环境需求线索

它不表示：

- 自动安装
- 自动授权
- 自动升级宿主机权限

## 7. 平台内部解析

平台会通过以下模块解析 skill：

- `SkillMetadataLoader`
- `SkillPermissionLoader`
- `SkillProjector`

解析后会形成：

- `runtime_projection`
- `permission_projection`
- `validation_projection`
- `catalog_projection`

这些 projection 只在平台内部使用，不重新暴露成作者侧重协议。

## 8. 外部 Skill

外部 skill 不使用本规范进入原生 skill runtime。

平台当前对外部 skill 只做：

- 发现
- 展示
- 每次调用前审批

不做：

- 强协议兼容
- 自动归一化
- 自动发布

## 9. 当前默认安全区

宿主机文件默认直通安全区固定为：

- `local/user_files/`

原生 skill 若声明 `host_access`，默认只应围绕该安全区设计。

若用户显式提供该安全区之外的路径：

- 平台不会默认直通访问
- 会创建宿主机文件访问审核请求
- 审核通过后，用户需要重新发起该次读取或绑定操作
