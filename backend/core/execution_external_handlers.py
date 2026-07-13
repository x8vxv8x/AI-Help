from __future__ import annotations

from typing import Any

from ..shared import settings
from .capabilities import CapabilityRequest
from .execution_handler_base import HandlerBase
from .tool_scripts import weather_query_script


class ExternalCapabilityHandlers(HandlerBase):
    def weather_query(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        location = str(request.payload.get("location") or request.payload.get("city") or request.payload.get("query") or "").strip()
        if not location:
            return {"ok": False, "error": "missing location", "reply_text": "天气查询需要一个明确地点。"}
        return self.run_json_tool(
            decision.profile_id or settings.scene_default_profile,
            "weather_query",
            weather_query_script(),
            {"location": location},
            timeout=35,
        )

    def http_fetch(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        url = str(request.payload.get("url") or "").strip()
        if not url:
            return {"ok": False, "error": "missing url", "reply_text": "网页抓取需要提供 URL。"}
        timeout_seconds = max(3, min(60, int(request.payload.get("timeoutSeconds") or 15)))
        max_bytes = max(512, min(1_000_000, int(request.payload.get("maxBytes") or 65536)))
        output_format = str(request.payload.get("format") or request.payload.get("fmt") or "text_markdown").strip() or "text_markdown"
        allowed_formats = {"text_markdown", "text_plain", "text_rich", "text", "content"}
        if output_format not in allowed_formats:
            return {
                "ok": False,
                "error": "invalid_format",
                "reply_text": f"网页抓取 format 只支持：{', '.join(sorted(allowed_formats))}。",
            }
        try:
            extracted = self.new_ddgs(timeout_seconds).extract(url=url, fmt=output_format)
            raw_content = extracted.get("content")
            text = raw_content.decode("utf-8", errors="replace") if isinstance(raw_content, bytes) else str(raw_content or "")
            text = self.truncate_text_by_bytes(text, max_bytes)
            content_type = {
                "text_markdown": "text/markdown; charset=utf-8",
                "text_plain": "text/plain; charset=utf-8",
                "text_rich": "text/plain; charset=utf-8",
                "text": "text/html; charset=utf-8",
                "content": "application/octet-stream",
            }.get(output_format, "text/plain; charset=utf-8")
            return {
                "ok": True,
                "url": str(extracted.get("url") or url),
                "statusCode": 200,
                "contentType": content_type,
                "content": text,
                "format": output_format,
                "reply_text": f"已抓取并提取 {url}，格式 {output_format}，返回 {len(text)} 个字符。",
            }
        except Exception as error:
            return {"ok": False, "error": type(error).__name__, "reply_text": f"网页抓取失败：{error}"}

    def web_search(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        query = str(request.payload.get("query") or request.payload.get("keyword") or request.payload.get("q") or "").strip()
        if not query:
            return {"ok": False, "error": "missing query", "reply_text": "联网搜索需要 query。"}
        max_results = max(1, min(10, int(request.payload.get("maxResults") or 5)))
        backend = str(request.payload.get("backend") or "auto").strip() or "auto"
        region = str(request.payload.get("region") or "cn-zh").strip() or "cn-zh"
        safesearch = str(request.payload.get("safesearch") or "moderate").strip() or "moderate"
        timelimit = str(request.payload.get("timelimit") or "").strip() or None
        timeout_seconds = max(3, min(60, int(request.payload.get("timeoutSeconds") or 20)))
        try:
            raw_results = self.new_ddgs(timeout_seconds).text(
                query,
                max_results=max_results,
                backend=backend,
                region=region,
                safesearch=safesearch,
                timelimit=timelimit,
            )
        except Exception as error:
            return {"ok": False, "error": type(error).__name__, "query": query, "reply_text": f"联网搜索失败：{error}"}

        results: list[dict[str, str]] = []
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = str(item.get("href") or item.get("url") or "").strip()
            snippet = str(item.get("body") or item.get("description") or "").strip()
            if not url:
                continue
            results.append({"title": title or url, "url": url, "snippet": snippet})
            if len(results) >= max_results:
                break
        if not results:
            return {"ok": False, "error": "no_results", "query": query, "reply_text": f"没有找到与 {query} 相关的搜索结果。"}

        lines = [f"已为你搜索“{query}”，前 {len(results)} 条结果："]
        for index, item in enumerate(results, start=1):
            summary = f"{index}. {item['title']}\n{item['url']}"
            if item.get("snippet"):
                summary += f"\n{item['snippet']}"
            lines.append(summary)
        return {
            "ok": True,
            "query": query,
            "backend": backend,
            "region": region,
            "results": results,
            "reply_text": "\n\n".join(lines),
        }

    def browser_exec(self, request: CapabilityRequest, decision: Any) -> dict[str, Any]:
        command = str(request.payload.get("command") or "").strip()
        commands = request.payload.get("commands")
        normalized_commands = [str(item).strip() for item in commands] if isinstance(commands, list) else []
        normalized_commands = [item for item in normalized_commands if item]
        if not command and not normalized_commands:
            return {"ok": False, "error": "missing browser command", "reply_text": "浏览器工具需要 command 或 commands。"}
        if normalized_commands:
            result = self.owner.execution.run_browser_commands(
                normalized_commands,
                timeout=int(request.payload.get("timeoutSeconds") or 60),
                profile_id=decision.profile_id or settings.scene_browser_profile,
            )
            if result.get("ok"):
                result["reply_text"] = f'浏览器批量执行完成，共 {len(result.get("results") or [])} 步。'
            return result
        result = self.owner.execution.run_browser_command(
            command,
            timeout=int(request.payload.get("timeoutSeconds") or 60),
            profile_id=decision.profile_id or settings.scene_browser_profile,
        )
        if result.get("ok"):
            result["reply_text"] = str(result.get("output") or "浏览器指令执行完成。").strip() or "浏览器指令执行完成。"
        return result
