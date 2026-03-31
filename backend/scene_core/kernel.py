from __future__ import annotations

from typing import Any

from ..agent_runtime import HeadlessQueryEngine, KnowledgeOnDemandService, PlanningModeService, SceneAgentLoop
from .message_services import SceneCapabilityService, SceneFeedbackService, ScenePromptService, SceneRouteNormalizer


class SceneKernel:
    def __init__(
        self,
        sessions: Any,
        intel: Any,
        tasks: Any,
        approvals: Any,
        router: Any,
        capability_executor: Any,
        memory: Any,
    ) -> None:
        self.sessions = sessions
        self.intel = intel
        self.tasks = tasks
        self.approvals = approvals
        self.router = router
        self.capability_executor = capability_executor
        self.memory = memory
        self.normalizer = SceneRouteNormalizer(capability_executor)
        self.prompts = ScenePromptService()
        self.feedback = SceneFeedbackService(intel, memory)
        self.capabilities = SceneCapabilityService(router, capability_executor)
        compressor = memory.compressor if hasattr(memory, "compressor") else None
        self.query_engine = HeadlessQueryEngine(
            compressor=compressor,
            knowledge=KnowledgeOnDemandService(capability_executor.permissions.root_dir, capability_executor),
            planning=PlanningModeService(),
        )
        self.loop = SceneAgentLoop(compressor)

    def handle_message(self, session: dict[str, Any], message: str, persona: str | None) -> dict[str, Any]:
        return self.loop.run(
            session=session,
            message=message,
            persona=persona,
            engine=self.query_engine,
            metadata_updater=lambda session_id, patch: self._update_session_metadata(session_id, patch),
            context_builder=lambda current_session, latest_message, current_persona: self.memory.build_context(current_session, latest_message, current_persona),
            available_capabilities=self.capability_executor.list_scene_routing_capabilities(),
            route_runner=lambda context: self.router.route(
                session.get("providerId") or "deepseek",
                message,
                context,
                self.capability_executor.list_scene_routing_capabilities(),
                self.prompts.build_system_prompt(persona, context),
            ),
            execution_handler=lambda route_result, route, context: self._execute_turn(session, message, persona, context, route_result, route),
        )

    def _update_session_metadata(self, session_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        session = self.sessions.get(session_id)
        if not session:
            return None
        return self.sessions.upsert(
            {
                "id": session_id,
                "platform": session.get("platform", "qq"),
                "userId": session.get("userId", ""),
                "chatType": session.get("chatType", "private"),
                "providerId": session.get("providerId", "deepseek"),
                "title": session.get("title") or session_id,
                "metadata": {**session.get("metadata", {}), **patch},
            }
        )

    def _execute_turn(
        self,
        session: dict[str, Any],
        message: str,
        persona: str | None,
        context: dict[str, Any],
        route_result: dict[str, Any],
        route: dict[str, Any],
    ) -> dict[str, Any]:
        captured_intel = self.feedback.capture_feedback(session, message, context)
        route_name = str(route.get("route") or "chat").strip().lower()
        used_tool = self.normalizer.normalize_tool_id(route.get("toolId")) if route_name == "use_tool" else None
        used_skill = self.normalizer.normalize_skill_id(route.get("skillId")) if route_name == "use_skill" else None
        missing_skills = self.normalizer.normalize_missing_capabilities(route)
        self.memory.record_route(session, route, context)

        if route_name == "direct_answer":
            reply_text = str(route.get("answer") or "").strip()
            if reply_text and self.normalizer.coerce_confidence(route.get("confidence")) >= 0.72:
                self.feedback.apply_fallback_memory_write(session, message, route_name, used_tool)
                return self._reply_payload(
                    session=session,
                    route_result=route_result,
                    route=route,
                    context=context,
                    reply_text=reply_text,
                    used_skill=None,
                    captured_intel=captured_intel,
                    resolved=True,
                )

        if route_name == "use_tool" and used_tool:
            tool_run = self.capabilities.run_tool(used_tool, route.get("toolArguments"), session, context, message)
            self.memory.record_tool_result(session, used_tool, tool_run["tool_result"], context)
            self.feedback.apply_fallback_memory_write(session, message, route_name, used_tool)
            return self._reply_payload(
                session=session,
                route_result=route_result,
                route=route,
                context=context,
                reply_text=tool_run["reply_text"],
                used_skill=used_tool,
                captured_intel=captured_intel,
                resolved=True,
                mode="scene-tool",
            )

        if route_name == "use_skill" and used_skill:
            skill_run = self.capabilities.run_skill(used_skill, session, context)
            for event in skill_run.get("tool_events", []):
                if isinstance(event, dict) and event.get("toolId") and isinstance(event.get("result"), dict):
                    self.memory.record_tool_result(session, str(event["toolId"]), event["result"], context)
            self.feedback.apply_fallback_memory_write(session, message, route_name, used_tool)
            return self._reply_payload(
                session=session,
                route_result=route_result,
                route=route,
                context=context,
                reply_text=skill_run["reply_text"],
                used_skill=used_skill,
                captured_intel=captured_intel,
                resolved=True,
                mode="scene-skill",
            )

        if route_name == "missing_skill" and missing_skills and route.get("shouldRecordGap", True):
            gap_intel = self.feedback.record_capability_gap(session, message, context, route, missing_skills)
            reply_text = self.feedback.missing_skill_reply(missing_skills, route.get("summary"))
            return self._reply_payload(
                session=session,
                route_result=route_result,
                route=route,
                context=context,
                reply_text=reply_text,
                used_skill=None,
                captured_intel=gap_intel,
                resolved=False,
                mode="scene-gap",
                missing_skills=missing_skills,
            )

        result = self.router.chat(session.get("providerId") or "deepseek", context["messages"], self.prompts.build_system_prompt(persona, context))
        self.feedback.apply_fallback_memory_write(session, message, route_name, used_tool)
        return self._reply_payload(
            session=session,
            route_result=result,
            route=route,
            context=context,
            reply_text=result["content"],
            used_skill=None,
            captured_intel=captured_intel,
            resolved=True,
        )

    def _reply_payload(
        self,
        *,
        session: dict[str, Any],
        route_result: dict[str, Any],
        route: dict[str, Any],
        context: dict[str, Any],
        reply_text: str,
        used_skill: str | None,
        captured_intel: dict[str, Any] | None,
        resolved: bool,
        mode: str | None = None,
        missing_skills: list[str] | None = None,
    ) -> dict[str, Any]:
        self.memory.record_reply(
            session,
            reply_text,
            {
                "used_skill": used_skill,
                "resolved": resolved,
                "analysis": route,
                "captured_intel_id": captured_intel["id"] if captured_intel else None,
                "missing_skills": missing_skills,
            },
        )
        payload = {
            "reply_text": reply_text,
            "provider_id": route_result.get("providerId") or session.get("providerId") or "deepseek",
            "mode": mode or route_result.get("mode", "scene-direct-answer"),
            "token_usage": route_result.get("meta", {}).get("tokenUsage") if isinstance(route_result.get("meta"), dict) else None,
            "used_skill": used_skill,
            "captured_intel_id": captured_intel["id"] if captured_intel else None,
            "context_summary": context["summary"],
            "analysis_summary": route.get("summary"),
        }
        if missing_skills:
            payload["missing_skills"] = missing_skills
        return payload
