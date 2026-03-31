from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..shared import settings


@dataclass(frozen=True)
class ToolProtocolSpec:
    id: str
    label: str
    description: str
    routing_description: str
    runtime_mode: str
    default_profile: str
    allowed_profiles: tuple[str, ...]
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    scene_exposed: bool = True
    host_operations: tuple[str, ...] = ()
    workspace_contract: dict[str, Any] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    compatible_surfaces: tuple[str, ...] = ("scene_tool", "native_skill/v1", "SKILL.md-project")
    risk_level: str = "low"
    read_only: bool = True
    destructive: bool = False
    concurrency_safe: bool = True
    needs_network: bool = False
    observability: dict[str, Any] = field(default_factory=dict)
    result_projection: dict[str, Any] = field(default_factory=dict)

    def to_capability_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.id,
            "kind": "tool",
            "description": self.description,
            "routingDescription": self.routing_description or self.description,
            "inputSchema": self.input_schema,
            "runtimeMode": self.runtime_mode,
            "hostOperations": list(self.host_operations),
            "workspaceContract": self.workspace_contract,
            "compatibleSurfaces": list(self.compatible_surfaces),
            "riskLevel": self.risk_level,
            "readOnly": self.read_only,
            "destructive": self.destructive,
            "concurrencySafe": self.concurrency_safe,
            "needsNetwork": self.needs_network,
            "observability": self.observability,
            "resultProjection": self.result_projection,
        }

    def to_contract_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "runtimeMode": self.runtime_mode,
            "defaultProfile": self.default_profile,
            "allowedProfiles": list(self.allowed_profiles),
            "inputSchema": self.input_schema,
            "outputSchema": self.output_schema,
            "hostOperations": list(self.host_operations),
            "workspaceContract": self.workspace_contract,
            "notes": list(self.notes),
            "compatibleSurfaces": list(self.compatible_surfaces),
            "riskLevel": self.risk_level,
            "readOnly": self.read_only,
            "destructive": self.destructive,
            "concurrencySafe": self.concurrency_safe,
            "needsNetwork": self.needs_network,
            "observability": self.observability,
            "resultProjection": self.result_projection,
        }


class ToolProtocolRegistry:
    def __init__(self, specs: list[ToolProtocolSpec]) -> None:
        self._specs = {spec.id: spec for spec in specs}

    def get(self, tool_id: str | None) -> ToolProtocolSpec | None:
        if not tool_id:
            return None
        return self._specs.get(str(tool_id).strip())

    def require(self, tool_id: str) -> ToolProtocolSpec:
        spec = self.get(tool_id)
        if not spec:
            raise KeyError(f"Tool protocol not found: {tool_id}")
        return spec

    def list_specs(self) -> list[ToolProtocolSpec]:
        return list(self._specs.values())

    def list_scene_specs(self) -> list[ToolProtocolSpec]:
        return [spec for spec in self.list_specs() if spec.scene_exposed]

    def list_contracts(self) -> list[dict[str, Any]]:
        return [spec.to_contract_dict() for spec in self.list_specs()]


def build_tool_protocol_registry() -> ToolProtocolRegistry:
    python_profile = settings.scene_default_profile
    browser_profile = settings.scene_browser_profile
    return ToolProtocolRegistry(
        [
            ToolProtocolSpec(
                id="memory_recall",
                label="长期记忆检索",
                description="检索当前用户的长期记忆，用于回忆稳定偏好、历史决策和长期项目背景。",
                routing_description="当用户在问之前说过什么、长期偏好、历史决策或项目背景时，优先检索长期记忆而不是直接猜测。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "要检索的长期记忆查询。"},
                        "limit": {"type": "integer", "default": 3},
                    },
                    "required": ["query"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "query": {"type": "string"},
                        "count": {"type": "integer"},
                        "recalledMemories": {"type": "array"},
                    },
                    "required": ["ok", "query"],
                },
                scene_exposed=False,
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("是否真正检索由路由模型自主决定。",),
                result_projection={"primaryField": "recalledMemories"},
            ),
            ToolProtocolSpec(
                id="memory_write",
                label="长期记忆写入",
                description="把稳定偏好、长期事实、长期决策和工作流偏好写入长期记忆。",
                routing_description="当用户表达需要长期保存的偏好、习惯、项目背景或明确决策时，写入结构化长期记忆。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "description": "preference / project_fact / decision / workflow / finding"},
                        "title": {"type": "string", "description": "这条长期记忆的简短标题。"},
                        "content": {"type": "string", "description": "结构化、压缩后的长期记忆内容。"},
                        "summary": {"type": "string", "description": "更短的概览摘要。"},
                        "confidence": {"type": "number", "default": 0.8},
                    },
                    "required": ["content"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "item": {"type": "object"},
                    },
                    "required": ["ok"],
                },
                scene_exposed=False,
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("写入内容应为结构化摘要，不应直接照搬整段原始对话。",),
                read_only=False,
                destructive=False,
                concurrency_safe=False,
                result_projection={"primaryField": "item"},
            ),
            ToolProtocolSpec(
                id="weather_query",
                label="天气查询",
                description="通过 Neo 沙盒访问公开天气 API，返回指定地点的实时天气。",
                routing_description="查询指定城市或地点的实时天气，适合天气、气温、风速等事实性问题。",
                runtime_mode="python_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {"location": {"type": "string", "description": "城市或地点名称。"}},
                    "required": ["location"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "location": {"type": "string"},
                        "weather": {"type": "string"},
                        "temperature": {"type": "string"},
                        "windSpeed": {"type": "string"},
                    },
                    "required": ["ok"],
                },
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("适合轻量实时天气查询。",),
                needs_network=True,
                observability={"stream": "tool.weather_query"},
                result_projection={"primaryField": "reply_text"},
            ),
            ToolProtocolSpec(
                id="http_fetch",
                label="网页抓取",
                description="通过 DDGS 直接抓取指定 URL，并提取网页正文或原始内容。",
                routing_description="给定明确 URL 后抓取网页正文或原始内容，适合网页内容阅读、页面信息核对和站点内容问答。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "需要抓取的 URL。"},
                        "timeoutSeconds": {"type": "integer", "default": 15},
                        "maxBytes": {"type": "integer", "default": 65536},
                        "format": {
                            "type": "string",
                            "description": "DDGS.extract 输出格式：text_markdown / text_plain / text_rich / text / content。",
                            "default": "text_markdown",
                        },
                    },
                    "required": ["url"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "url": {"type": "string"},
                        "statusCode": {"type": "integer"},
                        "contentType": {"type": "string"},
                        "content": {"type": "string"},
                        "format": {"type": "string"},
                    },
                    "required": ["ok"],
                },
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("这是直接 URL 内容提取接口，不等同于搜索引擎。", "底层使用 DDGS.extract。"),
                needs_network=True,
                observability={"stream": "tool.http_fetch"},
                result_projection={"primaryField": "content"},
            ),
            ToolProtocolSpec(
                id="web_search",
                label="联网搜索",
                description="通过 DDGS 文本搜索聚合器返回前几条联网搜索结果。",
                routing_description="按关键词联网搜索公开网页，适合最新信息、资料查询、相关新闻和资料候选来源发现。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "搜索关键词。"},
                        "maxResults": {"type": "integer", "default": 5},
                        "backend": {"type": "string", "default": "auto", "description": "DDGS 搜索后端，如 auto / duckduckgo / brave / bing。"},
                        "region": {"type": "string", "default": "cn-zh"},
                        "safesearch": {"type": "string", "default": "moderate"},
                        "timelimit": {"type": "string", "description": "可选时间限制，如 d / w / m。"},
                        "timeoutSeconds": {"type": "integer", "default": 20},
                    },
                    "required": ["query"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "query": {"type": "string"},
                        "backend": {"type": "string"},
                        "region": {"type": "string"},
                        "results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "title": {"type": "string"},
                                    "url": {"type": "string"},
                                    "snippet": {"type": "string"},
                                },
                            },
                        },
                    },
                    "required": ["ok", "query"],
                },
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("适合最新信息检索入口。", "底层使用 DDGS.text。"),
                needs_network=True,
                observability={"stream": "tool.web_search"},
                result_projection={"primaryField": "results"},
            ),
            ToolProtocolSpec(
                id="file_read_text",
                label="本地文件读取",
                description="读取本地文本文件内容；默认直通安全区是 local/user_files/，该目录外路径需要审核。",
                routing_description="读取本地文本文件内容，适合查看 txt、md、json、log 等文件文本；优先使用 local/user_files/ 路径。",
                runtime_mode="python_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "local/user_files/ 内路径，或需要审核的宿主机路径。"}},
                    "required": ["path"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "path": {"type": "string"},
                        "encoding": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["ok"],
                },
                host_operations=("stage_host_file_readonly",),
                workspace_contract={"inputs": ["inputs/<filename>"], "outputs": [], "stdout": "json"},
                notes=("读取通过控制面复制进 workspace 的只读文本文件。",),
                observability={"stream": "tool.file_read_text"},
                result_projection={"primaryField": "content"},
            ),
            ToolProtocolSpec(
                id="file_write_text",
                label="本地文件写入",
                description="向本地文件写入文本内容，支持覆盖或追加；默认直通安全区是 local/user_files/，该目录外路径需要审核。",
                routing_description="向本地文件写入或追加文本，适合保存内容、更新文档、写配置文件；优先使用 local/user_files/ 路径。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "目标文件路径；local/user_files/ 内可直通，其余路径需要审核。"},
                        "content": {"type": "string", "description": "要写入的文本内容。"},
                        "append": {"type": "boolean", "default": False},
                        "createParents": {"type": "boolean", "default": False},
                        "encoding": {"type": "string", "default": "utf-8"},
                    },
                    "required": ["path", "content"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "path": {"type": "string"},
                        "bytesWritten": {"type": "integer"},
                        "appended": {"type": "boolean"},
                    },
                    "required": ["ok"],
                },
                host_operations=("host_file_write_text",),
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("目前由控制面直接在宿主机完成写入。",),
                risk_level="medium",
                read_only=False,
                destructive=True,
                concurrency_safe=False,
                observability={"stream": "tool.file_write_text"},
                result_projection={"primaryField": "bytesWritten"},
            ),
            ToolProtocolSpec(
                id="directory_list",
                label="目录列表",
                description="列出本地目录下的文件和子目录摘要；默认直通安全区是 local/user_files/，该目录外路径需要审核。",
                routing_description="列出目录内容和文件摘要，适合查看文件夹里有什么、浏览目录结构；未指定时默认查看 local/user_files/。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "目录路径；local/user_files/ 内可直通，其余路径需要审核。"},
                        "recursive": {"type": "boolean", "default": False},
                        "includeHidden": {"type": "boolean", "default": False},
                        "maxEntries": {"type": "integer", "default": 50},
                    },
                    "required": ["path"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "path": {"type": "string"},
                        "entries": {"type": "array"},
                    },
                    "required": ["ok"],
                },
                host_operations=("host_directory_list",),
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("适合作为文件浏览和路径确认的基础工具。",),
                observability={"stream": "tool.directory_list"},
                result_projection={"primaryField": "entries"},
            ),
            ToolProtocolSpec(
                id="file_stat",
                label="文件信息",
                description="读取本地文件或目录的类型、大小和修改时间等元数据；默认直通安全区是 local/user_files/，该目录外路径需要审核。",
                routing_description="读取文件或目录的存在性、大小、修改时间等元数据，适合查看文件属性；优先使用 local/user_files/ 路径。",
                runtime_mode="host_controlled_json",
                default_profile=python_profile,
                allowed_profiles=(python_profile,),
                input_schema={
                    "type": "object",
                    "properties": {"path": {"type": "string", "description": "文件或目录路径；local/user_files/ 内可直通，其余路径需要审核。"}},
                    "required": ["path"],
                },
                output_schema={
                    "type": "object",
                    "properties": {
                        "ok": {"type": "boolean"},
                        "path": {"type": "string"},
                        "exists": {"type": "boolean"},
                        "kind": {"type": "string"},
                        "sizeBytes": {"type": "integer"},
                        "modifiedAt": {"type": "string"},
                    },
                    "required": ["ok", "path", "exists"],
                },
                host_operations=("host_file_stat",),
                workspace_contract={"inputs": [], "outputs": [], "stdout": "json"},
                notes=("用于后续文件工具链决策和安全确认。",),
                observability={"stream": "tool.file_stat"},
                result_projection={"primaryField": "kind"},
            ),
            ToolProtocolSpec(
                id="browser_exec",
                label="浏览器操作",
                description="调用 Neo 浏览器能力执行网页自动化指令。",
                routing_description="执行浏览器自动化命令，适合页面操作、点击、输入和站点自动化流程。",
                runtime_mode="browser_exec",
                default_profile=browser_profile,
                allowed_profiles=(browser_profile,),
                input_schema={
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "单条浏览器指令。"},
                        "commands": {"type": "array", "items": {"type": "string"}, "description": "批量浏览器指令。"},
                    },
                },
                output_schema={
                    "type": "object",
                    "properties": {"ok": {"type": "boolean"}, "output": {"type": "string"}, "results": {"type": "array"}},
                    "required": ["ok"],
                },
                workspace_contract={"inputs": [], "outputs": [], "stdout": "browser-response"},
                notes=("仅在 browser-python profile 下可用。",),
                risk_level="high",
                read_only=False,
                destructive=False,
                concurrency_safe=False,
                needs_network=True,
                observability={"stream": "tool.browser_exec"},
                result_projection={"primaryField": "output"},
            ),
        ]
    )
