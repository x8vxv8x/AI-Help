from __future__ import annotations

from typing import Any


class SceneFeedbackService:
    def __init__(self, intel: Any, memory: Any) -> None:
        self.intel = intel
        self.memory = memory

    def capture_feedback(self, session: dict[str, Any], message: str, context: dict[str, Any]) -> dict[str, Any] | None:
        issue_type = self._detect_issue_type(message)
        if not issue_type:
            return None
        title_map = {
            "context_loss": "场景缺陷反馈：上下文传递",
            "memory_loss": "场景缺陷反馈：记忆保持",
            "tool_failure": "场景缺陷反馈：工具调用",
            "skill_issue": "场景缺陷反馈：技能可用性",
            "mcp_issue": "场景缺陷反馈：MCP 适配",
            "general_issue": "场景缺陷反馈：一般问题",
        }
        issue_state = self.memory.issue_state(session)
        fingerprint = f'{issue_type}:{message.strip().lower()}'
        if issue_state.get("lastIssueFingerprint") == fingerprint:
            return None
        summary = "\n".join(
            [
                f'问题类型：{issue_type}',
                f'会话：{session.get("id")}',
                f'最近上下文：{context["summary"]}',
                f'用户原话：{message.strip()}',
            ]
        )
        intel = self.intel.create(
            {
                "title": title_map.get(issue_type, title_map["general_issue"]),
                "summary": summary,
                "source": "Scene Kernel 自动回流",
                "category": issue_type,
                "relevance": "高" if issue_type in {"context_loss", "memory_loss", "tool_failure"} else "中",
            }
        )
        self.memory.record_issue(session, issue_type=issue_type, fingerprint=fingerprint, intel_id=intel["id"])
        return intel

    def record_capability_gap(
        self,
        session: dict[str, Any],
        message: str,
        context: dict[str, Any],
        analysis: dict[str, Any],
        missing_skills: list[str],
    ) -> dict[str, Any]:
        issue_state = self.memory.issue_state(session)
        fingerprint = f'missing_skill:{",".join(missing_skills)}:{message.strip().lower()}'
        if issue_state.get("lastIssueFingerprint") == fingerprint:
            existing_intel_id = issue_state.get("lastCapturedIntelId")
            existing = self.intel.get(existing_intel_id) if existing_intel_id else None
            if existing:
                return existing

        summary = "\n".join(
            [
                "问题类型：missing_skill",
                f'缺失能力：{", ".join(missing_skills)}',
                f'分析摘要：{analysis.get("summary") or "未提供"}',
                f'推断意图：{analysis.get("intent") or "unknown"}',
                f'能力清单：{self._format_required_capabilities(analysis.get("requiredCapabilities"))}',
                f'会话：{session.get("id")}',
                f'最近上下文：{context["summary"]}',
                f'用户原话：{message.strip()}',
            ]
        )
        intel = self.intel.create(
            {
                "title": analysis.get("gapTitle") or f'场景能力缺口：{", ".join(missing_skills)}',
                "summary": f'{analysis.get("gapSummary") or ""}\n{summary}'.strip(),
                "source": "Scene Kernel 能力缺口识别",
                "category": "missing_skill",
                "relevance": "高",
                "metadata": {
                    "intent": analysis.get("intent"),
                    "summary": analysis.get("summary"),
                    "missingCapabilities": missing_skills,
                    "requiredCapabilities": analysis.get("requiredCapabilities"),
                    "triggerExamples": [message.strip()],
                    "gapTitle": analysis.get("gapTitle"),
                    "gapSummary": analysis.get("gapSummary"),
                },
            }
        )
        self.memory.record_issue(
            session,
            issue_type="missing_skill",
            fingerprint=fingerprint,
            intel_id=intel["id"],
            missing_skills=missing_skills,
        )
        return intel

    def missing_skill_reply(self, skills: list[str], analysis_summary: str | None) -> str:
        skill_labels = {
            "web_search": "联网搜索",
            "web_fetch": "网页抓取",
            "file_reader": "文件读取",
            "local_file_access": "本地文件访问",
            "本地文件读取": "本地文件读取",
            "code_runner": "代码执行",
            "desktop_app_launch": "桌面软件启动",
            "browser_control": "浏览器控制",
        }
        labels = [skill_labels.get(skill, skill) for skill in skills]
        lines = [f'当前场景核还不具备这些能力：{", ".join(labels)}。']
        if analysis_summary:
            lines.append(f"结构化分析：{analysis_summary}")
        lines.append("这次我不会假装已经完成，而是已将它记录为能力缺口并回流到情报池。")
        lines.append("后续可以把它转成任务，再补成正式 skill。")
        return "\n".join(lines)

    def apply_fallback_memory_write(self, session: dict[str, Any], message: str, route_name: str, used_tool: str | None) -> None:
        if route_name == "use_tool" and used_tool == "memory_write":
            return
        self.memory.maybe_fallback_write(session, message)

    def _detect_issue_type(self, message: str) -> str | None:
        text = message.lower()
        if any(key in text for key in ["上下文断", "上下文丢", "前文没接上", "串台", "上下文没了"]):
            return "context_loss"
        if any(key in text for key in ["记忆丢", "失忆", "忘了前面", "记不住", "你忘了"]):
            return "memory_loss"
        if any(key in text for key in ["工具调用失败", "工具报错", "调用失败", "执行失败", "插件报错"]):
            return "tool_failure"
        if any(key in text for key in ["skill", "技能失效", "技能不可用", "技能有问题"]):
            return "skill_issue"
        if "mcp" in text:
            return "mcp_issue"
        if any(key in text for key in ["报错", "有问题", "不对劲", "不稳定", "失败"]):
            return "general_issue"
        return None

    def _format_required_capabilities(self, values: Any) -> str:
        if not isinstance(values, list) or not values:
            return "未提供"
        parts: list[str] = []
        for item in values:
            if isinstance(item, dict):
                label = str(item.get("label") or "").strip() or "unknown"
                kind = str(item.get("kind") or "unknown").strip()
                reason = str(item.get("reason") or "未说明").strip()
                available = "available" if item.get("available") else "missing"
                parts.append(f"{label} ({kind}, {available}) - {reason}")
            else:
                parts.append(str(item))
        return " | ".join(parts)
