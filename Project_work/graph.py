# Project_work/graph.py
# pyrefly: ignore [missing-import]
from typing import TypedDict, List, Dict, Any, Optional
# pyrefly: ignore [missing-import]
from langgraph.graph import StateGraph, START, END
# pyrefly: ignore [missing-import]
from langgraph.checkpoint.memory import MemorySaver

# Import agent nodes
from agents import (
    requirements_agent_node,
    impact_agent_node,
    estimator_agent_node,
    task_breakdown_agent_node,
    critic_agent_node
)

# ----------------------------------------------------
# 1. State Definition
# ----------------------------------------------------

class AgentState(TypedDict):
    task_id: str
    client_request: str
    is_vague: bool
    vague_reason: str
    clarification_questions: List[str]
    clarification_logs: List[Dict[str, Any]] # Stores dynamic lists of Q/A history
    requirements: Dict[str, Any]
    user_requirements: Dict[str, Any]
    original_requirements: Dict[str, Any]
    impact_analysis: Dict[str, Any]
    estimation: Dict[str, Any]
    user_estimation: Dict[str, Any]
    sprint_backlog: List[Dict[str, Any]]
    critic_passed: bool
    critic_feedback: str
    next_action: str
    agent_logs: List[str]

# ----------------------------------------------------
# 2. Conditional Edge Routes
# ----------------------------------------------------

def route_after_requirements(state: AgentState) -> str:
    """Decides if graph halts for client clarification or proceeds to system impact analysis."""
    if state.get("is_vague", False):
        return "clarify_halt"
    return "analyze_impact"

def route_after_critic(state: AgentState) -> str:
    """Decides if the final report quality is passed, or if we need self-correction rerouting."""
    if state.get("critic_passed", False):
        return "complete"
    return "refine"

# ----------------------------------------------------
# 3. Graph Construction
# ----------------------------------------------------

# Initialize graph builder
builder = StateGraph(AgentState)

# Add Node mapping
builder.add_node("requirements_node", requirements_agent_node)
builder.add_node("impact_node", impact_agent_node)
builder.add_node("estimation_node", estimator_agent_node)
builder.add_node("task_breakdown_node", task_breakdown_agent_node)
builder.add_node("critic_node", critic_agent_node)

# Set starting point
builder.add_edge(START, "requirements_node")

# Requirements routing edge (can loop back to re-run with answers)
builder.add_conditional_edges(
    "requirements_node",
    route_after_requirements,
    {
        "clarify_halt": "requirements_node", # Breakpoint 1 (Vague Input): Loops back to re-run requirements node with answers
        "analyze_impact": "impact_node"
    }
)

# Core pipeline execution edges
builder.add_edge("impact_node", "estimation_node")

# Breakpoint 2 & 3 handles HITL approvals during compilation runtime.
# We will intercept the graph *after* the requirements node and *after* the estimation node.
# Wait, we do this by defining the compile-level interrupts.
builder.add_edge("estimation_node", "task_breakdown_node")
builder.add_edge("task_breakdown_node", "critic_node")

# Critic validation evaluation routing
builder.add_conditional_edges(
    "critic_node",
    route_after_critic,
    {
        "complete": END,
        "refine": "requirements_node"  # Critic auto-corrections trigger feedback loop to PM
    }
)

# Enable state memory checkpointer to store thread states for HITL breakpoints
memory = MemorySaver()

# Compile the workflow graph
# Interrupts are set:
# - after 'requirements_node' to let user modify functional/non-functional requirements
# - after 'estimation_node' to let user modify effort metrics/risks before tasks are built
compiled_graph = builder.compile(
    checkpointer=memory,
    interrupt_after=["requirements_node", "impact_node", "estimation_node", "task_breakdown_node"]
)

print("LangGraph Multi-Agent Workflow compiled successfully with checkpoint memory support.")
