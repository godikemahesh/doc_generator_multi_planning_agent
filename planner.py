"""
Planner Agent — Analyzes the user request and generates a structured execution plan.
"""

from schemas import AgentPlan, Task, TaskStatus
from llm import call_llm_json
from prompts import PLANNER_SYSTEM, get_planner_user_prompt
from utils import logger


# ── Default Fallback Plan ────────────────────────────────────────────────────

def _default_plan(request: str) -> AgentPlan:
    """Fallback plan if the LLM fails to generate one."""
    logger.warning("Using default fallback plan")
    return AgentPlan(
        title="Document",
        document_type="general",
        assumptions=["Using default plan due to LLM planning failure"],
        tasks=[
            Task(id=1, title="Introduction", description="Write an introduction section", status=TaskStatus.PENDING),
            Task(id=2, title="Main Content", description="Write the main body content", status=TaskStatus.PENDING),
            Task(id=3, title="Conclusion", description="Write a conclusion", status=TaskStatus.PENDING),
        ]
    )


# ── Planner Entry Point ─────────────────────────────────────────────────────

def generate_plan(request: str) -> AgentPlan:
    """
    Send the user request to the LLM planner and return a structured AgentPlan.
    Falls back to a default plan if parsing fails.
    """
    logger.info("═" * 50)
    logger.info("PLANNER AGENT  │  Analyzing request...")
    logger.info("═" * 50)

    result = call_llm_json(
        system_prompt=PLANNER_SYSTEM,
        user_prompt=get_planner_user_prompt(request),
        temperature=0.4,
    )

    if result is None:
        return _default_plan(request)

    try:
        # Build Task objects from the raw dicts
        tasks = [
            Task(
                id=t.get("id", i + 1),
                title=t.get("title", f"Task {i + 1}"),
                description=t.get("description", ""),
                status=TaskStatus.PENDING,
            )
            for i, t in enumerate(result.get("tasks", []))
        ]

        plan = AgentPlan(
            title=result.get("title", "Untitled Document"),
            document_type=result.get("document_type", "general"),
            assumptions=result.get("assumptions", []),
            tasks=tasks if tasks else _default_plan(request).tasks,
        )

        logger.info("Plan generated  │  %d tasks  │  %d assumptions", len(plan.tasks), len(plan.assumptions))
        for task in plan.tasks:
            logger.info("  Task %d: %s", task.id, task.title)

        return plan

    except Exception as e:
        logger.error("Plan parsing error: %s", str(e))
        return _default_plan(request)
