import os
import sys
import uuid
import logging
from logging.handlers import TimedRotatingFileHandler

# pyrefly: ignore [missing-import]
from dotenv import load_dotenv
load_dotenv()

# Configure daily rotating logging with 10 days retention
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
log_file_path = os.path.join(LOG_DIR, "analysis.log")

file_handler = TimedRotatingFileHandler(log_file_path, when="D", interval=1, backupCount=10, encoding="utf-8")
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

app_logger = logging.getLogger("app")
app_logger.setLevel(logging.INFO)
app_logger.addHandler(file_handler)

# Add console stream output handler
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
app_logger.addHandler(console_handler)

from typing import List, Dict, Any, Optional
# pyrefly: ignore [missing-import]
from pydantic import BaseModel
# pyrefly: ignore [missing-import]
from fastapi import FastAPI, HTTPException
# pyrefly: ignore [missing-import]
from fastapi.responses import FileResponse

# Ensure current folder is in Python path for importing other modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import LangGraph and PDF Compiler components
from graph import compiled_graph
from report_builder import ProjectReportPDF
from db_manager import save_session, get_session, list_sessions, delete_session, cleanup_stale_sessions
from agents import chat_agent_query, LAST_QUERY_LATENCY

app = FastAPI(
    title="Multi-Agent Enterprise Software Analysis API",
    description="Backend API powered by LangGraph to automate software pre-development analysis with Human-in-the-loop validation.",
    version="1.0.0"
)

# Run cleanup to release any stale sessions stuck in PROCESSING state from a previous server restart/crash
cleanup_stale_sessions()

# Path to store compiled PDF reports
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

# ----------------------------------------------------
# 1. Pydantic Models for Requests
# ----------------------------------------------------

class AnalyzeRequest(BaseModel):
    client_request: str
    task_id: Optional[str] = None

class ClarifyRequest(BaseModel):
    responses: List[str]

class ApproveReqRequest(BaseModel):
    requirements: Dict[str, Any]

class ApproveImpactRequest(BaseModel):
    impact_analysis: Dict[str, Any]

class ApproveEstRequest(BaseModel):
    estimation: Dict[str, Any]

class ApproveBacklogRequest(BaseModel):
    sprint_backlog: List[Dict[str, Any]]

class ChatRequest(BaseModel):
    message: str

# ----------------------------------------------------
# 2. REST Endpoint Mappings
# ----------------------------------------------------

# In-memory set to track brand new task IDs during their first execution
active_new_sessions = set()

def get_or_hydrate_state(task_id: str) -> Optional[dict]:
    """Helper to get current graph state, rehydrating it from SQLite if checkpointer was reset."""
    config = {"configurable": {"thread_id": task_id}}
    state_wrapper = compiled_graph.get_state(config)
    
    if not state_wrapper.values:
        # Check SQLite session history store
        db_state = get_session(task_id)
        if not db_state:
            return None
        # Only rehydrate the checkpointer if it is NOT a brand new active session currently initializing
        if task_id not in active_new_sessions:
            compiled_graph.update_state(config, db_state["state_data"])
            state_wrapper = compiled_graph.get_state(config)
            return state_wrapper.values
        else:
            return db_state["state_data"]
        
    return state_wrapper.values

@app.get("/analyze/sessions", summary="Retrieves all historical analysis sessions metadata.")
def retrieve_all_sessions():
    try:
        return list_sessions()
    except Exception as e:
        app_logger.exception("Failed to retrieve sessions from SQLite")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve sessions: {str(e)}")

@app.delete("/analyze/{task_id}", summary="Deletes an analysis session permanently from the database.")
def remove_session(task_id: str):
    try:
        delete_session(task_id)
        return {"status": "success", "message": f"Session {task_id} successfully deleted."}
    except Exception as e:
        app_logger.exception(f"Failed to delete session {task_id} from SQLite")
        raise HTTPException(status_code=500, detail=f"Failed to delete session: {str(e)}")

@app.post("/analyze", summary="Starts a new analysis thread from a client request.")
def start_analysis(payload: AnalyzeRequest):
    task_id = payload.task_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": task_id}}
    
    initial_state = {
        "task_id": task_id,
        "client_request": payload.client_request,
        "vague_reason": "",
        "clarification_logs": [],
        "requirements": {"functional": [], "non_functional": []},
        "user_requirements": {"functional": [], "non_functional": []},
        "original_requirements": {"functional": [], "non_functional": []},
        "impact_analysis": {"modified_files": [], "new_files": [], "database_tables": []},
        "estimation": {"optimistic_hours": 0, "expected_hours": 0, "pessimistic_hours": 0, "risk_register": []},
        "user_estimation": {"optimistic_hours": 0, "expected_hours": 0, "pessimistic_hours": 0, "risk_register": []},
        "sprint_backlog": [],
        "critic_passed": False,
        "critic_feedback": "",
        "next_action": "init",
        "agent_logs": []
    }
    
    try:
        active_new_sessions.add(task_id)
        # Pre-save session to SQLite so parallel polling requests don't hit 404 while graph is invoking/paused in debugger
        save_session(task_id, payload.client_request, "PROCESSING", initial_state)
        
        # Run graph until the first breakpoint (or END if vague)
        app_logger.info(f"Starting execution for Thread {task_id}")
        compiled_graph.invoke(initial_state, config)
        
        # Fetch current state from memory saver
        current_state = compiled_graph.get_state(config).values
        
        res_payload = format_api_response(task_id, current_state)
        # Persist initial session state to SQLite database
        save_session(task_id, payload.client_request, res_payload["status"], current_state)
        
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph execution failed for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph execution failed: {str(e)}")
    finally:
        active_new_sessions.discard(task_id)


@app.post("/analyze/{task_id}/clarify", summary="Submits client clarification answers and resumes.")
def submit_clarification(task_id: str, payload: ClarifyRequest):
    config = {"configurable": {"thread_id": task_id}}
    state = get_or_hydrate_state(task_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    questions = state.get("clarification_questions", [])
    
    if len(payload.responses) != len(questions):
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid response count. Expected {len(questions)} answers but got {len(payload.responses)}."
        )
        
    # Append the Q/A log to history
    clarification_log = {
        "questions": questions,
        "user_responses": payload.responses
    }
    
    logs = list(state.get("clarification_logs", []))
    logs.append(clarification_log)
    
    # Update graph state with responses. We do not modify is_vague so the conditional edge routes back to requirements_node.
    compiled_graph.update_state(config, {
        "clarification_logs": logs,
        "next_action": "processing"
    }, as_node="requirements_node")
    
    try:
        # Resume graph execution
        app_logger.info(f"Resuming Thread {task_id} with clarification logs")
        compiled_graph.invoke(None, config)
        
        current_state = compiled_graph.get_state(config).values
        res_payload = format_api_response(task_id, current_state)
        # Update session state in SQLite
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph resume failed during submit_clarification for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph resume failed: {str(e)}")


@app.post("/analyze/{task_id}/approve-req", summary="Approves/edits requirements, resumes codebase impact analysis.")
def approve_requirements(task_id: str, payload: ApproveReqRequest):
    config = {"configurable": {"thread_id": task_id}}
    state = get_or_hydrate_state(task_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    # Update the requirements in the state (both current requirements and master user requirements)
    # Also reset validation results to ensure clean checks on the next compilation run
    compiled_graph.update_state(config, {
        "requirements": payload.requirements,
        "user_requirements": payload.requirements,
        "critic_passed": False,
        "critic_feedback": "",
        "next_action": "processing"
    }, as_node="requirements_node")
    
    try:
        # Resume graph to process impact and estimation nodes, stopping at Breakpoint 2
        app_logger.info(f"Resuming Thread {task_id} after Requirements approval")
        compiled_graph.invoke(None, config)
        
        current_state = compiled_graph.get_state(config).values
        res_payload = format_api_response(task_id, current_state)
        # Update session state in SQLite
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph resume failed during approve_requirements for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph resume failed: {str(e)}")
@app.post("/analyze/{task_id}/approve-impact", summary="Approves/edits code impact, resumes effort estimation analysis.")
def approve_impact(task_id: str, payload: ApproveImpactRequest):
    config = {"configurable": {"thread_id": task_id}}
    state = get_or_hydrate_state(task_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    # Update the impact analysis in the state
    compiled_graph.update_state(config, {
        "impact_analysis": payload.impact_analysis,
        "next_action": "processing"
    }, as_node="impact_node")
    
    try:
        # Resume graph to process estimation, stopping at Breakpoint 3
        app_logger.info(f"Resuming Thread {task_id} after Impact approval")
        compiled_graph.invoke(None, config)
        
        current_state = compiled_graph.get_state(config).values
        res_payload = format_api_response(task_id, current_state)
        # Update session state in SQLite
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph resume failed during approve_impact for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph resume failed: {str(e)}")


@app.post("/analyze/{task_id}/approve-est", summary="Approves/edits estimates, resumes task breakdown.")
def approve_estimates(task_id: str, payload: ApproveEstRequest):
    config = {"configurable": {"thread_id": task_id}}
    state = get_or_hydrate_state(task_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    # Update the estimates in the state (both current estimation and master user estimation)
    compiled_graph.update_state(config, {
        "estimation": payload.estimation,
        "user_estimation": payload.estimation,
        "next_action": "processing"
    }, as_node="estimation_node")
    
    try:
        # Resume graph to run task breakdown, stopping at Breakpoint 4
        app_logger.info(f"Resuming Thread {task_id} after Estimates approval")
        compiled_graph.invoke(None, config)
        
        current_state = compiled_graph.get_state(config).values
        res_payload = format_api_response(task_id, current_state)
        # Update session state in SQLite
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph resume failed during approve_estimates for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph resume failed: {str(e)}")


@app.post("/analyze/{task_id}/approve-backlog", summary="Approves/edits backlog, resumes quality critic validation.")
def approve_backlog(task_id: str, payload: ApproveBacklogRequest):
    config = {"configurable": {"thread_id": task_id}}
    state = get_or_hydrate_state(task_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    # Update the sprint backlog in the state
    compiled_graph.update_state(config, {
        "sprint_backlog": payload.sprint_backlog,
        "next_action": "processing"
    }, as_node="task_breakdown_node")
    
    try:
        # Resume graph to run quality critic safety audit
        app_logger.info(f"Resuming Thread {task_id} after Backlog approval")
        compiled_graph.invoke(None, config)
        
        current_state = compiled_graph.get_state(config).values
        
        # If execution completes successfully, generate the final PDF report
        if current_state.get("critic_passed"):
            pdf_path = os.path.join(REPORTS_DIR, f"{task_id}.pdf")
            app_logger.info(f"Compiling PDF report for Thread {task_id} at {pdf_path}")
            try:
                compiler = ProjectReportPDF()
                compiler.create_report(current_state, pdf_path)
                app_logger.info(f"PDF report successfully compiled for Thread {task_id}")
            except Exception as pdf_err:
                app_logger.exception(f"Failed to compile PDF report for Thread {task_id}")
                raise pdf_err
        else:
            app_logger.warning(f"Critic did not pass for Thread {task_id}. critic_passed={current_state.get('critic_passed')}")
            
        res_payload = format_api_response(task_id, current_state)
        # Update session state in SQLite
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        return res_payload
        
    except Exception as e:
        app_logger.exception(f"Graph resume failed during approve_backlog for task {task_id}")
        raise HTTPException(status_code=500, detail=f"Graph resume failed: {str(e)}")


@app.get("/analyze/{task_id}/status", summary="Gets the current execution status and values of a thread.")
def get_task_status(task_id: str):
    db_state = get_session(task_id)
    if not db_state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    state = get_or_hydrate_state(task_id)
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
        
    response = format_api_response(task_id, state)
    if db_state.get("status") == "FAILED":
        response["status"] = "FAILED"
        response["next_step"] = "Execution failed or was aborted."
        
    return response


@app.get("/analyze/{task_id}/download", summary="Downloads the generated PDF report.")
def download_pdf_report(task_id: str):
    pdf_path = os.path.join(REPORTS_DIR, f"{task_id}.pdf")
    if not os.path.exists(pdf_path):
        app_logger.error(f"Download failed: PDF report not found for task {task_id} at path {pdf_path}")
        raise HTTPException(status_code=404, detail="PDF report not found or processing not finished yet")
    
    app_logger.info(f"Successfully serving PDF report download for task {task_id}")
    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"planning_report_{task_id}.pdf"
    )

@app.post("/analyze/{task_id}/chat", summary="Converses with the agent about the active session design.")
def converse_with_agent(task_id: str, payload: ChatRequest):
    state = get_or_hydrate_state(task_id)
    if not state:
        raise HTTPException(status_code=404, detail="Task thread not found")
    
    try:
        # Check if the thread is currently busy executing in LangGraph
        valid_breakpoints = ["wait_for_clarification", "wait_for_req_approval", "wait_for_est_approval", "complete", "re-route"]
        if state.get("next_action", "init") not in valid_breakpoints:
            raise HTTPException(
                status_code=409,
                detail="The agent is currently busy analyzing code. Please wait until the current step is finished before sending a chat message."
            )
            
        reply = chat_agent_query(state, payload.message)
        
        # Save chat exchange to agent logs for visibility in the console log panel
        logs = list(state.get("agent_logs", []))
        logs.append(f"User Question: {payload.message}")
        logs.append(f"Agent Consultant: {reply}")
        
        config = {"configurable": {"thread_id": task_id}}
        compiled_graph.update_state(config, {"agent_logs": logs})
        
        # Get latest state and persist to SQLite
        current_state = compiled_graph.get_state(config).values
        res_payload = format_api_response(task_id, current_state)
        save_session(task_id, current_state.get("client_request", ""), res_payload["status"], current_state)
        
        return {"reply": reply}
    except HTTPException as he:
        raise he
    except Exception as e:
        app_logger.exception(f"Error in chat endpoint for task {task_id}")
        # Gracefully handle database locking or transaction issues
        if "lock" in str(e).lower() or "busy" in str(e).lower() or "database" in str(e).lower():
            raise HTTPException(
                status_code=409,
                detail="The analysis session database is temporarily locked. Please wait a few seconds and try again."
            )
        raise HTTPException(status_code=500, detail=f"Failed to process chat: {str(e)}")

# ----------------------------------------------------
# 3. Helper Functions
# ----------------------------------------------------

def check_performance_degradation() -> bool:
    """Checks if the system is experiencing performance degradation (LLM latency or VRAM spillover)."""
    # 1. Check if LLM response latency is high (> 15s)
    try:
        from agents import LAST_QUERY_LATENCY
        if LAST_QUERY_LATENCY > 15.0:
            app_logger.warning(f"Performance warning: Last chat query latency was high ({LAST_QUERY_LATENCY:.2f}s)")
            return True
    except Exception:
        pass

    # 2. Check if model has spilled over into CPU RAM (VRAM spillover check)
    try:
        import requests
        ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        res = requests.get(f"{ollama_host}/api/ps", timeout=1.0)
        if res.ok:
            data = res.json()
            for m in data.get("models", []):
                size = m.get("size", 0)
                vram = m.get("size_vram", 0)
                if size > 0 and vram < size:
                    app_logger.warning(f"Performance warning: Model {m.get('name')} has spilled into system RAM (VRAM {vram} / Size {size})")
                    return True
    except Exception:
        pass

    return False

def format_api_response(task_id: str, state: Dict[str, Any]) -> Dict[str, Any]:
    """Helper to structure status responses mapping next node halts."""
    next_action = state.get("next_action", "init")
    
    # Determine the status and next required action
    if next_action == "wait_for_clarification":
        status = "AWAITING_CLARIFICATION"
        next_step = "Submit responses to clarification questions."
    elif next_action == "wait_for_req_approval":
        status = "AWAITING_REQ_APPROVAL"
        next_step = "Approve or edit functional requirements list to trigger code analysis."
    elif next_action == "wait_for_impact_approval":
        status = "AWAITING_IMPACT_APPROVAL"
        next_step = "Approve or edit code impact analysis to trigger effort estimates."
    elif next_action == "wait_for_est_approval":
        status = "AWAITING_EST_APPROVAL"
        next_step = "Approve or edit effort estimates and risk mitigations to trigger task allocation."
    elif next_action == "wait_for_backlog_approval":
        status = "AWAITING_BACKLOG_APPROVAL"
        next_step = "Approve or edit sprint backlog to trigger safety audit."
    elif next_action == "complete":
        status = "COMPLETED"
        next_step = "PDF report successfully built. Trigger download endpoint."
    elif next_action == "re-route":
        status = "CORRECTION_LOOP"
        next_step = f"Quality Critic rejected: {state.get('critic_feedback')}. Auto-refining requirements."
    elif next_action in ("failed", "error"):
        status = "FAILED"
        next_step = "Execution failed or was aborted."
    else:
        status = "PROCESSING"
        next_step = "System is processing requirements extraction and analysis."

    performance_warning = check_performance_degradation()

    return {
        "task_id": task_id,
        "status": status,
        "next_step": next_step,
        "performance_warning": performance_warning,
        "llm_latency": LAST_QUERY_LATENCY,
        "state_data": {
            "client_request": state.get("client_request"),
            "vague_reason": state.get("vague_reason", ""),
            "clarification_questions": state.get("clarification_questions", []),
            "clarification_logs": state.get("clarification_logs", []),
            "requirements": state.get("requirements"),
            "impact_analysis": state.get("impact_analysis"),
            "estimation": state.get("estimation"),
            "sprint_backlog": state.get("sprint_backlog"),
            "critic_passed": state.get("critic_passed"),
            "critic_feedback": state.get("critic_feedback"),
            "agent_logs": state.get("agent_logs", [])
        }
    }

# ----------------------------------------------------
# 4. Static File Endpoints (Web UI Dashboard)
# ----------------------------------------------------

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

@app.get("/", response_class=FileResponse, summary="Serves the main Dashboard HTML interface.")
def serve_dashboard_root():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Dashboard index.html not found. Check static resources.")
    headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0"
    }
    return FileResponse(index_path, headers=headers)

@app.get("/static/{file_name}", summary="Serves static resources (styles, javascript).")
def serve_static_file(file_name: str):
    file_path = os.path.join(STATIC_DIR, file_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail=f"Static file {file_name} not found.")
    
    # Determine correct media type
    media_type = "text/plain"
    if file_name.endswith(".css"):
        media_type = "text/css"
    elif file_name.endswith(".js"):
        media_type = "application/javascript"
    elif file_name.endswith(".svg"):
        media_type = "image/svg+xml"
        
    headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
        "Expires": "0"
    }
    return FileResponse(file_path, media_type=media_type, headers=headers)

