from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..core import CapabilityRequest
from ..memory.structured import build_structured_memory_item
from ..shared import settings


class SceneCapabilityService:
    def __init__(self, router: Any, capability_executor: Any) -> None:
        self.router = router
        self.capability_executor = capability_executor

    def run_skill(self, skill_id: str, session: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        if skill_id == "scene_tool_result_answer":
            return self._run_scene_tool_result_answer(session, context)
        if skill_id.startswith("scene_"):
            result = self.capability_executor.execute(
                CapabilityRequest(actor="scene", capability_id=skill_id, payload={"session": session, "context": context})
            )
            return {"reply_text": str(result.get("reply_text") or ""), "tool_events": []}

        skill_manifest = self.capability_executor.skill_runtime.resolve_skill(skill_id)
        payload = self._build_generated_skill_payload(skill_id, skill_manifest, session, context)
        profile_id = str((skill_manifest or {}).get("executionProfile") or settings.scene_default_profile).strip() or settings.scene_default_profile
        result = self.capability_executor.execute(
            CapabilityRequest(
                actor="scene",
                capability_id="scene.skill.execute",
                profile_id=profile_id,
                payload={"skill_id": skill_id, "payload": payload},
                context={"session_id": session.get("id")},
            )
        )
        if isinstance(result, dict) and result.get("ok") is True and "content" in result:
            return {"reply_text": str(result.get("content") or ""), "tool_events": []}
        if isinstance(result, dict) and result.get("state") == "needs_binding":
            error = result.get("error") or {}
            return {"reply_text": f'技能需要先绑定输入资源：{error.get("message") or "请提供可访问的输入资源。"}', "tool_events": []}
        if isinstance(result, dict) and result.get("state") == "needs_approval":
            error = result.get("error") or {}
            message = str(error.get("message") or "审批后可继续执行。")
            request_id = str(error.get("requestId") or "").strip()
            return {
                "reply_text": (
                    f"该技能需要先由主人批准后才能运行：{message}"
                    + (f" 审批单号：{request_id}" if request_id else "")
                ),
                "tool_events": [],
            }
        if isinstance(result, dict) and result.get("ok") is False and isinstance(result.get("error"), dict):
            error = result["error"]
            return {"reply_text": f'技能执行失败：{error.get("code") or "error"} - {error.get("message") or "unknown error"}', "tool_events": []}
        return {"reply_text": json.dumps(result, ensure_ascii=False, indent=2), "tool_events": []}

    def run_tool(
        self,
        tool_id: str,
        tool_arguments: Any,
        session: dict[str, Any],
        context: dict[str, Any],
        message: str,
    ) -> dict[str, Any]:
        result = self._execute_tool(tool_id, tool_arguments, session, context, message)
        if isinstance(result, dict):
            reply_text = str(result.get("reply_text") or "").strip()
            if reply_text:
                return {"reply_text": reply_text, "tool_result": result}
            if result.get("ok") and "content" in result:
                return {"reply_text": str(result.get("content") or ""), "tool_result": result}
        return {"reply_text": json.dumps(result, ensure_ascii=False, indent=2), "tool_result": result}

    def _execute_tool(
        self,
        tool_id: str,
        tool_arguments: Any,
        session: dict[str, Any],
        context: dict[str, Any],
        message: str,
    ) -> dict[str, Any]:
        payload = dict(tool_arguments) if isinstance(tool_arguments, dict) else {}
        if tool_id == "memory_recall":
            if not payload.get("query"):
                payload["query"] = message
            payload["limit"] = max(1, min(5, int(payload.get("limit") or settings.memory_recall_limit)))
        if tool_id == "memory_write":
            structured = build_structured_memory_item(
                message=message,
                context=context,
                item=payload,
                source=str(payload.get("source") or "scene_memory_write_tool"),
            )
            payload.update(structured)
        if tool_id in {"memory_recall", "memory_write"}:
            payload["session"] = session
            payload["context"] = context
        if tool_id == "weather_query" and not payload.get("location"):
            payload["location"] = self._guess_location(message)
        if tool_id == "web_search" and not payload.get("query"):
            payload["query"] = self._guess_search_query(message)
        if tool_id == "http_fetch" and not payload.get("url"):
            payload["url"] = self._guess_url(message)
        if tool_id == "file_read_text" and not payload.get("path"):
            payload["path"] = self._guess_local_path(message, mode="read")
        if tool_id == "file_write_text":
            if not payload.get("path"):
                payload["path"] = self._guess_local_path(message, mode="write")
            if payload.get("content") is None:
                payload["content"] = self._guess_write_content(message)
        if tool_id == "directory_list" and not payload.get("path"):
            payload["path"] = self._guess_local_path(message, mode="list")
        if tool_id == "file_stat" and not payload.get("path"):
            payload["path"] = self._guess_local_path(message, mode="stat")
        result = self.capability_executor.execute(
            CapabilityRequest(
                actor="scene",
                capability_id=tool_id,
                payload=payload,
                context={"session_id": session.get("id"), "message": message, "summary": context.get("summary")},
            )
        )
        return result if isinstance(result, dict) else {"ok": False, "raw": result}

    def _run_scene_tool_result_answer(self, session: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        user_message = self._last_user_message(session).strip()
        if not user_message:
            return {"reply_text": "我没有拿到需要处理的原始问题。", "tool_events": []}
        tool_plan = self._select_grounding_tool(user_message)
        if not tool_plan:
            return {"reply_text": "我暂时无法判断应该使用哪个信息获取工具来回答这个问题。", "tool_events": []}
        tool_id, tool_arguments = tool_plan
        result = self._execute_tool(tool_id, tool_arguments, session, context, user_message)
        if not isinstance(result, dict):
            return {"reply_text": json.dumps(result, ensure_ascii=False, indent=2), "tool_events": []}
        if result.get("ok") is not True:
            return {
                "reply_text": str(result.get("reply_text") or result.get("error") or "外部信息获取失败。"),
                "tool_events": [{"toolId": tool_id, "result": result}],
            }
        return {
            "reply_text": self._synthesize_tool_answer(session, context, user_message, tool_id, result),
            "tool_events": [{"toolId": tool_id, "result": result}],
        }

    def _select_grounding_tool(self, message: str) -> tuple[str, dict[str, Any]] | None:
        url = self._guess_url(message)
        if url:
            return ("http_fetch", {"url": url, "format": "text_markdown"})
        lowered = message.lower()
        if any(token in message for token in ["北京时间", "现在几点", "当前时间", "现在时间"]):
            fetch_url = self._default_fetch_url(message)
            if fetch_url:
                return ("http_fetch", {"url": fetch_url, "format": "text_markdown"})
        if "天气" in message or "weather" in lowered:
            return ("weather_query", {"location": self._guess_location(message)})
        return ("web_search", {"query": self._guess_search_query(message), "maxResults": 5})

    def _synthesize_tool_answer(
        self,
        session: dict[str, Any],
        context: dict[str, Any],
        user_message: str,
        tool_id: str,
        tool_result: dict[str, Any],
    ) -> str:
        provider_id = session.get("providerId") or "deepseek"
        if provider_id == "mock":
            return self._mock_grounded_answer(user_message, tool_id, tool_result)
        tool_excerpt = self._tool_result_excerpt(tool_id, tool_result)
        prompt = "\n".join(
            [
                "请基于下面提供的工具结果回答用户问题。",
                "要求：",
                "1. 只能依据 tool result 回答，不要编造未出现的事实。",
                "2. 如果信息不足，请直接说明工具结果不足以回答。",
                "3. 回答用简洁中文，不要暴露内部路由、skill、tool 等实现细节。",
                f"用户问题：{user_message}",
                f"工具：{tool_id}",
                f"工具结果：{tool_excerpt}",
                f"场景上下文摘要：{context.get('summary') or '无'}",
            ]
        )
        result = self.router.chat(
            provider_id,
            [{"role": "user", "content": prompt}],
            "你是 AI-Help 的工具结果作答技能。严格根据工具结果回答用户，不要扩展到未验证的信息。",
        )
        content = str(result.get("content") or "").strip()
        if content:
            return content
        return self._mock_grounded_answer(user_message, tool_id, tool_result)

    def _mock_grounded_answer(self, user_message: str, tool_id: str, tool_result: dict[str, Any]) -> str:
        if tool_id == "weather_query":
            return str(tool_result.get("reply_text") or "我已经拿到天气结果，但暂时还没整理出可读回答。")
        if tool_id == "http_fetch":
            content = str(tool_result.get("content") or "")
            time_match = re.search(r"(\d{1,2}:\d{2}(?::\d{2})?)", content)
            if any(token in user_message for token in ["北京时间", "现在几点", "当前时间", "现在时间"]) and time_match:
                return f"根据网页内容，现在的北京时间大约是 {time_match.group(1)}。"
            preview = content.strip()
            if not preview:
                return str(tool_result.get("reply_text") or "我已经抓取网页，但没有提取到足够内容。")
            preview = preview[:220]
            return f"根据网页内容，和你问题最相关的信息是：\n{preview}"
        if tool_id == "web_search":
            results = tool_result.get("results") or []
            if isinstance(results, list) and results:
                first = results[0] if isinstance(results[0], dict) else {}
                title = str(first.get("title") or "首条结果").strip()
                snippet = str(first.get("snippet") or "").strip()
                url = str(first.get("url") or "").strip()
                parts = [f"我找到了和你问题最相关的结果：{title}。"]
                if snippet:
                    parts.append(snippet)
                if url:
                    parts.append(url)
                return "\n".join(parts)
            return str(tool_result.get("reply_text") or "我已经完成搜索，但没有拿到可用结果。")
        return str(tool_result.get("reply_text") or json.dumps(tool_result, ensure_ascii=False, indent=2))

    def _tool_result_excerpt(self, tool_id: str, tool_result: dict[str, Any]) -> str:
        if tool_id == "http_fetch":
            payload = {
                "url": tool_result.get("url"),
                "contentType": tool_result.get("contentType"),
                "format": tool_result.get("format"),
                "content": str(tool_result.get("content") or "")[:8000],
            }
            return json.dumps(payload, ensure_ascii=False)
        if tool_id == "web_search":
            return json.dumps(
                {"query": tool_result.get("query"), "backend": tool_result.get("backend"), "results": (tool_result.get("results") or [])[:5]},
                ensure_ascii=False,
            )
        if tool_id == "weather_query":
            return json.dumps(
                {
                    "location": tool_result.get("location"),
                    "weather": tool_result.get("weather"),
                    "temperature": tool_result.get("temperature"),
                    "windSpeed": tool_result.get("windSpeed"),
                    "reply_text": tool_result.get("reply_text"),
                },
                ensure_ascii=False,
            )
        return json.dumps(tool_result, ensure_ascii=False)[:8000]

    def _last_user_message(self, session: dict[str, Any]) -> str:
        for item in reversed(session.get("messages", [])):
            if item.get("role") == "user":
                return str(item.get("content") or "")
        return ""

    def _build_generated_skill_payload(
        self,
        skill_id: str,
        skill_manifest: dict[str, Any] | None,
        session: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        last_user_message = self._last_user_message(session)
        if not isinstance(skill_manifest, dict):
            return {}
        fill_result = self.router.fill_skill_inputs(
            session.get("providerId") or "deepseek",
            skill_manifest,
            last_user_message,
            context,
            hints={"skill_id": skill_id, "session_id": session.get("id"), "user_id": session.get("userId")},
        )
        payload = fill_result.get("inputs") if isinstance(fill_result, dict) else {}
        return payload if isinstance(payload, dict) else {}

    def _guess_location(self, message: str) -> str:
        text = str(message or "").strip()
        for marker in ["天气", "weather"]:
            if marker in text:
                candidate = text.split(marker, 1)[0].strip(" ：:?，,。")
                if candidate:
                    return candidate
        return text

    def _guess_url(self, message: str) -> str:
        for token in str(message or "").split():
            if token.startswith("http://") or token.startswith("https://"):
                return token.strip("，,。)")
        return ""

    def _guess_search_query(self, message: str) -> str:
        text = str(message or "").strip()
        for marker in ["联网搜索", "帮我搜", "搜一下", "查一下最新", "搜索", "search"]:
            if marker in text:
                candidate = text.replace(marker, " ").strip(" ：:?，,。")
                if candidate:
                    return candidate
        return text

    def _default_fetch_url(self, message: str) -> str:
        if any(token in message for token in ["北京时间", "现在几点", "当前时间", "现在时间"]):
            return "http://time.syiban.com/"
        return ""

    def _guess_local_path(self, message: str, *, mode: str) -> str:
        text = str(message or "")
        for token in text.split():
            cleaned = token.strip("，,。\"'")
            normalized = cleaned.replace("\\", "/")
            if len(cleaned) > 2 and (":\\" in cleaned or cleaned.startswith("/")):
                return cleaned
            if normalized.lower().startswith("local/user_files/") or normalized.lower() in {"local/user_files", "user_files", "user_files/"}:
                return cleaned
        if mode == "list":
            if any(token in text for token in ["本地文件目录", "用户文件目录", "user_files", "local/user_files"]):
                return "local/user_files"
            return "local/user_files"
        candidate = self._match_user_file_candidate(text)
        if candidate:
            return candidate
        return ""

    def _match_user_file_candidate(self, message: str) -> str:
        user_files_root = settings.local_dir / "user_files"
        if not user_files_root.exists():
            return ""
        text = str(message or "").strip()
        explicit_filename = self._extract_filename(text)
        candidates: list[Path] = []
        for path in user_files_root.rglob("*"):
            if not path.is_file():
                continue
            if explicit_filename:
                if path.name == explicit_filename or path.stem == explicit_filename:
                    candidates.append(path)
                continue
            if path.stem and path.stem in text:
                candidates.append(path)
        if len(candidates) == 1:
            relative = candidates[0].relative_to(settings.root_dir).as_posix()
            return relative
        return ""

    def _extract_filename(self, text: str) -> str:
        match = re.search(r"([^\s\"'，,。/:\\\\]+\.[A-Za-z0-9]{1,8})", text or "")
        if match:
            return match.group(1).strip()
        return ""

    def _guess_write_content(self, message: str) -> str:
        text = str(message or "").strip()
        for quote_pair in [("“", "”"), ('"', '"'), ("'", "'")]:
            start = text.find(quote_pair[0])
            end = text.find(quote_pair[1], start + 1) if start != -1 else -1
            if start != -1 and end != -1 and end > start:
                content = text[start + 1 : end].strip()
                if content:
                    return content
        for marker in ["写入", "写到", "保存", "内容为", "内容是"]:
            if marker in text:
                candidate = text.split(marker, 1)[-1].strip(" ：:?，,。")
                path = self._guess_local_path(candidate)
                if path:
                    candidate = candidate.replace(path, "").strip(" 到为是：:?，,。")
                if candidate:
                    return candidate
        return ""
