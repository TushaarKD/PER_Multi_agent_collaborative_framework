# Multi-Agent Collaborative Framework (MCF)
### Stateful Enterprise Pre-Development Software Planning Dashboard

An advanced, production-grade agentic planning framework that automates the pre-development analysis phase of enterprise software engineering. By orchestrating specialized business, tech, and quality gate agents in a stateful pipeline, the system parses raw client prompts or incident logs, runs static AST code navigation, searches historical vector records, cross-evaluates corporate compliance guidelines, and compiles structured, sprint-ready backlog task boards.

---

## 1. System Architecture & LangGraph Workflow

The entire lifecycle is modeled as a stateful graph using **LangGraph**. Rather than a simple linear prompt pipeline, the framework supports active routing, human-in-the-loop validation checkpoints (breakpoints), and automatic corrective feedback loops:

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

### The 5-Stage Wizard Workflow
1. **Stage 1: Prompt Input**: User enters a raw client feature request or selects a simulated incident log.
2. **Stage 2: Clarification**: If the Product Manager agent flags the prompt as vague or duplicating out-of-the-box features, it halts the graph and presents 1-5 targeted business questions.
3. **Stage 3: Requirements Validation Board (Breakpoint 1)**: User reviews, edits, adds, or deletes functional and non-functional requirements. 
4. **Stage 4: Code Impact & Estimation Board (Breakpoint 2)**: Displays target files and tables affected. User adjusts effort sliders and adds risk mitigations.
5. **Stage 5: Sprint Backlog Board**: Quality Critic runs validation. If passed, allocated developer task cards and the final PDF download option are displayed. If failed, the system auto-routes back to Stage 3.

---

## 2. Multi-Agent Roster & Specialized Node Logic

The pipeline orchestrates five specialized agents, each mapping to a distinct node in `Project_work/agents.py`:

* **Product Manager (Requirements Node)**: 
  Extracts functional/non-functional requirements. If the prompt is vague, it formulates targeted business questions. It features a programmatic bypass: if user-approved requirements already exist in the state, it reuses them directly to guarantee **0% data loss** during correction loops.
* **System Architect (Code Impact Node)**: 
  Retrieves system design documents from ChromaDB and runs AST-based static code tree navigation on relevant sub-apps (e.g. checkout, shipping) to trace files to modify, new files to create, and databases to update. It crosses checkouts with static module dependency graphs to map downstream side-effects.
* **Delivery Lead (Estimation Node)**: 
  Queries the vector store for similar historical tickets to compute a data-backed Three-Point Estimate (Optimistic, Expected, Pessimistic hours). If the user has already customized effort metrics, it preserves their selections and merges new risks into the risk register without duplicates.
* **Tech Lead (Task Breakdown Node)**: 
  Deconstructs files, databases, and estimates into JIRA-like task cards. It matches developer profiles from a Git-familiarity roster, making sure sum hours do not exceed developers' sprint capacity. It appends compliance post-processing details directly to task descriptions.
* **Quality Critic (Auditing Gatekeeper)**: 
  Audits requirements, file mappings, estimations, and task boards against security and reliability policies. If any check fails, it writes highly prescriptive corrective instructions, citing the violating Task/Req ID, and routes the thread back to Stage 3.

---

## 3. Data Infrastructure & Storage

The system utilizes a dual-database layout for persistent session state and semantic retrieval context:

### SQLite Session History (`history.db`)
Stores the complete state and metadata of planning sessions. 
- **Checkpointer Hydration**: Relies on LangGraph's checkpointer cache. If the in-memory checkpointer is reset (e.g. server restart), the system fetches state data from `history.db` and updates the checkpointer, ensuring seamless history transitions.
- **Incident Mapping**: Bridges simulated production alerts directly into workspace analysis entries.

### ChromaDB RAG Vector Store
Located under `Project_work/chroma_db/`, it contains two key semantic collections:
1. **`system_documentation`**: Stores technical descriptions of core django-oscar app interfaces (e.g. Checkout, Basket, Shipping repository, Partner strategies). Used to check native support.
2. **`historical_tickets`**: Indexes past development tickets, their description, estimated vs. actual hours, and risks. Used for mathematical comparison during effort calculations.

---

## 4. Corporate Compliance Policies (The Critic's Audit Rules)

All planning compilation outputs must conform to the following architectural policies:

| Policy ID | Category | Core Rule | Prohibited Pattern |
| :--- | :--- | :--- | :--- |
| **DB-01** | Database Safeguards | Checkout writes & Order saves must execute inside a `django.db.transaction.atomic` transaction block. | Direct sequential saves in views or mixins without atomic transaction context. |
| **SEC-01** | SQL Security | All queries must utilize standard Django ORM methods to prevent SQL injection. | Calling `.raw()` SQL execution or establishing direct database cursor connections. |
| **RES-01** | Resilience | External network connections (e.g., Stripe API, gateways) must set timeout parameters (max 5s) and retry mechanics. | Blocking checkout thread processes indefinitely on synchronous HTTP calls. |
| **SEC-02** | Credentials | Hardcoding credentials, API secret keys, or passwords in codebase settings files is strictly forbidden. | Directly assigning token strings to models or service files (must read from env/vault). |

---

## 5. UI/UX Design & Premium Controls

The frontend dashboard (`Project_work/static/`) has been customized to provide a beautiful, cohesive, and light-editorial look:
* **Double-Decker Header Layout**:
  * **Row 1 (Top Bar)**: Displays the active thread session ID (with a click-to-copy shortcut and button), a live status badge showing the current active agent and their sub-task, a cancel button with red highlight, and a system health monitor (pulsing green dot showing local LLM status and query latency).
  * **Row 2 (Bottom Bar)**: Full-width progress pipeline showing the 5 editorial wizard stages: `1. Enter Request`, `2. Scope Clarification`, `3. Requirements Validation`, `4. Impact & Estimation`, and `5. Sprint Allocation`.
* **Correction Loop SVG Visualization**: If the Quality Critic rejects a sprint board design, a dynamic curved, dashed red Bezier path is drawn from Stage 5 back to Stage 3 to highlight the self-correcting routing loop route.
* **Interactive Agent Team Timeline Card**: Replaces the generic loading spinner overlay. While processing transitions in the background, it opens a glassmorphic checklist card mapping the real-time active status of all 5 agents sequentially (Product Manager, System Architect, Delivery Lead, Tech Lead, and Quality Critic).
* **Agent Role Badges**: Stylized visual tags embedded in every stage card/view representing the responsible agent:
  * Stage 2: `[Product Manager Agent]` (Blue)
  * Stage 3: `[Product Manager Agent (Awaiting Approval)]` (Slate Blue)
  * Stage 4: `[System Architect]` (Purple) for AST codebase analysis, and `[Delivery Lead]` (Orange) for estimations and risk registry.
  * Stage 5: `[Tech Lead]` (Indigo) for Kanban board developer slots, and `[Quality Critic]` (dynamic green/red) for the security checklist outcome.
* **Visual Palette (Slate Light Mode)**: Pure white background cards (`#ffffff`) on a soft slate canvas (`#f8fafc`) bounded by clean gray lines (`#e2e8f0`) and charcoal active accents (`#0f172a`).
* **Wizard Connectors**: Thicker, color-coded connector lines (gray for upcoming steps, royal blue for active, and green for completed) to visualize stage progression clearly.
* **Read-Only Stage Navigation**: Clicking completed wizard steps (green) opens their boards in **Read-Only Mode** (hiding add/delete/confirm inputs, showing a banner alert) to prevent modifications while browsing historical steps. A `[Return to Current Stage]` button is provided.
* **Light-Mode Console Drawer**: Replaced the dark console pane with a clean, light-mode background matching the main canvas, ensuring text contrast, with distinct formatting for system entries, agent outputs, and chat bubbles.
* **Help workflow Manual Modal**: A permanent circular `?` button in the header opens a formatted HTML user manual explaining how MCF works, its stages, policies, and loop cycles.

---

## 6. Repository Layout & Mappings

```text
My_Project/
├── README.md                           # Main workspace documentation (This file)
├── .env                                # Local configuration variables
├── test_sample.txt                     # 10 copy-pasteable test scenarios
├── dummy_project_data/                 # Simulated target codebase (Django-Oscar structure)
│   └── src/oscar/apps/
│       ├── checkout/                   # Checkout process flow and session states
│       ├── basket/                     # Cart templates and active basket items
│       ├── partner/                    # Partner strategies and stock records
│       ├── shipping/                   # Delivery rates calculators
│       └── ... (other oscar apps)
└── Project_work/
    ├── requirements.txt                # Backend package dependencies
    ├── main.py                         # FastAPI web endpoints & REST APIs
    ├── graph.py                        # LangGraph structure and edge routing
    ├── agents.py                       # PM, Architect, Scrum, Tech Lead & Critic nodes
    ├── db_manager.py                   # SQLite histories and ChromaDB embeddings
    ├── code_scanner.py                 # Syntactic AST file analyzer
    ├── report_builder.py               # Custom PDF report compiler (fpdf2)
    ├── test_backend.py                 # Automated E2E integration test runner
    ├── history.db                      # SQLite session storage database
    ├── static/                         # Dashboard files
    │   ├── index.html                  # HTML structure
    │   ├── index.css                   # Custom stylesheets
    │   └── app.js                      # Application state controller
    └── logs/
        └── analysis.log                # Core daily-rotating server log
```

---

## 7. Setup & Running Instructions

### Step 1: Virtual Environment Setup
Ensure Python 3.10+ is installed. Activate the environment and install dependencies:
```powershell
# Create environment (if not already set up)
python -m venv .venv

# Activate environment
.\.venv\Scripts\activate

# Install requirements
pip install -r Project_work/requirements.txt
```

### Step 2: Initialize and Seed Databases
Populate the ChromaDB collections with Django-Oscar documents and ticket benchmarks:
```powershell
python Project_work/db_manager.py
```

### Step 3: Run the FastAPI Web Server
Start the Uvicorn reload server:
```powershell
.\.venv\Scripts\activate
uvicorn Project_work.main:app --reload
```

### Step 4: Open the Dashboard
Navigate to the web interface in your browser:
```
http://127.0.0.1:8000/
```
Swagger interactive API docs are available at `http://127.0.0.1:8000/docs`.

### Step 5: Debugging in VS Code (Full Stack)
To run and debug the project line-by-line using VS Code:
1. Open the project folder in VS Code.
2. Select the Python interpreter for your virtual environment (`.venv`).
3. Press `F5` or go to the Run and Debug side rail and select one of the following configurations:
   - **`Debug FastAPI (Uvicorn)`**: Runs the Python backend debugger (starts Uvicorn on **port 8080** to avoid conflicts with a normal run on port 8000).
   - **`Debug Frontend (Chrome)`**: Attaches a VS Code JS debugger to your Chrome browser targeting `http://127.0.0.1:8080` to step through [app.js](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/static/app.js) directly inside VS Code.
   - **`Debug Full Stack (Backend + Chrome)`**: Launches both at the same time for unified debugging on **port 8080**.
4. Set breakpoints in Python files ([main.py](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/main.py) / [agents.py](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/agents.py)) and/or JavaScript files ([app.js](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/static/app.js)).

> [!TIP]
> **Debugging JavaScript in Browser DevTools**:
> If you prefer not to use VS Code configurations, you can debug [app.js](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/static/app.js) by opening the browser, pressing `F12` to open Developer Tools, navigating to the **Sources** tab, opening `app.js` (press `Ctrl+P` and search `app.js`), and placing breakpoints directly on the line numbers.

> [!NOTE]
> **Timeout & Startup Polling Behavior**:
> - **Ollama / ChatOllama Client**: We dynamically set a 1-hour timeout (`timeout=3600`) when a debugger is active or `DEBUG_MODE=true` is set. In normal run modes, it defaults to a standard 2-minute timeout (`timeout=120`) to catch hangs quickly.
> - **Uvicorn / FastAPI**: There is no backend request timeout limit.
> - **Browser / Frontend**: Browsers have a hardcoded 2-minute timeout for pending HTTP requests. If you pause on a breakpoint for more than 2 minutes, the browser might show a network error. Since state is saved persistently, simply **refresh the browser** and select your active session from the sidebar history to continue exactly where you left off.
> - **Concurrrent Polling Safe**: We pre-save the initial session to SQLite in [main.py](file:///d:/Tushar/BITS/4th_SEM/My_Project/Project_work/main.py) before starting execution, preventing parallel client polls from throwing a 404 "Session not found" error when paused in the debugger during startup. We also isolate new sessions from the rehydration logic during initialization to prevent memory overwrites in the LangGraph checkpointer.

---

## 8. Testing Scenarios & Verification

### Automated Integration Test Suite
To verify the end-to-end multi-agent pipeline and PDF generation programmatically:
```powershell
python Project_work/test_backend.py
```

### Manual Testing Reference
Open [test_sample.txt](file:///d:/Tushar/BITS/4th_SEM/My_Project/test_sample.txt) to copy-paste real scenario scripts.
- **Scenario 1-3**: Vague input and duplication checks.
- **Scenario 4-6**: Feature additions (Virtual Shipping, Strategy Inventory).
- **Scenario 7-9**: System errors (Checkout deadlocks, Catalogue attributes view crashes).
- **Scenario 10**: Compliance correction loops (Voucher expirations triggering policy checks).
