# 🤖 Autonomous Document Generation Agent API

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115.0-009688.svg?style=flat&logo=FastAPI&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2.9-E92063.svg?style=flat&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Cerebras](https://img.shields.io/badge/LLM-Cerebras_Cloud-ff69b4.svg?style=flat)](https://cerebras.ai/)
[![Groq](https://img.shields.io/badge/Fallback-Groq_API-orange.svg?style=flat)](https://groq.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An **Autonomous AI Agent REST API** that transforms natural language prompts into formatted, styled Microsoft Word (`.docx`) business documents. 

Unlike traditional document generators that rely on a single one-shot LLM call, this system implements true autonomous agent design principles: **explicit task planning, step-by-step execution, self-reflection quality auditing, tool orchestration, and dual-provider API failover resiliency**.

---

## 🌟 Key Architectural Features

- **🧠 Multi-Step Planning Agent (`planner.py`)**: Deconstructs raw user prompts into structured JSON execution plans (`AgentPlan`), title tags, document types, and explicit assumptions.
- **🔄 Self-Correction & Reflection Loop (`executor.py`)**: Post-execution audit layer that evaluates generated content against user constraints (such as budget limits or negative prompt constraints like *"no cloud services"*), automatically patching missing sections.
- **🛡️ Rate-Limit Pacing & Dual-Provider Failover (`llm.py`)**: Features a rolling 60-second window rate-limiter (5 RPM) for Cerebras API (`llama3.1-70b`) with instant failover to Groq API (`llama-3.3-70b-versatile`) on HTTP 429 or queue congestion.
- **🛠️ Tool Orchestration (`doc_generator.py`)**: Uses `python-docx` as a deterministic tool layer to build styled OpenXML Word documents complete with custom heading palettes, paragraph spacing, and structured bullet lists.
- **⚡ Self-Healing JSON Parser (`utils.py`)**: Features a 3-tier extraction mechanism with regex pattern matching and LLM retry loops to handle malformed LLM outputs gracefully.

---

## 🏗️ System Architecture

```
                       +-------------------------------+
                       |       POST /agent API         |
                       +---------------+---------------+
                                       |
                                       v
                       +-------------------------------+
                       |        Planner Agent          |
                       | (Generates JSON Plan &        |
                       |    Explicit Assumptions)      |
                       +---------------+---------------+
                                       |
                                       v
                       +-------------------------------+
                       |        Task Executor          |
                       | (Executes section generation  |
                       |   with Cerebras/Groq LLM)     |
                       +---------------+---------------+
                                       |
                                       v
                       +-------------------------------+
                       |       Reflection Agent        |
                       | (Verifies completeness &      |
                       |  auto-patches missing parts)  |
                       +---------------+---------------+
                                       |
                                       v
                       +-------------------------------+
                       |    Document Builder Tool      |
                       | (python-docx openxml engine)  |
                       +---------------+---------------+
                                       |
                                       v
                       +-------------------------------+
                       |    Structured JSON Response   |
                       |   + Output File Download      |
                       +-------------------------------+
```

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Python 3.11+
- Virtual environment tool (`venv`)
- Cerebras and/or Groq API key

### 2. Installation & Environment Setup

```bash
# Clone the repository
git clone https://github.com/your-username/doc_gen_agent.git
cd doc_gen_agent

# Create and activate virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure `.env` File

Create a `.env` file in the project root:

```env
CEREBRAS_API_KEY=your_cerebras_api_key_here
GROQ_API_KEY=your_groq_api_key_here
```

### 4. Run the FastAPI Server

```bash
uvicorn main:app --reload
```

The API will be live at `http://127.0.0.1:8000`. Access interactive Swagger documentation at `http://127.0.0.1:8000/docs`.

---

## 🧪 API Usage & Examples

### Endpoint: `POST /agent`

#### Test Case 1: Standard Document Request
```bash
curl -X 'POST' \
  'http://127.0.0.1:8000/agent' \
  -H 'Content-Type: application/json' \
  -d '{
  "request": "Create a business proposal for an AI Healthcare Startup"
}'
```

#### Test Case 2: Complex Request with Strict Constraints
```bash
curl -X 'POST' \
  'http://127.0.0.1:8000/agent' \
  -H 'Content-Type: application/json' \
  -d '{
  "request": "I need a proposal for an AI startup. Budget should be under ₹5 lakhs. Target hospitals. Include implementation timeline. Don't mention cloud services. Make reasonable assumptions."
}'
```

#### Sample Response Structure
```json
{
  "status": "success",
  "plan": [
    {
      "id": 1,
      "title": "Executive Summary",
      "description": "Overview of AI Healthcare Solution",
      "status": "completed"
    },
    {
      "id": 2,
      "title": "Target Audience & Hospital Operations",
      "description": "On-premise deployment strategy",
      "status": "completed"
    }
  ],
  "assumptions": [
    "Targeting hospital administrators and medical staff",
    "Budget capped strictly under ₹5,000,000 INR",
    "Infrastructure deployed entirely on-premise without cloud services"
  ],
  "reflection": {
    "is_complete": true,
    "missing_sections": [],
    "constraint_violations": [],
    "suggestions": []
  },
  "document_path": "C:\\...\\doc_gen_agent\\generated_docs\\proposal_20260721_120000.docx"
}
```

---

## 📁 Repository Structure

```
doc_gen_agent/
├── main.py              # FastAPI application & REST routing
├── schemas.py           # Pydantic v2 data schemas (Request, Plan, Task, Reflection, Response)
├── planner.py           # Autonomous Planner Agent module
├── executor.py          # Task Execution engine & Reflection self-audit loop
├── llm.py               # Dual-provider LLM engine (Cerebras primary + Groq failover + rate limiter)
├── doc_generator.py     # Deterministic Word document builder tool (python-docx)
├── prompts.py           # Isolated system & user prompt templates
├── utils.py             # Logging, directory resolution & self-healing JSON parser
├── requirements.txt     # Dependency constraints
├── .env                 # API keys & configuration
└── generated_docs/      # Output directory for generated .docx files
```

---

## ⚖️ Engineering Trade-offs

| Decision | Trade-off Made | Rationale |
| :--- | :--- | :--- |
| **Single-Agent Multi-Step Planning vs. Heavy Frameworks (LangGraph/CrewAI)** | Lightweight Pydantic orchestration over graph frameworks | Reduces latency and token overhead, eliminates framework abstractions, ensures deterministic data contracts and 100% testability. |
| **Dual Provider Failover vs. Single Endpoint** | Cerebras Primary + Groq Fallback | Prevents total API failure during 429 rate limit spikes or cloud provider queue congestion. |
| **Deterministic Tool Rendering vs. LLM Code Output** | `python-docx` wrapper tool instead of LLM script generation | Eliminates code execution risks (RCE), guarantees document styling consistency, and prevents syntax errors. |

---

## 📜 License

Distributed under the MIT License. See `LICENSE` for more information.
