
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pathlib import Path

from schemas import AgentRequest, AgentResponse
from planner import generate_plan
from executor import execute_plan
from doc_generator import create_document
from utils import logger

# ── App ──────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Document Generation Agent API",
    description="Autonomous AI Agent that plans, executes, and generates professional Word documents.",
    version="1.0.0",
)


# ── Health Check ─────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Main Agent Endpoint ─────────────────────────────────────────────────────

@app.post("/agent", response_model=AgentResponse)
async def agent_endpoint(request: AgentRequest):
    """
    Main agent endpoint.

    Workflow:
        1. Planner Agent → generates structured task plan & assumptions
        2. Executor Agent → runs each task to generate content sections
        3. Reflection Agent → verifies completeness, patches gaps
        4. Document Tool → builds styled .docx file
        5. Returns status, plan trace, assumptions, and file path
    """
    logger.info("╔" + "═" * 58 + "╗")
    logger.info("║  NEW REQUEST RECEIVED" + " " * 37 + "║")
    logger.info("╚" + "═" * 58 + "╝")
    logger.info("Request: %s", request.request[:100])

    try:
        # ── Step 1: Planning ──
        plan = generate_plan(request.request)

        # ── Step 2: Execution + Step 3: Reflection ──
        sections, reflection = execute_plan(plan, request.request)

        if not sections:
            raise HTTPException(status_code=500, detail="Agent failed to generate any content sections")

        # ── Step 4: Document Generation ──
        doc_path = create_document(plan.title, sections)

        # ── Step 5: Build Response ──
        response = AgentResponse(
            status="success",
            plan=[
                {
                    "id": t.id,
                    "title": t.title,
                    "description": t.description,
                    "status": t.status.value,
                }
                for t in plan.tasks
            ],
            assumptions=plan.assumptions,
            reflection=reflection.model_dump(),
            document_path=doc_path,
        )

        logger.info("╔" + "═" * 58 + "╗")
        logger.info("║  AGENT COMPLETE  │  Document: %-27s ║", Path(doc_path).name[:27])
        logger.info("╚" + "═" * 58 + "╝")

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Agent failed: %s", str(e), exc_info=True)
        return AgentResponse(
            status="error",
            error=str(e),
        )


# ── Download Endpoint ────────────────────────────────────────────────────────

@app.get("/download/{filename}")
async def download_document(filename: str):
    """Download a previously generated document by filename."""
    filepath = Path(__file__).parent / "generated_docs" / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {filename}")
    return FileResponse(
        path=str(filepath),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


# ── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
