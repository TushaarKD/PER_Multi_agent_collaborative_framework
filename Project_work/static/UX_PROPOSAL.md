# Design Proposal: Enhancing UI Observability & Agent Synchronization

This document proposes key UI/UX improvements to make the **Multi-Agent Collaborative Framework (MCF)** dashboard more explainable, transparent, and visually synchronized with the background agent activities.

---

## 1. Current Pain Points & Opportunities

```mermaid
graph TD
    UI[Frontend UI: 5 Steps] <--> API[FastAPI Server]
    API <--> LG[LangGraph Execution]
    
    subgraph LG Nodes
        PM[Product Manager]
        SA[System Architect]
        DL[Delivery Lead]
        TL[Tech Lead]
        QC[Quality Critic]
    end
```

1. **The "Black Box" Spinner**:
   * Currently, transitions between screens display a generic spinning loader (e.g. `Analyzing codebase...`).
   * Because the local LLM runs sequentially across multiple nodes (e.g., Stage 3 runs the *System Architect* and then the *Delivery Lead*; Stage 4 runs the *Tech Lead* and then the *Quality Critic*), the user is left in the dark about which agent is currently executing or what tools are being utilized.
2. **Layout & Real Estate**:
   * The active thread identifier, status badge, cancel button, and stage wizard indicators are all crammed into a single header bar. This makes the layout feel cramped and limits space for status updates.
3. **Loopback Disorientation**:
   * If the **Quality Critic** rejects the plan at Stage 5, the UI suddenly jumps back to Stage 3. Without a strong visual transition, this correction loop can feel like a glitch rather than an active self-correcting agent protocol.

---

## 2. Restructured Header: The Double-Decker Layout

To organize controls and give each element its proper importance, we propose splitting the header into two distinct rows:

### Row 1: Session Status & Actions (Top Bar)
* **Left**: 
  * **Active Session ID** (with copy-to-clipboard shortcut).
  * **Live Agent Status Badge**: Instead of generic state names (like `AWAITING_EST_APPROVAL`), it shows the current active actor, e.g., `Active Actor: Delivery Lead (Reviewing Risk Mitigations)`.
* **Right**:
  * **Cancel Analysis Button** (prominent red accent, opens modal).
  * **System Health Monitor**: A tiny dot indicator showing local LLM health and last-query latency (e.g., `● LLM Ready | 2.4s`).

### Row 2: Wizard Stage Pipeline (Bottom Bar)
* Spans the full width immediately below Row 1.
* A clear, editorial progress line tracking the 5 stages:
  `[1. Enter Request]` ➔ `[2. Scope Clarification]` ➔ `[3. Requirements Validation]` ➔ `[4. Impact & Estimation]` ➔ `[5. Sprint Allocation]`
* **Correction Loop Visualization**: If the Critic fails, display a curved, dashed red connector line pointing back from Stage 5 to Stage 3 to show the loop route.

---

## 3. Dynamic Progress Loader (Replacing the Spinning Circle)

Instead of a generic loading overlay, we will implement an **Interactive Agent Team Timeline Card** inside the loader overlay.

When a background process is running, the loader will display a card listing the sequence of agents that execute in that phase:

```text
┌─────────────────────────────────────────────────────────────┐
│                 COLLABORATIVE AGENT PIPELINE                │
│                                                             │
│  ●  Product Manager Agent      [✓ Analyzing Scope]          │
│  ⏳ System Architect Agent      [⚡ Scanning AST Code...]    │
│  ○  Delivery Lead Agent        [⌛ Awaiting RAG Tickets]     │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### Stage-by-Stage Loader Progress States

#### Transition: Stage 1/2 ➔ Stage 3 (Requirements Extraction)
* **PM Agent**: Running ➔ Green check `✓ Requirements Extracted`
* **Architect / Delivery Lead**: (Marked as `Pending` or `Skipped` for this phase)

#### Transition: Stage 3 ➔ Stage 4 (Codebase Scan & Estimation)
* **System Architect**: Running `⚡ Scanning codebase AST & RAG...` ➔ `✓ Found 3 files & 1 table`
* **Delivery Lead**: Running `⚡ Pulling historic effort benchmarks...` ➔ `✓ Effort Calculated`

#### Transition: Stage 4 ➔ Stage 5 (Task Breakdown & Audit)
* **Tech Lead**: Running `⚡ Building sprint task board & assigning devs...` ➔ `✓ Backlog Generated`
* **Quality Critic**: Running `⚡ Auditing security, DB, and network rules...` ➔ `✓ Audit Passed` OR `✗ Failed DB-01 Compliance`

---

## 4. Visual Synchronization: Agent Avatars & Badges

To make it immediately clear which agent is responsible for each view, we will add **Agent Role Badges** to the cards:

* **Stage 2 (Clarification)**:
  * A badge labeled `[Product Manager Agent]` with a blue border/avatar.
* **Stage 3 (Requirements Board)**:
  * A badge labeled `[Product Manager Agent (Awaiting Approval)]` to show that the PM has handed over the draft for user confirmation.
* **Stage 4 (Impact & Estimation)**:
  * A double badge: `[System Architect]` (purple) for files and tables, and `[Delivery Lead]` (orange) for effort sliders and risks.
* **Stage 5 (Sprint Board & Compliance)**:
  * A double badge: `[Tech Lead]` (indigo) for the Kanban board developer assignments, and `[Quality Critic]` (red/green depending on audit results) for the security checklist.

---

## 5. Technical Implementation Options for Syncing Backend States

To drive the dynamic loader checklist, the frontend must know which node is executing in real-time. We have two architectural options:

### Option A: Server-Sent Events (SSE) (Recommended)
* **How it works**: The FastAPI server streams execution updates using standard SSE. As LangGraph transitions from `requirements_node` to `impact_node`, it emits a SSE message.
* **Pros**: Real-time, highly synchronous, feels extremely modern and state-of-the-art.
* **Cons**: Requires refactoring API endpoints to return a generator stream.

### Option B: Progressive Client-Side Simulation & Log Polling
* **How it works**: Since the frontend already polls the `/status` endpoint, we can expand `/status` or `/logs` to return the detailed `agent_logs` lines in real-time. The frontend parses the latest log line (e.g., if log contains `"System Architect: Scanning..."`, set Architect to active).
* **Pros**: No changes to FastAPI request routing structures. The client just reacts to changes in state values.
* **Cons**: Polling has a 1-2 second delay.

---

## 6. Should we split or increase the 5 steps?

### Suggestion: Keep 5 Steps, but Enhance Visual Sub-Steps
Adding more wizard steps would force the user to click "Next" or "Confirm" more times, slowing down their workflow. 
Instead of adding steps to the top bar, we should represent sub-steps **within** the loader and the logs, keeping the workflow fast while making agent actions fully visible.

---

## Summary of Benefits
* **Transparency**: The user knows exactly what each agent is doing.
* **Clarity**: The double-decker header organizes metadata logically.
* **Aesthetics**: Glassmorphism status cards and glowing pulse dots elevate the interface to a premium enterprise grade.
