from __future__ import annotations

import json
from typing import Any


def build_skill_blueprint_prompt(task: dict[str, Any], context: dict[str, Any], protocol: dict[str, Any]) -> str:
    return "\n".join(
        [
            "你是 AI-Help 的原生 skill 蓝图规划器。",
            "目标是先输出一个可构建的 SkillBlueprint JSON，不要在这个阶段输出文件内容。",
            "不要输出说明文，不要输出 markdown。",
            "如果当前输入无法转换为符合平台原生 skill 目录规范的技能，请输出 buildable=false，并解释原因。",
            "Skill blueprint protocol:",
            json.dumps(protocol, ensure_ascii=False),
            "约束：",
            "1. skill 作者侧格式必须围绕 metadata.toml、permissions.toml、config.schema.json、implementation/ 组织。",
            "2. 权限必须是结构化声明，方便平台做规则化权限投影。",
            "3. implementation.entry 和 implementation.validation 必须来自 filePlan 中的路径。",
            "4. 若 skill 需要宿主机文件访问、网络访问或 Python 依赖访问，请在 permissions 中显式声明意图。",
            "5. 不要继续生成旧重 manifest 风格的权限和文件内嵌字段。",
            f"任务: {json.dumps(task, ensure_ascii=False)}",
            f"上下文: {json.dumps(context, ensure_ascii=False)}",
        ]
    )


def build_skill_file_materialization_prompt(
    task: dict[str, Any],
    context: dict[str, Any],
    blueprint: dict[str, Any],
    protocol: dict[str, Any],
) -> str:
    return "\n".join(
        [
            "你是 AI-Help 的原生 skill 文件生成器。",
            "请基于 SkillBlueprint 和上下文，输出 implementationFiles JSON，不要输出 markdown 或说明文。",
            "必须只输出一个 JSON object，并且根对象只包含 implementationFiles 字段。",
            "生成出的文件必须与 blueprint.filePlan、implementation.entry、implementation.validation 保持一致。",
            "implementationFiles 最终会被写入 implementation/ 目录或配套 skill 文件。",
            "Skill file bundle protocol:",
            json.dumps(protocol, ensure_ascii=False),
            "约束：",
            "1. 代码只能使用 Python 标准库和同目录本地文件，除非 skill 明确声明受控依赖环境访问。",
            "2. 文件内容必须与新的目录式原生 skill 规范兼容。",
            "3. implementationFiles.path 必须覆盖 blueprint.filePlan 中的全部路径，且不要新增未声明文件。",
            "4. 输出内容必须是可直接落盘的原始文件文本，不要再包一层说明。",
            f"任务: {json.dumps(task, ensure_ascii=False)}",
            f"SkillBlueprint: {json.dumps(blueprint, ensure_ascii=False)}",
            f"上下文: {json.dumps(context, ensure_ascii=False)}",
        ]
    )
