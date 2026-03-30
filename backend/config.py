from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
TASKS_DIR = DATA_DIR / "tasks"
RUNS_DIR = DATA_DIR / "runs"
RUNTIME_DIR = ROOT_DIR / "runtime"
WORKSPACES_DIR = RUNTIME_DIR / "workspaces"
PUBLIC_DIR = ROOT_DIR / "public"

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

SANDBOX_PROFILES = {
    "read_only": {
        "id": "read_only",
        "label": "Read Only",
        "description": "Can inspect runtime details and list workspace content.",
        "allowed_actions": ["inspect_python_runtime", "list_workspace"],
        "network": "disabled",
        "writes": False,
    },
    "restricted": {
        "id": "restricted",
        "label": "Restricted",
        "description": "Can inspect runtime metadata and write experiment notes in its workspace.",
        "allowed_actions": [
            "inspect_python_runtime",
            "inspect_project_runtime",
            "list_workspace",
            "write_experiment_note",
        ],
        "network": "allowlist",
        "writes": True,
    },
    "approved": {
        "id": "approved",
        "label": "Approved",
        "description": "Reserved for future high-trust flows and human-approved execution.",
        "allowed_actions": [
            "inspect_python_runtime",
            "inspect_project_runtime",
            "list_workspace",
            "write_experiment_note",
        ],
        "network": "approval_required",
        "writes": True,
    },
}

SKILLS = [
    {
        "id": "fetch_release_notes",
        "name": "Fetch Release Notes",
        "category": "intel",
        "description": "Collect release metadata from allowlisted sources.",
        "permissionLevel": "read_only",
    },
    {
        "id": "fetch_official_docs",
        "name": "Fetch Official Docs",
        "category": "intel",
        "description": "Capture official documentation updates for comparison.",
        "permissionLevel": "read_only",
    },
    {
        "id": "create_experiment_workspace",
        "name": "Create Experiment Workspace",
        "category": "sandbox",
        "description": "Prepare an isolated workspace for implementation trials.",
        "permissionLevel": "restricted",
    },
    {
        "id": "run_sandbox_probe",
        "name": "Run Sandbox Probe",
        "category": "sandbox",
        "description": "Execute safe runtime checks inside the selected sandbox profile.",
        "permissionLevel": "restricted",
    },
    {
        "id": "generate_comparison_report",
        "name": "Generate Comparison Report",
        "category": "verification",
        "description": "Summarize tradeoffs between current and candidate approaches.",
        "permissionLevel": "read_only",
    },
]

PROVIDER_CATALOG = [
    {
        "id": "mock",
        "label": "Offline Mock",
        "type": "mock",
        "model": "local-simulator",
        "envKey": None,
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "type": "openai",
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "envKey": "OPENAI_API_KEY",
        "baseUrl": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
    },
    {
        "id": "anthropic",
        "label": "Anthropic",
        "type": "anthropic",
        "model": os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest"),
        "envKey": "ANTHROPIC_API_KEY",
        "baseUrl": os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1"),
    },
    {
        "id": "google",
        "label": "Google",
        "type": "google",
        "model": os.getenv("GOOGLE_MODEL", "gemini-2.0-flash"),
        "envKey": "GOOGLE_API_KEY",
        "baseUrl": os.getenv("GOOGLE_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"),
    },
    {
        "id": "openai_compatible",
        "label": "OpenAI Compatible",
        "type": "openai-compatible",
        "model": os.getenv("OPENAI_COMPATIBLE_MODEL", "custom-model"),
        "envKey": "OPENAI_COMPATIBLE_API_KEY",
        "baseUrl": os.getenv("OPENAI_COMPATIBLE_BASE_URL", "http://localhost:8000/v1"),
    },
]
