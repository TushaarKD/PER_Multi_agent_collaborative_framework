# Multi-Agent Collaborative Framework

An automated pre-development enterprise software planning dashboard. The system orchestrates specialized business, tech, and quality gate agents in a stateful pipeline powered by LangGraph, SQLite, and ChromaDB. It targets a real-world enterprise codebase (Django-Oscar) to analyze AST impacts, search historical resolutions, cross-validate compliance policies, and compile sprint boards.

---

## Technical Features

1. **Enterprise Repository Integration (Django-Oscar)**:
   * Dynamically runs syntactic AST scans using python code scanners.
   * Restricts analysis scope to target modules (e.g. checkout, shipping, partner) matching request terms to keep LLM context clean.

2. **Git History & Hotspots**:
   * Analyzes actual repository commits to output developer familiarity rosters and codebase modification hotspots, mapping tasks dynamically to top historic contributors based on active skills and capacity limits.

3. **Operational Logs & Incidents**:
   * Simulates real e-commerce production crashes (deadlocks, payment latency, and view crashes). Serves as diagnostic entry points for pre-development patching plans.

4. **Graph-RAG Coupling**:
   * Employs static module dependency layouts to trace downstream modular side-effects (e.g. changes in catalogue propagating up to basket and order placement views).

5. **Security & Governance Gatekeeping (Quality Critic)**:
   * Audits generated checkouts and databases task cards against strict corporate coding policies (e.g. enforcing transaction boundaries, prohibiting raw SQL cursor actions, and enforcing timeouts on external Stripe APIs).
   * Automatically loops back to PM requirements nodes for self-correction if policy compliance checks fail.

6. **Interactive Cancel Flows**:
   * Allows the user to cancel analysis in the middle of a wizard run.
   * Provides a dual option to either **Keep in History** (resets the screen but leaves the session row in SQLite and sidebar to resume later) or **Delete Permanently** (sends an API DELETE call to wipe the session metadata and database history).

---

## Visual Design (Slate Light Mode)

The UI has been customized to look clean, high-contrast, and editorial:
* **Backgrounds**: Soft slate gray/off-white (`#f8fafc` / `#ffffff`) with hairline borders (`#e2e8f0`).
* **Interactive Elements**: Royal blue accents (`#2563eb`) and solid charcoal buttons (`#0f172a`) with crisp hover transitions. No neon glows or glassmorphic blur filters are used.
* **Console Pane**: The build terminal logs drawer (`#live-console`) at the bottom of the workspace remains dark, styled with static high-contrast light text colors to guarantee readability.

---

## Local Model Configuration (Ollama)

The orchestration layer is configured to use the following local model hierarchy:
* **Main LLM**: `hf.co/unsloth/Qwen2.5-Coder-7B-Instruct-GGUF:Q8_0` (optimized for code repositories and JSON schema compliance).
* **Backup LLM**: `hf.co/unsloth/Qwen3.5-9B-GGUF:Q8_0` (8-bit General model).
* **Reasoning Suppression**: A global instruction is automatically appended to prompt templates to suppress `<think>` tag generation. This guarantees high speed and prevents formatting crashes during JSON validation.

---

## Quick Start Guide

### Step 1: Virtual Environment Setup
Ensure Python virtual environment is activated and dependencies are loaded:
```powershell
.\.venv\Scripts\activate
pip install -r Project_work/requirements.txt
```

### Step 2: Initialize and Seed Vector Databases
Seed ChromaDB collections with Django-Oscar system documents and historical issue histories:
```powershell
python Project_work/db_manager.py
```

### Step 3: Start the Backend Web Server
Run Uvicorn to serve the API on port 8000:
```powershell
uvicorn Project_work.main:app --reload
```

### Step 4: Open the Dashboard
Access the interface in your browser:
```
http://127.0.0.1:8000/
```

---

## Testing Scenarios
Refer to [test_sample.txt](file:///d:/Tushar/BITS/4th_SEM/My_Project/test_sample.txt) in the root workspace folder for 10 copy-pasteable scenarios covering vague requests, detailed feature enhancements, system trace logs, and policy violation loops.
