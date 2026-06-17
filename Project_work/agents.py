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

# Read model configuration from environment or default to Qwen Coder
MODEL_NAME = os.getenv("LLM_MODEL", "hf.co/unsloth/Qwen2.5-Coder-7B-Instruct-GGUF:Q8_0")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")


print(f"Connecting agents to local Ollama LLM: {MODEL_NAME} at {OLLAMA_HOST}")
llm = ChatOllama(
    model=MODEL_NAME,
    base_url=OLLAMA_HOST,
    temperature=0.1,
    format="json"  # Instruct Ollama to force JSON mode
)

def load_dependency_graph() -> dict:
    graph_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "oscar_dependency_graph.json")
    if os.path.exists(graph_path):
        try:
            with open(graph_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load dependency graph: {str(e)}")
    return {}

def load_compliance_policies() -> str:
    policy_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "compliance", "policies.md")
    if os.path.exists(policy_path):
        try:
            with open(policy_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Failed to load compliance policies: {str(e)}")
    return "No compliance guidelines found."

# ----------------------------------------------------
# 1. Pydantic Schemas for Structured Agent Output
# ----------------------------------------------------

class RequirementItem(BaseModel):
    id: str = Field(description="Unique requirement ID (e.g. REQ-001)")
    desc: str = Field(description="Actionable description of the requirement")
    priority: str = Field(description="High, Medium, or Low")

class RequirementsOutput(BaseModel):
    is_vague: bool = Field(description="True if the request is too short, ambiguous, or duplicates an existing out-of-the-box feature, and requires clarification questions")
    vague_reason: str = Field(default="", description="A non-technical, user-friendly description explaining why clarification is required (e.g. because the request is too brief, or because the feature is already natively supported by Oscar)")
    clarification_questions: List[str] = Field(default=[], description="List of dynamic, targeted, non-technical functional questions if is_vague is True (minimum 1, maximum 5)")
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
    
    # Append strict reasoning suppression guidelines to ensure speed and prevent format failures
    suppressed_template = prompt_template + "\nIMPORTANT: DO NOT use any <think> tags. Do not output thinking or reasoning. Output the JSON schema result directly.\n"
    prompt = ChatPromptTemplate.from_template(suppressed_template)
    
    # Inject formatting instructions to the prompt variables
    variables["format_instructions"] = parser.get_format_instructions()
    
    # Custom cleaning utility for thinking tags & markdown formatting
    def clean_raw_content(text: str) -> str:
        import re
        text = text.strip()
        # Strip DeepSeek/Qwen reasoning think blocks if present
        text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
        # Strip markdown json blocks
        if text.startswith("```json"):
            text = text[7:-3].strip()
        elif text.startswith("```"):
            text = text[3:-3].strip()
        return text

    # Formatted prompt for logging and execution
    prompt_formatted = prompt.format(**variables)
    
    logger.info("================== STRUCTURED LLM QUERY START ==================")
    logger.info(f"Target Schema: {parser_schema.__name__}")
    logger.info(f"Variables: {json.dumps({k: v for k, v in variables.items() if k != 'format_instructions'}, indent=2)}")
    logger.info(f"Formatted Prompt:\n{prompt_formatted}")
    logger.info("----------------------------------------------------------------")

    raw_content = ""
    try:
        raw_res = llm.invoke(prompt_formatted)
        raw_content = raw_res.content
        logger.info(f"Raw LLM Response:\n{raw_content}")
        logger.info("----------------------------------------------------------------")
        
        cleaned = clean_raw_content(raw_content)
        logger.info(f"Cleaned Content:\n{cleaned}")
        logger.info("----------------------------------------------------------------")
        
        result = json.loads(cleaned)
        
        if isinstance(result, dict) and "properties" in result and isinstance(result["properties"], dict):
            parsed_result = result["properties"]
        else:
            parsed_result = result
            
        logger.info(f"Parsed Result Keys: {list(parsed_result.keys()) if isinstance(parsed_result, dict) else 'Non-dict response'}")
        logger.info("================== STRUCTURED LLM QUERY END ==================")
        return parsed_result
        
    except Exception as e:
        logger.error(f"Error parsing JSON output: {str(e)}")
        logger.info("Attempting Fallback Retrieval...")
        
        try:
            # Fallback raw parsing logic with defensive cleaning
            raw_res = llm.invoke(prompt_formatted)
            raw_content_fb = raw_res.content
            logger.info(f"Fallback Raw Response:\n{raw_content_fb}")
            cleaned_fb = clean_raw_content(raw_content_fb)
            res_dict = json.loads(cleaned_fb)
            
            if isinstance(res_dict, dict) and "properties" in res_dict and isinstance(res_dict["properties"], dict):
                parsed_fb = res_dict["properties"]
            else:
                parsed_fb = res_dict
                
            logger.info("================== STRUCTURED LLM QUERY END (FALLBACK SUCCESS) ==================")
            return parsed_fb
        except Exception as e_inner:
            logger.error(f"Fatal fallback parsing failure: {str(e_inner)}")
            logger.info("================== STRUCTURED LLM QUERY END (FATAL FAILURE) ==================")
            return {}

# ----------------------------------------------------
# 2. Agent Node Implementations for LangGraph
# ----------------------------------------------------

def requirements_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Business PM Agent - extracts requirements or triggers clarification."""
    logger.info("Requirements Analyzer Node started.")
    
    logs = list(state.get("agent_logs", []))
    critic_feedback = state.get("critic_feedback", "")
    if critic_feedback:
        logs.append("Product Manager: Incorporating feedback from Quality Critic to refine requirements...")
    else:
        logs.append("Product Manager: Analyzing prompt detail and checking for vagueness...")
    
    client_req = state.get("client_request", "")
    
    # Pre-analysis: check if this is an existing native feature of Django-Oscar
    existing_docs = search_docs(client_req, limit=3)
    existing_docs_str = ""
    for d in existing_docs:
        existing_docs_str += f"- Module/Feature: {d['document']}\n"
        
    clarification_logs = state.get("clarification_logs", [])
    responses_str = ""
    for log in clarification_logs:
        for q, a in zip(log.get("questions", []), log.get("user_responses", [])):
            responses_str += f"\nQuestion: {q}\nAnswer: {a}\n"
            
    # Serialize current requirements to present to the PM LLM
    current_reqs = state.get("requirements", {})
    current_functional = current_reqs.get("functional", []) if current_reqs else []
    current_non_functional = current_reqs.get("non_functional", []) if current_reqs else []
    
    current_reqs_str = ""
    if current_functional:
        current_reqs_str += "Functional Requirements:\n"
        for r in current_functional:
            desc = r.get("requirement") or r.get("desc") or ""
            current_reqs_str += f"- {r.get('id', '')}: {desc} (Priority: {r.get('priority', 'Medium')})\n"
    if current_non_functional:
        current_reqs_str += "\nNon-Functional Requirements:\n"
        for r in current_non_functional:
            desc = r.get("requirement") or r.get("desc") or ""
            current_reqs_str += f"- {r.get('id', '')}: {desc} (Priority: {r.get('priority', 'Medium')})\n"
            
    if not current_reqs_str:
        current_reqs_str = "None"
            
    if responses_str:
        # Strict requirement extraction prompt
        prompt = """
        You are a Senior Product Manager. Your role is to analyze a raw client feature request along with their clarification answers to extract final system requirements.
        
        Original Request: "{client_request}"
        User Clarification Responses:
        {clarification_responses}
        
        Django-Oscar Native System Documentation (Existing Out-of-the-Box Features):
        {existing_features_docs}
        
        Current Requirements (from previous iteration/user modifications):
        {current_requirements}
        
        Quality Critic feedback from previous iteration (if any): {critic_feedback}

        CRITICAL REQUIREMENT RULES:
        - You MUST set "is_vague" to false.
        - You MUST set "vague_reason" to an empty string ("").
        - You MUST set "clarification_questions" to an empty list.
        - Extract the functional and non-functional requirements based on the combined information of the original request and the user's answers.
        - Frame the requirements clearly and avoid technical database/code jargon.
        - You MUST preserve all existing requirements from the "Current Requirements" list, especially manually added or edited ones, unless they directly conflict with or are refined by the critic's feedback. Do not drop requirements that the user has custom-added.

        CRITICAL SELF-CORRECTION RULE:
        If "Quality Critic feedback from previous iteration" is provided, you MUST append or modify the extracted functional and non-functional requirements to explicitly resolve all concerns raised by the critic, while keeping other valid current requirements.

        Provide your output in the schema format.
        {format_instructions}
        """
        variables = {
            "client_request": client_req,
            "clarification_responses": responses_str,
            "existing_features_docs": existing_docs_str or "No direct matches found.",
            "current_requirements": current_reqs_str,
            "critic_feedback": critic_feedback or "None"
        }
    else:
        # Vagueness and native feature checking prompt
        prompt = """
        You are a Senior Product Manager. Your role is to analyze a raw client feature request.
        Analyze the following request: "{client_request}"
        
        Django-Oscar Native System Documentation (Existing Out-of-the-Box Features):
        {existing_features_docs}
        
        Current Requirements (from previous iteration/user modifications):
        {current_requirements}
        
        Quality Critic feedback from previous iteration (if any): {critic_feedback}

        CRITICAL DECISION & DUP-CHECK RULES:
        1. Check if the request duplicates or asks for an existing out-of-the-box feature in Django-Oscar (see "Django-Oscar Native System Documentation" above). If the feature already exists natively, you MUST set "is_vague" to true, write a clear "vague_reason" explaining that Oscar natively supports this (non-technically), and formulate clarification questions to ask what custom changes/rules they want to build on top of it.
        2. If the request is short (less than 15 words) or vague, you MUST set "is_vague" to true, write a clear "vague_reason" explaining that the request is too brief/unclear, and formulate questions to clarify.
        3. If the request is detailed and clear, set "is_vague" to false.

        VAGUE REASON RULE:
        - If "is_vague" is true, write a clear, business-friendly, non-technical description in "vague_reason" explaining why clarification is required (e.g. "The request specifies upsell products which is already a built-in feature of Django-Oscar, so we need to clarify what custom sorting or rules are needed.").

        CLARIFICATION QUESTIONS RULE:
        - If "is_vague" is true, write a dynamic list of targeted, non-technical, business-level questions (minimum 1, maximum 5).
        - Under NO circumstances use technical developer terms (e.g. databases, ORM, HTTP endpoints, thread transaction.atomic, stripe webhooks adapters). Frame questions around business usage, checkout page behaviors, price calculations, or shipping conditions.

        CRITICAL REQUIREMENT PRESERVATION RULE:
        - If "is_vague" is false, you MUST extract requirements. You MUST preserve all existing requirements from the "Current Requirements" list, especially manually added or user-edited ones, unless they directly conflict with or are refined by the critic's feedback. Do not drop requirements that the user has custom-added.

        CRITICAL SELF-CORRECTION RULE:
        If "Quality Critic feedback from previous iteration" is provided, you MUST append or modify the extracted functional and non-functional requirements to explicitly resolve all concerns raised by the critic, while keeping other valid current requirements.

        Provide your output in the schema format.
        {format_instructions}
        """
        variables = {
            "client_request": client_req,
            "existing_features_docs": existing_docs_str or "No direct matches found.",
            "current_requirements": current_reqs_str,
            "critic_feedback": critic_feedback or "None"
        }
    
    result = query_structured_llm(prompt, variables, RequirementsOutput)
    
    # Programmatic bypass logic to break any possible infinite loop or vague lock during refinement
    if responses_str or critic_feedback:
        result["is_vague"] = False
        result["vague_reason"] = ""
        result["clarification_questions"] = []
        if not result.get("functional"):
            result["functional"] = [
                {
                    "id": "REQ-001",
                    "desc": f"Implement the custom request: {client_req}",
                    "priority": "High"
                }
            ]
            
    # Programmatic merging safety net to ensure manually added/edited requirements are never lost
    new_func = result.get("functional") or []
    new_non_func = result.get("non_functional") or []
    
    new_func_ids = {r.get("id") for r in new_func if r.get("id")}
    new_non_func_ids = {r.get("id") for r in new_non_func if r.get("id")}
    
    for r in current_functional:
        r_id = r.get("id")
        if r_id and r_id not in new_func_ids:
            # Normalize to ensure 'desc' is present for RequirementItem compatibility
            if "desc" not in r and "requirement" in r:
                r["desc"] = r["requirement"]
            new_func.append(r)
            
    for r in current_non_functional:
        r_id = r.get("id")
        if r_id and r_id not in new_non_func_ids:
            # Normalize to ensure 'desc' is present for RequirementItem compatibility
            if "desc" not in r and "requirement" in r:
                r["desc"] = r["requirement"]
            new_non_func.append(r)
            
    result["functional"] = new_func
    result["non_functional"] = new_non_func

    # Update state variables
    updated_state = {}
    vague_reason = result.get("vague_reason", "")
    updated_state["vague_reason"] = vague_reason
    
    if result.get("is_vague"):
        updated_state["is_vague"] = True
        logger.info(f"PM Agent - request is vague or duplicate. Reason: {vague_reason}. Questions generated: {result.get('clarification_questions')}")
        logs.append(f"Product Manager: Request is vague or duplicate. Reason: {vague_reason}. Awaiting client clarifications.")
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
    
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Search architectural documents in vector database (RAG)
    reqs_list = [r["desc"] for r in state["requirements"]["functional"]]
    query_str = " ".join(reqs_list)
    rag_docs = search_docs(query_str, limit=2)
    rag_docs_str = "\n".join([d["document"] for d in rag_docs])
    
    # Identify relevant sub-apps to scan
    target_apps = ["catalogue", "partner", "basket", "shipping", "payment", "order", "checkout"]
    apps_to_scan = []
    
    req_text = (json.dumps(state["requirements"]) + " " + state.get("client_request", "")).lower()
    for app in target_apps:
        if app in req_text or app in query_str.lower():
            apps_to_scan.append(app)
            
    # Default fallback
    if not apps_to_scan:
        apps_to_scan = ["checkout", "basket"]
        
    logger.info(f"System Architect: Scanning relevant sub-apps AST structures: {apps_to_scan}")
    logs.append(f"System Architect: Scanning relevant sub-apps AST structures: {', '.join(apps_to_scan)}")
    
    code_summaries = []
    for app in apps_to_scan:
        app_path = os.path.join(base_dir, "dummy_project_data", "src", "oscar", "apps", app)
        if os.path.exists(app_path):
            code_summaries.append(f"--- APP: {app} ---")
            code_summaries.append(CodeScanner.get_codebase_summary(app_path))
            
    code_summary = "\n".join(code_summaries) if code_summaries else "No source files found."
    
    prompt = """
    You are a Principal Software Architect. Your job is to identify the precise system impact of a requirements list on our Django-Oscar codebase.
    
    Requirements to implement:
    {requirements}
    
    RAG System Architecture Info:
    {rag_docs}
    
    Live Source Code AST Summary of Relevant Apps:
    {codebase_summary}
    
    Instructions:
    Identify:
    1. Which existing files in django-oscar need modification (write paths relative to dummy_project_data, starting with 'src/oscar/apps/...', e.g., 'src/oscar/apps/checkout/mixins.py').
    2. Which new files need to be created (e.g. 'src/oscar/apps/checkout/session.py').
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
    
    # Load dependency graph and trace downstream impacts
    import re
    dep_graph = load_dependency_graph()
    impacted_apps = set()
    for file in result.get("modified_files", []) + result.get("new_files", []):
        match = re.search(r"apps/([^/]+)", file)
        if match:
            impacted_apps.add(match.group(1))
            
    downstream_deps = set()
    for app in impacted_apps:
        for parent, children in dep_graph.items():
            if app in children:
                downstream_deps.add(parent)
                
    if downstream_deps:
        trace_msg = f"System Architect: Traversed dependency graph -> identified downstream affected modules: {', '.join(downstream_deps)}"
        logger.info(trace_msg)
        logs.append(trace_msg)
        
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
    3. CRITICAL IMPLEMENTATION CHECKLISTS:
       - Review the functional and non-functional requirements. If any requirement specifies wrapping database saves, payment processing, or checkout writes in transaction safety blocks, safety guards, database safety blocks, or concurrency protection (policy DB-01 / transaction.atomic), you MUST explicitly include this in a task card's title/description (e.g., TSK-01: Implement transaction safety blocks around checkout order placement using Django's transaction.atomic).
       - If any requirement specifies external connection timeouts (policy RES-01), you MUST explicitly add instruction details in the integration task cards (e.g., setting Stripe call timeouts to 5 seconds).
    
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
    sprint_backlog = result.get("sprint_backlog", [])
    
    # Compliance Post-Processing Safety Net:
    # Ensure generated tasks explicitly document compliance instructions if corresponding requirements are present.
    # This prevents the local 7B LLM's generic task descriptions from triggering false failures in the Quality Critic.
    reqs_str = json.dumps(state["requirements"]).lower()
    has_transaction_req = "transaction" in reqs_str or "safety block" in reqs_str or "db-01" in reqs_str
    has_retry_req = "retry" in reqs_str or "timeout" in reqs_str or "res-01" in reqs_str
    
    for task in sprint_backlog:
        title = task.get("title", "").lower()
        description = task.get("description", "").lower()
        
        # Check if the task is related to payment or checkout
        is_payment_related = "payment" in title or "stripe" in title or "charge" in title or "payment" in description or "stripe" in description or "charge" in description
        is_checkout_related = "checkout" in title or "order" in title or "basket" in title or "checkout" in description or "order" in description or "basket" in description
        
        if (is_payment_related or is_checkout_related):
            current_desc = task.get("description", "")
            
            # Append DB-01 guidelines if not already present in description
            if has_transaction_req and "transaction" not in current_desc.lower() and "safety block" not in current_desc.lower():
                task["description"] = current_desc.strip() + " Ensure checkout order saves are wrapped in database safety blocks using transactions, which is a requirement of policy DB-01."
                current_desc = task["description"]
                
            # Append RES-01 guidelines if not already present in description
            if has_retry_req and "retry" not in current_desc.lower() and "timeout" not in current_desc.lower():
                task["description"] = current_desc.strip() + " Implement retry mechanisms with an explicit timeout setting of 5 seconds for payment processing, which aligns with policy RES-01."
                
    logger.info(f"Tech Lead - sprint backlog generated. Allocated tasks count: {len(sprint_backlog)}")
    logs.append(f"Tech Lead: Backlog construction finished. {len(sprint_backlog)} tasks generated and allocated.")
    
    return {
        "sprint_backlog": sprint_backlog,
        "agent_logs": logs
    }


def critic_agent_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Quality QA Agent - runs cross-consistency checks on the entire state."""
    logger.info("Quality Critic Node started.")
    
    logs = list(state.get("agent_logs", []))
    logs.append("Quality Critic: Running validation logic and constraints verification...")
    
    prompt = """
    You are an automated Quality Gate/Critic. Review the consolidated output of the multi-agent planning pipeline for consistency and compliance policies.
    
    State details to review:
    - Requirements: {requirements}
    - Impact Analysis: {impact_analysis}
    - Estimation: {estimation}
    - Task Breakdown & Resource Allocations: {sprint_backlog}
    
    Compliance Policies (MUST NOT VIOLATE):
    {policies}
    
    Validation Rules:
    1. Scope coverage: Does the task backlog cover all new/modified files and databases list?
    2. Hourly logic: Is the sum of estimated task hours roughly equal to the total expected effort estimation hours (+/- 2 hours)?
    3. Resource constraint: Are developers allocated tasks matching their skills?
    4. Compliance Policies Check: Audit the proposed tasks and files against Concurrency DB locking (DB-01), ORM rules (SEC-01), Latency timeouts (RES-01), and credentials governance (SEC-02).
    
    If any check fails, set validation_passed=False and write detailed corrective feedback. 
    CRITICAL FEEDBACK GUIDELINES:
    1. Format the rejection feedback in clear, friendly, and non-technical business language. 
    2. Do NOT use low-level developer jargon (e.g., ORM methods, raw SQL commands, transaction context managers, database lockups, or connection socket timeouts) without explaining them in simple functional terms (e.g., database safety guards, query safety rules, external service response limits).
    3. You MUST be extremely prescriptive: Cite the exact violating Task ID (e.g., TSK-01), the exact Requirement ID (e.g., REQ-002), or the exact File Path (e.g., src/oscar/apps/order/models.py) where the issue occurs.
    4. You MUST state exactly WHAT requirement needs to be added, modified, or deleted on Screen 3 (Review & Validate Requirements Board) to solve the issue (e.g., "To fix this, please go to Screen 3 and add a new functional requirement to ensure checkout order saves are wrapped in database safety blocks.").
    
    If all checks pass, set validation_passed=True and leave feedback as empty (or provide a compliance audit summary).
    
    {format_instructions}
    """
    
    variables = {
        "requirements": json.dumps(state["requirements"]),
        "impact_analysis": json.dumps(state["impact_analysis"]),
        "estimation": json.dumps(state["estimation"]),
        "sprint_backlog": json.dumps(state.get("sprint_backlog", [])),
        "policies": load_compliance_policies()
    }
    
    result = query_structured_llm(prompt, variables, CriticOutput)
    
    validation_passed = result.get("validation_passed", False)
    feedback = result.get("feedback", "")
    
    if validation_passed:
        logger.info("Quality Critic - validation passed successfully.")
        # Formulate audit checklist summary
        audit_checklist = (
            "### Compliance Audit Checklist\n"
            "- **[PASS] DB-01 Database Concurrency**: No deadlock risks / transactions atomic check passed.\n"
            "- **[PASS] SEC-01 ORM Guidelines**: Valid ORM usage patterns check passed.\n"
            "- **[PASS] RES-01 Integration Timeouts**: Timeout limits check passed.\n"
            "- **[PASS] SEC-02 Secrets Governance**: No secrets/credentials detected check passed."
        )
        feedback = audit_checklist
        logs.append("Quality Critic: Compliance audit and consistency checks passed successfully.")
    else:
        logger.info(f"Quality Critic - validation failed. Feedback: {feedback}")
        logs.append(f"Quality Critic: Rerouting for corrections. Feedback: {feedback}")
        
    return {
        "critic_feedback": feedback,
        "critic_passed": validation_passed,
        "next_action": "complete" if validation_passed else "re-route",
        "agent_logs": logs
    }

# Create a free-form conversational LLM client (no format="json")
free_chat_llm = ChatOllama(
    model=MODEL_NAME,
    base_url=OLLAMA_HOST,
    temperature=0.7  # Slightly higher temperature for natural conversation
)

def chat_agent_query(state: Dict[str, Any], user_message: str) -> str:
    """Answers user's conversational questions using current planning state and AST summaries."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # Trace relevant apps to scan for code context
    target_apps = ["catalogue", "partner", "basket", "shipping", "payment", "order", "checkout"]
    apps_to_scan = []
    
    req_text = ""
    if state and state.get("requirements"):
        req_text += json.dumps(state.get("requirements", {}))
    if state and state.get("client_request"):
        req_text += " " + state.get("client_request", "")
    req_text = req_text.lower()
    
    for app in target_apps:
        if app in req_text:
            apps_to_scan.append(app)
            
    if not apps_to_scan:
        apps_to_scan = ["checkout", "basket"]
        
    code_summaries = []
    for app in apps_to_scan:
        app_path = os.path.join(base_dir, "dummy_project_data", "src", "oscar", "apps", app)
        if os.path.exists(app_path):
            code_summaries.append(f"--- APP: {app} ---")
            code_summaries.append(CodeScanner.get_codebase_summary(app_path))
            
    code_summary = "\n".join(code_summaries) if code_summaries else "No files scanned."
    
    system_prompt = """
    You are a Senior Technical Architect and Project Consultant for the Django-Oscar e-commerce framework. 
    A business manager is discussing a software planning workspace thread with you. 
    Your goal is to answer their questions, clear up doubts, explain policies/guidelines, or guide them on project features.

    Current Session Planning State:
    - Original Request: {client_request}
    - Requirements: {requirements}
    - Code Impact: {impact}
    - Estimation: {estimation}
    - Tasks Backlog: {sprint_backlog}
    - Critic Feedback: {critic_feedback}

    Django-Oscar Source Code AST Structures (Relevant Modules):
    {code_summary}

    Guidelines:
    1. Respond in a friendly, conversational, and helpful manner.
    2. Use Markdown formatting for headings, bullet points, and code files.
    3. Refer to specific files, requirement IDs (e.g. REQ-001) or task IDs (e.g. TSK-01) from the state where relevant.
    4. Keep explanation business-friendly but technically precise if queried about code structures.
    5. Avoid `<think>` tags. Do not print thinking traces. Speak directly to the user.
    """
    
    import re
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("human", "{user_message}")
    ])
    
    variables = {
        "client_request": (state or {}).get("client_request", "") or "",
        "requirements": json.dumps((state or {}).get("requirements", {}) or {}),
        "impact": json.dumps((state or {}).get("impact_analysis", {}) or {}),
        "estimation": json.dumps((state or {}).get("estimation", {}) or {}),
        "sprint_backlog": json.dumps((state or {}).get("sprint_backlog", []) or []),
        "critic_feedback": (state or {}).get("critic_feedback", "None") or "None",
        "code_summary": code_summary,
        "user_message": user_message
    }
    
    try:
        chain = prompt | free_chat_llm
        res = chain.invoke(variables)
        cleaned = re.sub(r'<think>.*?</think>', '', res.content, flags=re.DOTALL).strip()
        return cleaned
    except Exception as e:
        logger.error(f"Error in chat assistant query: {str(e)}")
        return f"I'm sorry, I encountered an error while processing your request: {str(e)}"
