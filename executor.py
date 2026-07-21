"""
Task Executor — Runs each planned task through the LLM to generate document sections.
Includes a Reflection stage that verifies completeness before finalization.
"""

from schemas import AgentPlan, DocumentSection, ReflectionResult, TaskStatus
from llm import call_llm_json
from prompts import (
    SECTION_GENERATOR_SYSTEM, get_section_user_prompt,
    REFLECTION_SYSTEM, get_reflection_user_prompt,
)
from utils import logger


# ── Section Execution ────────────────────────────────────────────────────────

def _execute_task(plan: AgentPlan, task_index: int) -> DocumentSection | None:
    """Execute a single task: call LLM to generate a document section."""
    task = plan.tasks[task_index]
    task.status = TaskStatus.IN_PROGRESS

    logger.info("  ▶ Executing Task %d: %s", task.id, task.title)

    result = call_llm_json(
        system_prompt=SECTION_GENERATOR_SYSTEM,
        user_prompt=get_section_user_prompt(
            title=plan.title,
            doc_type=plan.document_type,
            assumptions=plan.assumptions,
            task_title=task.title,
            task_description=task.description,
        ),
        temperature=0.7,
    )

    if result is None:
        task.status = TaskStatus.FAILED
        logger.warning("  ✗ Task %d failed: could not parse section", task.id)
        return None

    task.status = TaskStatus.COMPLETED
    logger.info("  ✓ Task %d completed: %s", task.id, result.get("heading", task.title))

    return DocumentSection(
        heading=result.get("heading", task.title),
        level=result.get("level", 1),
        content=result.get("content", ""),
        bullet_points=result.get("bullet_points", []),
    )


# ── Reflection / Self-Check ─────────────────────────────────────────────────

def _reflect(original_request: str, sections: list[DocumentSection]) -> ReflectionResult:
    """Run the reflection agent to verify document completeness."""
    logger.info("═" * 50)
    logger.info("REFLECTION AGENT  │  Verifying output...")
    logger.info("═" * 50)

    sections_dicts = [s.model_dump() for s in sections]

    result = call_llm_json(
        system_prompt=REFLECTION_SYSTEM,
        user_prompt=get_reflection_user_prompt(original_request, sections_dicts),
        temperature=0.3,
    )

    if result is None:
        logger.warning("Reflection failed — assuming complete")
        return ReflectionResult(is_complete=True)

    reflection = ReflectionResult(
        is_complete=result.get("is_complete", True),
        missing_sections=result.get("missing_sections", []),
        constraint_violations=result.get("constraint_violations", []),
        suggestions=result.get("suggestions", []),
    )

    if reflection.is_complete:
        logger.info("  ✓ Reflection passed — document is complete")
    else:
        logger.warning("  ✗ Reflection found gaps:")
        for s in reflection.missing_sections:
            logger.warning("    Missing: %s", s)
        for v in reflection.constraint_violations:
            logger.warning("    Violation: %s", v)

    return reflection


def _generate_missing_sections(plan: AgentPlan, missing: list[str]) -> list[DocumentSection]:
    """Generate content for sections the reflection agent identified as missing."""
    logger.info("Generating %d missing sections...", len(missing))
    extra_sections = []

    for i, section_name in enumerate(missing):
        result = call_llm_json(
            system_prompt=SECTION_GENERATOR_SYSTEM,
            user_prompt=get_section_user_prompt(
                title=plan.title,
                doc_type=plan.document_type,
                assumptions=plan.assumptions,
                task_title=section_name,
                task_description=f"Write the {section_name} section for this document.",
            ),
            temperature=0.7,
        )

        if result:
            section = DocumentSection(
                heading=result.get("heading", section_name),
                level=result.get("level", 1),
                content=result.get("content", ""),
                bullet_points=result.get("bullet_points", []),
            )
            extra_sections.append(section)
            logger.info("  ✓ Generated missing section: %s", section.heading)

    return extra_sections


# ── Main Executor Entry Point ────────────────────────────────────────────────

def execute_plan(plan: AgentPlan, original_request: str) -> tuple[list[DocumentSection], ReflectionResult]:
    """
    Execute all tasks in the plan, run reflection, and patch missing sections.

    Returns:
        (sections, reflection_result)
    """
    logger.info("═" * 50)
    logger.info("EXECUTOR AGENT  │  Running %d tasks...", len(plan.tasks))
    logger.info("═" * 50)

    # ── Phase 1: Execute all planned tasks ──
    sections: list[DocumentSection] = []
    for i in range(len(plan.tasks)):
        section = _execute_task(plan, i)
        if section:
            sections.append(section)

    logger.info("Execution complete  │  %d/%d sections generated", len(sections), len(plan.tasks))

    # ── Phase 2: Reflection ──
    reflection = _reflect(original_request, sections)

    # ── Phase 3: Patch missing sections if reflection found gaps ──
    if not reflection.is_complete and reflection.missing_sections:
        extra = _generate_missing_sections(plan, reflection.missing_sections)
        sections.extend(extra)

        # Re-run reflection after patching
        reflection = _reflect(original_request, sections)
        logger.info("Post-patch reflection  │  complete: %s", reflection.is_complete)

    return sections, reflection
