from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
TASKS_DIR = DATA_DIR / "tasks"
RUNS_DIR = DATA_DIR / "runs"
INTEL_DIR = DATA_DIR / "intel"
PROVIDER_SETTINGS_PATH = DATA_DIR / "provider_settings.json"
RUNTIME_DIR = ROOT_DIR / "runtime"
WORKSPACES_DIR = RUNTIME_DIR / "workspaces"
PUBLIC_DIR = ROOT_DIR / "public"

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

SANDBOX_PROFILES = {
    "read_only": {
        "id": "read_only",
        "label": "只读",
        "description": "只能查看运行时信息和工作区内容。",
        "allowed_actions": ["inspect_python_runtime", "list_workspace"],
        "network": "禁网",
        "writes": False,
    },
    "restricted": {
        "id": "restricted",
        "label": "受限执行",
        "description": "可以读取运行时元数据，并在自己的工作区内写实验记录。",
        "allowed_actions": [
            "inspect_python_runtime",
            "inspect_project_runtime",
            "list_workspace",
            "write_experiment_note",
        ],
        "network": "白名单联网",
        "writes": True,
    },
    "approved": {
        "id": "approved",
        "label": "审批执行",
        "description": "为后续高信任度和人工审批后的操作预留。",
        "allowed_actions": [
            "inspect_python_runtime",
            "inspect_project_runtime",
            "list_workspace",
            "write_experiment_note",
        ],
        "network": "需审批联网",
        "writes": True,
    },
}

SKILLS = [
    {
        "id": "fetch_release_notes",
        "name": "抓取发布说明",
        "category": "intel",
        "description": "从白名单来源收集版本发布信息。",
        "permissionLevel": "read_only",
    },
    {
        "id": "fetch_official_docs",
        "name": "抓取官方文档",
        "category": "intel",
        "description": "获取官方文档更新，供后续比对。",
        "permissionLevel": "read_only",
    },
    {
        "id": "create_experiment_workspace",
        "name": "创建实验工作区",
        "category": "sandbox",
        "description": "为实现试验准备独立工作区。",
        "permissionLevel": "restricted",
    },
    {
        "id": "run_sandbox_probe",
        "name": "运行沙箱探针",
        "category": "sandbox",
        "description": "在选定沙箱内执行安全探测。",
        "permissionLevel": "restricted",
    },
    {
        "id": "generate_comparison_report",
        "name": "生成对比报告",
        "category": "verification",
        "description": "汇总当前方案与候选方案的差异。",
        "permissionLevel": "read_only",
    },
]

PROVIDER_CATALOG = [
    {
        "id": "deepseek",
        "label": "DeepSeek",
        "type": "openai-compatible",
        "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
        "envKey": "DEEPSEEK_API_KEY",
        "baseUrl": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        "apiKeyRequired": True,
    },
    {
        "id": "local",
        "label": "本地模型连接",
        "type": "openai-compatible",
        "model": os.getenv("LOCAL_MODEL", "local-model"),
        "envKey": None,
        "baseUrl": os.getenv("LOCAL_BASE_URL", "http://127.0.0.1:11434/v1"),
        "apiKeyRequired": False,
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "type": "openai",
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "envKey": "OPENAI_API_KEY",
        "baseUrl": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "apiKeyRequired": True,
    },
    {
        "id": "anthropic",
        "label": "Anthropic",
        "type": "anthropic",
        "model": os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
        "envKey": "ANTHROPIC_API_KEY",
        "baseUrl": os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1"),
        "apiKeyRequired": True,
    },
    {
        "id": "google",
        "label": "Google",
        "type": "google",
        "model": os.getenv("GOOGLE_MODEL", "gemini-2.0-flash"),
        "envKey": "GOOGLE_API_KEY",
        "baseUrl": os.getenv("GOOGLE_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"),
        "apiKeyRequired": True,
    },
    {
        "id": "openai_compatible",
        "label": "兼容 OpenAI",
        "type": "openai-compatible",
        "model": os.getenv("OPENAI_COMPATIBLE_MODEL", "custom-model"),
        "envKey": "OPENAI_COMPATIBLE_API_KEY",
        "baseUrl": os.getenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:8000/v1"),
        "apiKeyRequired": True,
    },
]

DEFAULT_INTEL_EVENTS = [
    {
        "title": "跟进 Agent 框架状态图工作流",
        "summary": "关注多 Agent 框架中 supervisor、state graph 和可恢复执行的实现趋势。",
        "source": "手动录入模板",
        "category": "Agent 框架",
        "relevance": "高",
        "status": "new",
    },
    {
        "title": "观察模型路由与多提供商切换策略",
        "summary": "评估不同模型在成本、时延和稳定性上的取舍，准备后续 provider 路由实验。",
        "source": "手动录入模板",
        "category": "模型路由",
        "relevance": "中",
        "status": "new",
    },
]
