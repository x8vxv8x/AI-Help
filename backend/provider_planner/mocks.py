from __future__ import annotations

import re
from typing import Any


def mock_message(role: str, task: dict[str, Any]) -> str:
    snippets = {
        "scout": f'Tracked candidate "{task["title"]}" and normalized it into a structured event for downstream review.',
        "evaluator": f'Assessed "{task["title"]}" as {task["riskLevel"]} risk and recommend a constrained experiment.',
        "implementer": f'Prepared a lean experiment plan for "{task["title"]}" with one isolated workspace artifact and one runtime probe.',
        "verifier": f'Compared the experiment against the task contract and found it suitable for human review if the runtime probe and artifacts are present.',
    }
    return snippets.get(role, f'Completed {role} step for "{task["title"]}".')


def mock_chat_message(message: str) -> str:
    text = message.strip() or "空消息"
    if "java" in text.lower() and any(marker in text for marker in ["基础类型", "基本类型", "primitive"]):
        return "Java 有 8 个基本类型：byte、short、int、long、float、double、char、boolean。"
    return f"本地模拟回复：已收到“{text}”，当前桥接链路可用。"


def extract_path(text: str) -> str:
    match = re.search(r"[A-Za-z]:\\[^\s\"'，,。]+", text or "")
    if match:
        return match.group(0)
    match = re.search(r"(?:local|user_files)[/\\][^\s\"'，,。]+", text or "", re.IGNORECASE)
    if match:
        return match.group(0)
    match = re.search(r"/[^\s\"'，,。]+", text or "")
    return match.group(0) if match else ""


def extract_quoted_text(text: str) -> str:
    for pattern in [r"“([^”]+)”", r'"([^"]+)"', r"'([^']+)'"]:
        match = re.search(pattern, text or "")
        if match:
            return match.group(1).strip()
    return ""


def routing_capability_prompt_items(available_capabilities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in available_capabilities:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or item.get("id") or "").strip()
        if not label:
            continue
        items.append(
            {
                "id": str(item.get("id") or label).strip(),
                "label": label,
                "kind": str(item.get("kind") or "unknown").strip() or "unknown",
                "routingDescription": str(item.get("routingDescription") or item.get("description") or "").strip(),
                "inputSchema": item.get("inputSchema") if isinstance(item.get("inputSchema"), dict) else {},
            }
        )
    return items


def build_mock_memory_write_arguments(message: str) -> dict[str, Any]:
    text = str(message or "").strip()
    content = text
    for prefix in ["记住：", "记住:", "请记住：", "请记住:", "我的偏好是", "我喜欢", "以后都", "不要再"]:
        if content.startswith(prefix):
            content = content[len(prefix) :].strip() or text
            break
    kind = "preference"
    if any(token in text for token in ["项目", "仓库", "系统背景", "技术栈"]):
        kind = "project_fact"
    elif any(token in text for token in ["决定", "采用", "弃用", "以后用", "以后不用"]):
        kind = "decision"
    title = {
        "preference": "用户长期偏好",
        "project_fact": "项目长期背景",
        "decision": "长期决策",
    }.get(kind, "长期记忆")
    return {
        "kind": kind,
        "title": title,
        "content": content,
        "summary": content[:120],
        "confidence": 0.92 if kind == "preference" else 0.8,
    }


def mock_scene_route(message: str, available_capabilities: list[dict[str, Any]]) -> dict[str, Any]:
    text = (message or "").strip().lower()
    available_labels = {str(item.get("label") or "").strip().lower() for item in available_capabilities}

    if any(key in text for key in ["有哪些skill", "有哪些技能", "技能列表", "skills"]):
        return _skill_route("scene_skill_catalog", "用户在查询当前场景核支持的内置 skills。", 0.98, "需要查看场景核可用技能目录。")
    if any(key in text for key in ["总结一下上下文", "当前上下文", "回顾一下对话"]):
        return _skill_route("scene_context_snapshot", "用户要求查看当前上下文快照。", 0.98, "需要上下文快照技能回顾最近对话。")
    if any(key in text for key in ["之前", "上次", "还记得", "记不记得", "历史", "偏好", "长期记忆", "以前", "昨天"]) and "memory_recall" in available_labels:
        return _tool_route("memory_recall", "用户在询问历史偏好或长期背景，适合先检索长期记忆。", 0.96, "已有长期记忆检索工具。", {"query": message, "limit": 3})
    if any(key in text for key in ["记住", "以后都", "我的偏好", "我喜欢", "不要再"]) and "memory_write" in available_labels:
        return _tool_route("memory_write", "用户在表达需要长期保存的偏好或稳定信息，适合写入长期记忆。", 0.97, "已有长期记忆写入工具。", build_mock_memory_write_arguments(message))
    if any(key in text for key in ["北京时间", "现在几点", "当前时间", "现在时间"]) and "scene_tool_result_answer" in available_labels:
        return _skill_route("scene_tool_result_answer", "用户在询问需要外部实时信息的事实问题，适合先调工具再基于结果作答。", 0.96, "需要先获取外部时间信息，再基于结果回答。")

    if any(key in text for key in ["联网搜索", "帮我搜", "查一下最新", "搜一下最新", "最新模型发布"]):
        query = _cleanup_search_query(message)
        if "scene_tool_result_answer" in available_labels:
            return _skill_route("scene_tool_result_answer", "用户要求外部最新信息并希望得到直接回答，适合由工具结果作答 skill 处理。", 0.96, "需要先联网获取结果，再基于结果回答用户问题。")
        if "web_search" in available_labels:
            return _tool_route("web_search", "用户要求联网搜索最新信息，已有对应本机工具。", 0.95, "已有联网搜索工具。", {"query": query, "maxResults": 5})
        return _gap_route(
            ["web_search"],
            "用户要求联网搜索最新信息。",
            0.95,
            "场景能力缺口：web_search",
            "用户请求联网搜索最新信息，但当前场景核没有可执行的外部搜索能力。",
            [{"label": "web_search", "kind": "capability_gap", "reason": "需要主动联网搜索外部最新信息。", "available": False}],
        )

    if any(key in text for key in ["打开qq", "打开某个软件", "打开软件", "启动软件"]):
        return _gap_route(
            ["desktop_app_launch"],
            "用户要求打开桌面软件。",
            0.95,
            "场景能力缺口：desktop_app_launch",
            "用户请求打开本机软件，但当前场景核没有桌面应用控制能力。",
            [{"label": "desktop_app_launch", "kind": "capability_gap", "reason": "需要直接启动本机桌面软件。", "available": False}],
        )

    if any(key in text for key in ["word转为pdf", "word 转为pdf", "word 转 pdf", "转为pdf", "转成pdf"]):
        return _gap_route(
            ["office_document_read", "word_to_pdf_conversion"],
            "用户要求把 Word 文档转换为 PDF。",
            0.96,
            "场景能力缺口：word_to_pdf_conversion",
            "用户请求将 Word 转换为 PDF，但当前场景核没有文档读取与格式转换能力。",
            [
                {"label": "office_document_read", "kind": "capability_gap", "reason": "需要读取 Office 文档内容或结构。", "available": False},
                {"label": "word_to_pdf_conversion", "kind": "capability_gap", "reason": "需要执行 Word 到 PDF 的文档格式转换。", "available": False},
            ],
        )

    if "天气" in text:
        if "scene_tool_result_answer" in available_labels:
            return _skill_route("scene_tool_result_answer", "用户请求天气信息并希望直接得到答案，适合由工具结果作答 skill 处理。", 0.96, "需要先获取天气结果，再基于结果回答。")
        if "weather_query" in available_labels:
            location = (message or "").replace("天气", "").strip(" ：:?，,。")
            return _tool_route("weather_query", "用户请求查询天气，已有对应本机工具。", 0.95, "已有本机天气查询工具。", {"location": location})
        return _gap_route(
            ["weather_query"],
            "用户请求查询天气，需要联网天气查询能力。",
            0.94,
            "场景能力缺口：weather_query",
            "用户请求查询天气，但当前场景核没有受控联网天气查询 skill。",
            [{"label": "weather_query", "kind": "capability_gap", "reason": "需要受控联网查询天气 API。", "available": False}],
        )

    if any(key in text for key in ["桌面上的", ".txt", ".text", "文本文档", "文件内容"]) and not any(
        key in text for key in ["写入", "写到", "保存到", "保存进", "写文件", "文件信息", "文件大小", "最后修改时间", "目录里", "目录下有什么", "列出目录"]
    ):
        if "file_read_text" in available_labels:
            return _tool_route("file_read_text", "用户请求读取本地文本文件，已有对应本机工具。", 0.96, "已有本地文本文件读取工具。", {})
        return _gap_route(
            ["local_file_access", "本地文件读取"],
            "用户请求读取电脑桌面文件内容。",
            0.97,
            "本地文件读取能力缺失",
            "用户需要读取电脑桌面上的文本文件内容，但当前系统缺乏本地文件访问和读取能力。",
            [{"label": "local_text_file_read", "kind": "capability_gap", "reason": "需要访问并读取本地文本文件内容。", "available": False}],
        )

    if any(key in text for key in ["写入", "写到", "保存到", "保存进", "写文件"]) and "file_write_text" in available_labels:
        return _tool_route(
            "file_write_text",
            "用户请求把文本写入本地文件。",
            0.96,
            "已有本地文本写入工具。",
            {"path": extract_path(message or ""), "content": extract_quoted_text(message or ""), "append": False},
        )

    if any(key in text for key in ["列出目录", "目录里", "文件夹里", "目录下有什么", "看看目录"]) and "directory_list" in available_labels:
        return _tool_route(
            "directory_list",
            "用户请求查看目录内容。",
            0.95,
            "已有目录列表工具。",
            {"path": extract_path(message or ""), "recursive": False, "maxEntries": 50},
        )

    if any(key in text for key in ["文件信息", "文件大小", "最后修改时间", "属性", "stat"]) and "file_stat" in available_labels:
        return _tool_route("file_stat", "用户请求查看文件或目录元数据。", 0.95, "已有文件信息工具。", {"path": extract_path(message or "")})

    if "http://" in text or "https://" in text:
        if "scene_tool_result_answer" in available_labels:
            return _skill_route("scene_tool_result_answer", "用户给出了 URL，并且更像是在询问页面内容，适合先抓取网页再基于结果作答。", 0.97, "需要先抓取页面内容，再回答用户问题。")
        if "http_fetch" in available_labels:
            return _tool_route("http_fetch", "用户给出了 URL，适合直接走本机抓取工具。", 0.96, "已有公开网页抓取工具。", {})

    if "java" in text and any(key in text for key in ["基础类型", "基本类型", "primitive"]):
        return {
            "route": "direct_answer",
            "summary": "这是稳定的编程基础知识，可以直接回答。",
            "confidence": 0.98,
            "answer": "Java 有 8 个基本类型：byte、short、int、long、float、double、char、boolean。其中整数型有 4 个，浮点型有 2 个，字符型和布尔型各 1 个。",
            "toolId": None,
            "toolArguments": {},
            "skillId": None,
            "requiredCapabilities": [{"label": "general_chat", "kind": "core", "reason": "可由模型自身知识直接回答。", "available": True}],
            "missingCapabilities": [],
            "shouldRecordGap": False,
            "gapTitle": None,
            "gapSummary": None,
        }

    return {
        "route": "chat",
        "summary": "普通聊天请求。",
        "confidence": 0.8,
        "answer": "",
        "toolId": None,
        "toolArguments": {},
        "skillId": None,
        "requiredCapabilities": [{"label": "general_chat", "kind": "core", "reason": "需要基础对话能力完成普通聊天。", "available": True}],
        "missingCapabilities": [],
        "shouldRecordGap": False,
        "gapTitle": None,
        "gapSummary": None,
    }


def _cleanup_search_query(message: str) -> str:
    query = (message or "").strip()
    for marker in ["联网搜索", "帮我搜", "查一下最新", "搜一下最新", "搜索"]:
        query = query.replace(marker, " ")
    return query.strip(" ：:?，,。") or (message or "").strip()


def _tool_route(tool_id: str, summary: str, confidence: float, reason: str, tool_arguments: dict[str, Any]) -> dict[str, Any]:
    return {
        "route": "use_tool",
        "summary": summary,
        "confidence": confidence,
        "answer": "",
        "toolId": tool_id,
        "toolArguments": tool_arguments,
        "skillId": None,
        "requiredCapabilities": [{"label": tool_id, "kind": "tool", "reason": reason, "available": True}],
        "missingCapabilities": [],
        "shouldRecordGap": False,
        "gapTitle": None,
        "gapSummary": None,
    }


def _skill_route(skill_id: str, summary: str, confidence: float, reason: str) -> dict[str, Any]:
    return {
        "route": "use_skill",
        "summary": summary,
        "confidence": confidence,
        "answer": "",
        "toolId": None,
        "toolArguments": {},
        "skillId": skill_id,
        "requiredCapabilities": [{"label": skill_id, "kind": "skill", "reason": reason, "available": True}],
        "missingCapabilities": [],
        "shouldRecordGap": False,
        "gapTitle": None,
        "gapSummary": None,
    }


def _gap_route(
    missing_capabilities: list[str],
    summary: str,
    confidence: float,
    gap_title: str,
    gap_summary: str,
    required_capabilities: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "route": "missing_skill",
        "summary": summary,
        "confidence": confidence,
        "answer": "",
        "toolId": None,
        "toolArguments": {},
        "skillId": None,
        "requiredCapabilities": required_capabilities,
        "missingCapabilities": missing_capabilities,
        "shouldRecordGap": True,
        "gapTitle": gap_title,
        "gapSummary": gap_summary,
    }
