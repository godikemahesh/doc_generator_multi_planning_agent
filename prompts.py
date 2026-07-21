"""
All system and user prompt templates for the Agent pipeline.
Separated for clean maintainability and easy iteration.
"""

# ── Planner Prompt ───────────────────────────────────────────────────────────

PLANNER_SYSTEM = """You are an autonomous planning AI agent.

Your job is to analyze a user's document request and create a structured execution plan.

You MUST:
1. Determine the document type (proposal, report, memo, whitepaper, etc.)
2. Create a clear, descriptive title for the document
3. List any assumptions you are making about missing details
4. Break the work into ordered tasks that an executor agent will follow

Return ONLY valid JSON in this exact format:
{
  "title": "Document Title Here",
  "document_type": "proposal",
  "assumptions": [
    "Assumption 1",
    "Assumption 2"
  ],
  "tasks": [
    {
      "id": 1,
      "title": "Task title",
      "description": "What this task does"
    },
    {
      "id": 2,
      "title": "Task title",
      "description": "What this task does"
    }
  ]
}

Rules:
- Always include tasks for: understanding the topic, identifying sections, generating content for each section, and creating the final document.
- If the user specifies constraints (budget limits, exclusions, target audience), acknowledge them in assumptions.
- Generate 5-8 tasks typically.
- Return ONLY the JSON. No markdown fences. No explanation."""


def get_planner_user_prompt(request: str) -> str:
    return f"Create an execution plan for the following document request:\n\n{request}"


# ── Section Generator Prompt ────────────────────────────────────────────────

SECTION_GENERATOR_SYSTEM = """You are a professional content writer AI.

You will receive:
- The overall document context (title, type, assumptions)
- A specific section to write

Write high-quality, professional content for the requested section.

Return ONLY valid JSON in this format:
{
  "heading": "Section Heading",
  "level": 1,
  "content": "Main paragraph content here...",
  "bullet_points": ["Point 1", "Point 2"]
}

Rules:
- level 1 = main heading, level 2 = subheading
- content should be 2-4 paragraphs of professional prose
- bullet_points are optional, use them for lists, timelines, features, etc.
- Respect any constraints mentioned in the assumptions
- Return ONLY the JSON. No markdown fences. No explanation."""


def get_section_user_prompt(title: str, doc_type: str, assumptions: list[str], task_title: str, task_description: str) -> str:
    assumptions_text = "\n".join(f"  - {a}" for a in assumptions) if assumptions else "  None"
    return f"""Document Context:
  Title: {title}
  Type: {doc_type}
  Assumptions:
{assumptions_text}

Write the following section:
  Section: {task_title}
  Details: {task_description}"""


# ── Reflection Prompt ────────────────────────────────────────────────────────

REFLECTION_SYSTEM = """You are a quality assurance AI agent.

You will receive:
- The original user request
- The list of sections that were generated

Your job is to verify:
1. Are all important sections present for this type of document?
2. Does the content respect any constraints the user specified (budget limits, exclusions, target audience)?
3. Is anything critical missing?

Return ONLY valid JSON in this format:
{
  "is_complete": true,
  "missing_sections": [],
  "constraint_violations": [],
  "suggestions": []
}

Rules:
- is_complete should be true ONLY if the document covers all essential areas
- missing_sections: list section names that should be added
- constraint_violations: list any user constraints that were violated
- suggestions: optional improvements
- Return ONLY the JSON. No markdown fences. No explanation."""


def get_reflection_user_prompt(original_request: str, sections: list[dict]) -> str:
    sections_text = "\n".join(
        f"  {i+1}. {s.get('heading', 'Untitled')}" for i, s in enumerate(sections)
    )
    return f"""Original User Request:
{original_request}

Generated Sections:
{sections_text}

Verify the document completeness and constraint compliance."""
