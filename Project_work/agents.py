# Project_work/agents.py
import os
import json
import logging
from typing import List, Dict, Any, Optional
# pyrefly: ignore [missing-import]
from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger("app")

# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field
# pyrefly: ignore [missing-import]
from langchain_ollama import ChatOllama
# pyrefly: ignore [missing-import]
from langchain_core.prompts import ChatPromptTemplate
# pyrefly: ignore [missing-import]
from langchain_core.output_parsers import JsonOutputParser

# Import our custom database manager and codebase scanner
from db_manager import search_docs, search_tickets, get_team_roster
from code_scanner import CodeScanner

# Read model configuration from environment or default to llama3
MODEL_NAME = os.getenv("LLM_MODEL", "hf.co/unsloth/gemma-4-12B-it-qat-GGUF:UD-Q4_K_XL")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")


print(f"Connecting agents to local Ollama LLM: {MODEL_NAME} at {OLLAMA_HOST}")
llm = ChatOllama(
    model=MODEL_NAME,
    base_url=OLLAMA_HOST,
    temperature=0.1,
    format="json"  # Instruct Ollama to force JSON mode
)

# ----------------------------------------------------
# 1. Pydantic Schemas for Structured Agent Output
# ----------------------------------------------------

class RequirementItem(BaseModel):
    id: str = Field(description="Unique requirement ID (e.g. REQ-001)")
    desc: str = Field(description="Actionable description of the requirement")
    priority: str = Field(description="High, Medium, or Low")

class RequirementsOutput(BaseModel):
    is_vague: bool = Field(description="True if the request is too short/ambiguous and requires clarification questions")
    clarification_questions: List[str] = Field(default=[], description="List of 3 targeted questions if is_vague is True")
    functional: List[RequirementItem] = Field(default=[], description="List of functional requirements if is_vague is False")
    non_functional: List[RequirementItem] = Field(default=[], description="List of non-functional requirements if is_vague is False")

class ImpactOutput(BaseModel):
    modified_files: List[str] = Field(description="List of existing files in simulated_repo that need modification")
    new_files: List[str] = Field(description="List of new files that need to be created")
    database_tables: List[str] = Field(description="List of database tables affected or to be added")
    justification: str = Field(description="Architectural reason for these changes")

class RiskItem(BaseModel):
    risk: str = Field(description="Potential risk/bottleneck identified")
    mitigation: str = Field(description="Actionable mitigation step")

class EstimationOutput(BaseModel):
    optimistic_hours: int = Field(description="Min hours required")
    expected_hours: int = Field(description="Realistic expected hours")
    pessimistic_hours: int = Field(description="Max hours required in worst-case")
    confidence_rating: str = Field(description="High, Medium, or Low")
    risk_register: List[RiskItem] = Field(description="Identified risks and mitigation strategies")
    justification: str = Field(description="Reasoning behind these hour estimates")

class TaskItem(BaseModel):
    task_id: str = Field(description="Task identifier (e.g. TSK-01)")
    title: str = Field(description="Task title")
    description: str = Field(description="Detailed engineering task checklist/action steps")
    estimated_hours: int = Field(description="Effort allocated for this task")
    skill_required: str = Field(description="Skills required: Backend, Database, or Frontend")
    assigned_developer: str = Field(description="Name and title of recommended developer from roster")

class TaskBreakdownOutput(BaseModel):
    sprint_backlog: List[TaskItem] = Field(description="Sprint-ready backlog task cards")

class CriticOutput(BaseModel):
    validation_passed: bool = Field(description="True if all agent outputs are consistent and complete")
    feedback: str = Field(description="Detailed critique and directions for correction if validation_passed is False")

# Helper to run a structured LLM query using JsonOutputParser
def query_structured_llm(prompt_template: str, variables: Dict[str, Any], parser_schema: Any) -> Dict[str, Any]:
    parser = JsonOutputParser(pydantic_object=parser_schema)
    prompt = ChatPromptTemplate.from_template(prompt_template)
    
    # Inject formatting instructions to the prompt variables
    variables["format_instructions"] = parser.get_format_instructions()
    
    chain = prompt | llm | parser
    try:
        response = chain.invoke(variables)
        if isinstance(response, dict) and "properties" in response and isinstance(response["properties"], dict):
            return response["properties"]
        return response
    except Exception as e:
        print(f"Error parsing JSON output: {str(e)}")
        # Fallback raw parsing logic if JSON mode returns issues
        fallback_prompt = prompt.format(**variables)
        raw_res = llm.invoke(fallback_prompt)
        try:
            # Clean possible markdown wrap
            content = raw_res.content.strip()
            if content.startswith("```json"):
                content = content[7:-3].strip()
            elif content.startswith("```"):
                content = content[3:-3].strip()
            res_dict = json.loads(content)
            if isinstance(res_dict, dict) and "properties" in res_dict and isinstance(res_dict["properties"], dict):
                return res_dict["properties"]
            return res_dict
        except Exception as e_inner:
            print(f"Fatal fallback parsing failure: {str(e_inner)}")
            return {}

# ----------------------------------------------------
# 2. Agent Node Implementations for LangGraph
# ----------------------------------------------------

def requirements_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Business PM Agent - extracts requirements or triggers clarification."""
    logger.info("Requirements Analyzer Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("Product Manager: Analyzing prompt detail and checking for vagueness...")
    
    prompt = """
    You are a Senior Product Manager. Your role is to analyze a raw client feature request.
    Analyze the following request: "{client_request}"
    Previous user clarification responses (if any): {clarification_responses}

    CRITICAL DECISION RULE:
    Check if the request is short (less than 15 words) or vague.
    - If it is vague or short, you MUST set "is_vague" to true and list exactly 3 clarifying questions in "clarification_questions".
    - If it is detailed and clear, set "is_vague" to false.

    Provide your output in the schema format.
    {format_instructions}
    """
    
    clarification_logs = state.get("clarification_logs", [])
    responses_str = ""
    for log in clarification_logs:
        for q, a in zip(log.get("questions", []), log.get("user_responses", [])):
            responses_str += f"\nQuestion: {q}\nAnswer: {a}\n"
            
    variables = {
        "client_request": state.get("client_request", ""),
        "clarification_responses": responses_str or "None yet"
    }
    
    result = query_structured_llm(prompt, variables, RequirementsOutput)
    
    # Update state variables
    updated_state = {}
    if result.get("is_vague"):
        updated_state["is_vague"] = True
        logger.info(f"PM Agent - request is vague. Questions generated: {result.get('clarification_questions')}")
        logs.append("Product Manager: Request is vague. Awaiting client clarifications.")
        # Store questions for breakpoint interruption
        updated_state["next_action"] = "wait_for_clarification"
        updated_state["clarification_questions"] = result.get("clarification_questions", [])
    else:
        updated_state["is_vague"] = False
        logger.info(f"PM Agent - requirements extracted functional={len(result.get('functional', []))}, non-functional={len(result.get('non_functional', []))}")
        logs.append("Product Manager: Successfully drafted requirements. Awaiting PM/User review.")
        updated_state["requirements"] = {
            "functional": result.get("functional", []),
            "non_functional": result.get("non_functional", [])
        }
        updated_state["next_action"] = "wait_for_req_approval" # Trigger HITL breakpoint
        
    updated_state["agent_logs"] = logs
    return updated_state


def impact_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """System Architect Agent - traces files, routes, and DB impacts."""
    logger.info("Impact Analyzer Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("System Architect: Scanning physical codebase directory and retrieving system design documents...")
    logs.append("System Architect: Performing semantic code search and dependency mapping...")
    
    # Step 1: Scan physical directory structure via AST tools
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sim_repo_path = os.path.join(base_dir, "Project_work", "simulated_repo")
    code_summary = CodeScanner.get_codebase_summary(sim_repo_path)
    
    # Step 2: Search architectural documents in vector database (RAG)
    reqs_list = [r["desc"] for r in state["requirements"]["functional"]]
    query_str = " ".join(reqs_list)
    rag_docs = search_docs(query_str, limit=2)
    rag_docs_str = "\n".join([d["document"] for d in rag_docs])
    
    prompt = """
    You are a Principal Software Architect. Your job is to identify the precise system impact of a requirements list on our codebase.
    
    Requirements to implement:
    {requirements}
    
    RAG System Architecture Info:
    {rag_docs}
    
    Live Source Code AST Summary:
    {codebase_summary}
    
    Instructions:
    Identify:
    1. Which existing files in simulated_repo need modification (choose only from: models.py, routes.py, services/cart.py, services/payment.py, services/inventory.py).
    2. Which new files need to be created (e.g. services/stripe_provider.py).
    3. Which database tables need updates/creation.
    
    Provide your output in the schema format.
    {format_instructions}
    """
    
    variables = {
        "requirements": json.dumps(state["requirements"]),
        "rag_docs": rag_docs_str,
        "codebase_summary": code_summary
    }
    
    result = query_structured_llm(prompt, variables, ImpactOutput)
    logger.info(f"System Architect - completed. Modified files: {result.get('modified_files')}, new files: {result.get('new_files')}, DB tables: {result.get('database_tables')}")
    logs.append(f"System Architect: Code impact mapping completed. Target modifications: {len(result.get('modified_files', []))} files, {len(result.get('new_files', []))} new files.")
    
    return {
        "impact_analysis": {
            "modified_files": result.get("modified_files", []),
            "new_files": result.get("new_files", []),
            "database_tables": result.get("database_tables", []),
            "justification": result.get("justification", "")
        },
        "agent_logs": logs
    }


def estimator_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Delivery Lead Agent - computes effort (3-point) and identifies risks."""
    logger.info("Effort & Risk Estimator Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("Delivery Lead: Retrieval of similar past tickets from database in progress...")
    logs.append("Delivery Lead: Calculating 3-point estimation (optimistic, expected, pessimistic)...")
    
    # RAG search for historical similar tickets
    reqs_list = [r["desc"] for r in state["requirements"]["functional"]]
    query_str = " ".join(reqs_list)
    hist_tickets = search_tickets(query_str, limit=2)
    
    hist_tickets_str = ""
    for ticket in hist_tickets:
        meta = ticket["metadata"]
        hist_tickets_str += (
            f"\nTicket: {meta['ticket_id']} - {meta['title']}\n"
            f"Details: {ticket['document']}\n"
            f"Estimated Hours: {meta['estimated_hours']} | Actual Hours Spent: {meta['actual_hours']}\n"
            f"Risks Encountered: {meta['risks']}\n"
        )
        
    prompt = """
    You are a Scrum Master and Delivery Lead. Your role is to estimate the software implementation effort and construct a Risk Register.
    
    Current Requirements:
    {requirements}
    
    Target Code Impact:
    {impact_analysis}
    
    Historical Reference Tickets (Actual vs Estimated Hours):
    {hist_tickets}
    
    Instructions:
    1. Calculate a Three-Point Estimate (Optimistic, Expected, Pessimistic hours) based on codebase impact and historical ticket rates.
    2. Identify key risks (database locking, webhook latencies) and outline clear mitigations.
    
    Provide your output in the schema format.
    {format_instructions}
    """
    
    variables = {
        "requirements": json.dumps(state["requirements"]),
        "impact_analysis": json.dumps(state["impact_analysis"]),
        "hist_tickets": hist_tickets_str or "No historical tickets matched."
    }
    
    result = query_structured_llm(prompt, variables, EstimationOutput)
    logger.info(f"Delivery Lead - expected hours={result.get('expected_hours')}, confidence={result.get('confidence_rating')}, risks count={len(result.get('risk_register', []))}")
    logs.append("Delivery Lead: Effort and Risk assessment completed. Awaiting lead approval.")
    
    return {
        "estimation": {
            "optimistic_hours": result.get("optimistic_hours", 0),
            "expected_hours": result.get("expected_hours", 0),
            "pessimistic_hours": result.get("pessimistic_hours", 0),
            "confidence_rating": result.get("confidence_rating", "Medium"),
            "risk_register": result.get("risk_register", []),
            "justification": result.get("justification", "")
        },
        "next_action": "wait_for_est_approval", # Trigger HITL breakpoint
        "agent_logs": logs
    }


def task_breakdown_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Tech Lead Agent - breaks down tasks and maps developers based on skills/capacity."""
    logger.info("Task Breakdown Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("Tech Lead: Fetching team roster capacity and active skill sets...")
    logs.append("Tech Lead: Deconstructing requirements into backlog sprint tasks...")
    
    # Retrieve mock developer roster
    roster = get_team_roster()
    roster_str = json.dumps(roster, indent=2)
    
    prompt = """
    You are a Tech Lead. Your job is to convert requirements, codebase impact, and effort hours into sprint-ready developer task cards.
    
    Requirements:
    {requirements}
    
    Impacted Files & DB:
    {impact_analysis}
    
    Total Estimated Hours: {expected_hours} hours.
    
    Available Developer Roster (with skill tags and available sprint capacity):
    {roster}
    
    Instructions:
    1. Divide the effort into individual, task-level cards (e.g. database migrations, API endpoint, service code, integration tests).
    2. Match each task to a recommended developer from the roster based on:
       - Skill fit (Database tasks -> Database Specialist, Backend API -> Backend Dev).
       - Capacity check (Sum of allocated task hours must not exceed developer's available_sprint_hours).
    
    Provide your output in the schema format.
    {format_instructions}
    """
    
    variables = {
        "requirements": json.dumps(state["requirements"]),
        "impact_analysis": json.dumps(state["impact_analysis"]),
        "expected_hours": state["estimation"]["expected_hours"],
        "roster": roster_str
    }
    
    result = query_structured_llm(prompt, variables, TaskBreakdownOutput)
    logger.info(f"Tech Lead - sprint backlog generated. Allocated tasks count: {len(result.get('sprint_backlog', []))}")
    logs.append(f"Tech Lead: Backlog construction finished. {len(result.get('sprint_backlog', []))} tasks generated and allocated.")
    
    return {
        "sprint_backlog": result.get("sprint_backlog", []),
        "agent_logs": logs
    }


def critic_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Quality QA Agent - runs cross-consistency checks on the entire state."""
    logger.info("Quality Critic Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("Quality Critic: Running validation logic and constraints verification...")
    
    prompt = """
    You are an automated Quality Gate/Critic. Review the consolidated output of the multi-agent planning pipeline for consistency.
    
    State details to review:
    - Requirements: {requirements}
    - Impact Analysis: {impact_analysis}
    - Estimation: {estimation}
    - Task Breakdown & Resource Allocations: {sprint_backlog}
    
    Validation Rules:
    1. Scope coverage: Does the task backlog cover all new/modified files and databases list?
    2. Hourly logic: Is the sum of estimated task hours roughly equal to the total expected effort estimation hours (+/- 2 hours)?
    3. Resource constraint: Are developers allocated tasks matching their skills?
    
    If any check fails, set validation_passed=False and write detailed corrective feedback.
    If all checks pass, set validation_passed=True and leave feedback as empty.
    
    {format_instructions}
    """
    
    variables = {
        "requirements": json.dumps(state["requirements"]),
        "impact_analysis": json.dumps(state["impact_analysis"]),
        "estimation": json.dumps(state["estimation"]),
        "sprint_backlog": json.dumps(state.get("sprint_backlog", []))
    }
    
    result = query_structured_llm(prompt, variables, CriticOutput)
    
    validation_passed = result.get("validation_passed", False)
    feedback = result.get("feedback", "")
    
    if validation_passed:
        logger.info("Quality Critic - validation passed successfully.")
        logs.append("Quality Critic: Consolidated output checks passed. Preparing PDF report compilation...")
    else:
        logger.info(f"Quality Critic - validation failed. Feedback: {feedback}")
        logs.append(f"Quality Critic: Rerouting for corrections. Feedback: {feedback}")
        
    return {
        "critic_feedback": feedback,
        "critic_passed": validation_passed,
        "next_action": "complete" if validation_passed else "re-route",
        "agent_logs": logs
    }
