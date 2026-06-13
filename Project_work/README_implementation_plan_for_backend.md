# Multi-Agent Collaborative Framework for Enterprise Software Ecosystems (Premium Backend Design)

This document outlines the finalized, production-grade backend architecture for automating the pre-development phase of enterprise software engineering. By going beyond simple prompt pipelines, we integrate state-of-the-art agent design patterns: **interactive requirement elicitation loops**, **AST-based static code navigation**, **case-based effort estimation**, and **critic-driven self-correction loops**.

---

## 1. Advanced Architecture & Agent Sequence

The workflow is modeled as a stateful graph using **LangGraph**. Instead of a simple sequence, it includes active decision routing and recursive feedback loops:

```mermaid
graph TD
    Start([1. POST /analyze]) --> ReqAgent[2. Requirements Analyzer Node]
    ReqAgent --> VagueCheck{Is Request Vague?}
    
    VagueCheck -->|YES: Generate Qs| Clarify[3. Clarification Node]
    Clarify --> BreakClarify[Breakpoint: Clarification Response]
    BreakClarify -->|User Answers| ReqAgent
    
    VagueCheck -->|NO: Structured Req| Break1{Breakpoint: Req Review}
    Break1 -->|User Confirms| ImpAgent[4. Impact Analyzer Node]
    
    ImpAgent <--> |Tool 1: Semantic Search| DB[(ChromaDB: Docs & History)]
    ImpAgent <--> |Tool 2: AST Code Scanner| Codebase[Simulated Python Source Code]
    
    ImpAgent --> EstAgent[5. Effort & Risk Estimator Node]
    EstAgent <--> |Tool 3: Similarity Matcher| DB
    
    EstAgent --> Break2{Breakpoint: Est Review}
    
    Break2 -->|User Confirms| TaskAgent[6. Task Breakdown Node]
    TaskAgent <--> |Tool 4: Roster Matcher| Team[(Team Database & Capacity)]
    
    TaskAgent --> CriticAgent[7. Quality Critic Node]
    CriticAgent -->|FAIL: Return feedback| ReqAgent
    CriticAgent -->|PASS| Output[8. Build PDF Report & End]
```

---

## 2. Advanced Multi-Agent Specifications

### A. Requirements Analyzer Agent (Interactive Elicitation)
* **Goal:** Extract clean functional & non-functional requirements.
* **Smart Logic:** If the client's prompt is too brief (e.g., less than 20 words or missing context like database type or authentication requirements), this agent transitions the graph to `Clarification Node`. It formulates **3 targeted, multi-choice/short-answer questions** (e.g., *"Should subscription billing support recurring monthly intervals?"*).
* **State Check:** Continues to the next node only when the request is fully fleshed out.

### B. Impact Analyzer Agent (Hybrid AST & RAG Search)
* **Goal:** Map the feature request to physical database tables, API routes, and code classes.
* **Smart Logic:** Instead of searching text-only docs, this agent has a python tool that runs static file tree navigation on our simulated repository. It can parse Python file ASTs to fetch method names, parameter signatures, and database models.
* **Output:** An impact map showing exactly which files need `MODIFICATION`, `CREATION`, or `DELETION`.

### C. Effort & Risk Estimator Agent (Case-Based Few-Shot Estimation)
* **Goal:** Compute software complexity and development duration.
* **Smart Logic:** It runs a vector similarity search on a collection of *past development tasks*. It fetches the top 3 similar past tasks, extracts their `actual_hours` vs `estimated_hours` ratio, and uses this to formulate a data-backed estimation (e.g., *"This task is similar to Issue #104 which took 16 hours due to database lockups. Estimating 18 hours with a Medium risk of database migration latency."*).

### D. Task Breakdown & Resource Allocator Agent (Sprint Planning)
* **Goal:** Convert requirements, impact areas, and estimations into JIRA-like sprint tasks.
* **Smart Logic:** It matches task requirements with our simulated developer roster. It analyzes the developer’s skill rating (e.g., `Senior Backend`, `Junior Frontend`) and their remaining capacity (e.g., `8 hours free in Sprint 12`), allocating specific team members directly to the created tasks.

### E. Quality Critic Agent (Self-Correction Router)
* **Goal:** Guarantee report consistency.
* **Smart Logic:** Checks the accumulated state against sanity rules:
  1. *Do all database modifications from the Impact stage have corresponding DB tasks?*
  2. *Are the estimated task hours matching the total effort estimate?*
  3. *Do tasks contain assignment recommendations?*
  If any validation fails, the Critic dynamically routes back to the relevant node with structured feedback.

---

## 3. Technology Stack & Why It Is Selected

| Technology | Selected Role | Reason for Choice |
| :--- | :--- | :--- |
| **FastAPI** | REST API Layer | Fast, asynchronous, supports server-sent events (SSE) for streaming agent logs, auto-generates Swagger docs. |
| **LangGraph** | Stateful Orchestrator | Native support for cycles, persistence memory, and state modification during breakpoints. Far superior to CrewAI or AutoGen for structured, non-linear pipelines. |
| **LangChain-Ollama** | Local LLM Client | Integrates seamlessly with your local Llama-3 (8B) model. It will run fully locally on your RTX 5080 GPU (zero cost, high privacy). |
| **ChromaDB** | Vector Store | Lightweight, runs in-process in python. Ideal for indexing system documents and historical tickets. |
| **HuggingFace Embeddings** | Embedding Vectorization | We will use `sentence-transformers/all-MiniLM-L6-v2` locally via PyTorch. It runs instantly on your GPU and maps text to 384-dimensional vectors. |
| **fpdf2 / ReportLab** | PDF Document Compiler | High-quality layout construction to export the aggregated manager report. |

---

## 4. Repository Structure

The backend files are located in your workspace under [Project_work](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work):

```text
Project_work/
├── requirements.txt         # Package dependencies
├── main.py                  # FastAPI server endpoints
├── graph.py                 # LangGraph workflow and state nodes
├── agents.py                # LLM prompts, parser logic, and node definitions
├── db_manager.py            # ChromaDB initialization, search helpers, and seeding logic
├── code_scanner.py          # AST parser tools for static codebase scanning
├── report_builder.py        # PDF compiler library (fpdf2)
├── test_backend.py          # E2E Integration Test script simulating the graph flow
├── reports/                 # Directory where compiled PDF reports are stored
├── chroma_db/               # SQLite/vector files for ChromaDB vector store
└── simulated_repo/          # Simulated code directory scanned by the AST agents
    ├── models.py            # Mock database models
    ├── routes.py            # Mock REST controller endpoints
    ├── services/            # Mock core service logic files
    │   ├── cart.py
    │   ├── payment.py
    │   └── inventory.py
    └── seed_data.json       # Source JSON for developers and historical ticket logs
```

---

## 5. REST API Specifications (HITL Endpoints)

The API is structured around Human-in-the-Loop (HITL) breakpoints in LangGraph:

* **`POST /analyze`**: Starts a new multi-agent planning process with a raw client prompt. Returns `task_id` and whether the graph stopped at a breakpoint.
* **`GET /analyze/{task_id}/status`**: Returns the current task state, logs, and where the execution is currently halted.
* **`POST /analyze/{task_id}/clarify`**: Responds to the requirements clarification questions when the initial prompt is vague.
* **`POST /analyze/{task_id}/approve-req`**: Approves or modifies the extracted requirements, resuming the pipeline to run code impact analysis and effort estimations.
* **`POST /analyze/{task_id}/approve-est`**: Approves or modifies the estimations and risk mitigations, resuming the pipeline to assign tasks and build the final report.
* **`GET /analyze/{task_id}/download`**: Downloads the compiled PDF document report once the task is completed.

---

## 6. How to Run and Use the Application

### 1. Prerequisite: Local LLM
Ensure your local **Ollama** server is running and has the `llama3` model downloaded:
```powershell
# In PowerShell (verify model presence)
curl.exe -s http://localhost:11434/api/tags
```

### 2. Seeding the Database
Before running the server, seed the local ChromaDB database with documentation and historical tickets:
```powershell
.\.venv\Scripts\python Project_work/db_manager.py
```

### 3. Start the Backend Server
Run the FastAPI application via Uvicorn:
```powershell
.\.venv\Scripts\uvicorn Project_work.main:app --reload
```
The server will start at `http://127.0.0.1:8000`. You can access the interactive Swagger API documentation at:
👉 **`http://127.0.0.1:8000/docs`**

---

## 7. How to Test the Application (E2E Integration Test)

We have provided a complete end-to-end integration test suite in [test_backend.py](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/test_backend.py). It simulates the entire multi-agent lifecycle:
1. Seeds the database.
2. Initiates a vague request: `"add checkout support"`.
3. Verifies that the graph halts and asks clarification questions.
4. Submits answers, resumes, and checks that the PM agent extracts structured requirements.
5. Approves requirements, resumes, and verifies that AST scanning and vector search execute to find modified files and hour estimates.
6. Approves estimates, resumes, and validates that the Critic approves the sprint backlog.
7. Checks that the PDF report is successfully created in `Project_work/reports/`.

To run the test suite:
```powershell
.\.venv\Scripts\python Project_work/test_backend.py
```

