# Project_work/test_backend.py
import os
import sys
import json
import time
# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient

# Ensure current folder is in Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import main FastAPI application and db manager
from main import app
from db_manager import seed_database

client = TestClient(app)

def run_integration_test():
    print("==================================================")
    print("  STARTING INTEGRATION TEST FOR MULTI-AGENT BACKEND")
    print("==================================================")
    
    # 1. Seed the ChromaDB vector database
    print("\n--- STEP 1: Seeding ChromaDB Vector Store ---")
    try:
        seed_database()
    except Exception as e:
        print(f"Error seeding database: {str(e)}")
        print("Continuing test assuming database might be already seeded...")

    # 2. Trigger vague request (Awaiting Clarification Breakpoint)
    print("\n--- STEP 2: Triggering Vague Client Request ---")
    vague_payload = {"client_request": "add checkout support"}
    response = client.post("/analyze", json=vague_payload)
    
    if response.status_code != 200:
        print(f"Error starting analysis: {response.text}")
        return False
        
    res_data = response.json()
    task_id = res_data["task_id"]
    status = res_data["status"]
    print(f"Task ID created: {task_id}")
    print(f"Initial Status: {status}")
    print(f"Questions Generated: {res_data['state_data']['clarification_questions']}")
    
    if status != "AWAITING_CLARIFICATION":
        print(f"FAILED: Expected AWAITING_CLARIFICATION status, got {status}")
        return False

    # 3. Submit responses to clarification questions
    print("\n--- STEP 3: Submitting Clarification Responses ---")
    questions = res_data['state_data']['clarification_questions']
    responses = []
    base_answers = [
        "We want to integrate Stripe card payments only.",
        "Yes, users should be allowed to run guest checkouts.",
        "Checkout must support USD currencies only.",
        "Standard order confirmation is fine.",
        "No additional requirements."
    ]
    for i in range(len(questions)):
        if i < len(base_answers):
            responses.append(base_answers[i])
        else:
            responses.append("No additional request.")
            
    clarify_payload = {
        "responses": responses
    }
    response = client.post(f"/analyze/{task_id}/clarify", json=clarify_payload)
    if response.status_code != 200:
        print(f"Error submitting clarification: {response.text}")
        return False
        
    res_data = response.json()
    status = res_data["status"]
    print(f"Resumed Status: {status}")
    print(f"Functional Requirements Extracted: {res_data['state_data']['requirements']['functional']}")
    
    if status != "AWAITING_REQ_APPROVAL":
        print(f"FAILED: Expected AWAITING_REQ_APPROVAL status, got {status}")
        return False

    # 4. Approve Requirements to trigger Code Impact & Effort Estimation
    print("\n--- STEP 4: Approving Requirements ---")
    # We pass back the extracted requirements as-is for approval
    req_payload = {
        "requirements": res_data["state_data"]["requirements"]
    }
    response = client.post(f"/analyze/{task_id}/approve-req", json=req_payload)
    if response.status_code != 200:
        print(f"Error approving requirements: {response.text}")
        return False
        
    res_data = response.json()
    status = res_data["status"]
    print(f"Resumed Status: {status}")
    print(f"Impacted Files Trace: {res_data['state_data']['impact_analysis']['modified_files']} / {res_data['state_data']['impact_analysis']['new_files']}")
    print(f"DB Tables Trace: {res_data['state_data']['impact_analysis']['database_tables']}")
    print(f"Effort Estimation Metrics (Optimistic, Expected, Pessimistic): "
          f"{res_data['state_data']['estimation']['optimistic_hours']}, "
          f"{res_data['state_data']['estimation']['expected_hours']}, "
          f"{res_data['state_data']['estimation']['pessimistic_hours']} hours")
    print(f"Risk Register: {res_data['state_data']['estimation']['risk_register']}")
    
    if status != "AWAITING_EST_APPROVAL":
        print(f"FAILED: Expected AWAITING_EST_APPROVAL status, got {status}")
        return False

    # 5. Approve Estimates to trigger Sprint Backlog & Critic Gate
    print("\n--- STEP 5: Approving Effort Estimates & Risks ---")
    est_payload = {
        "estimation": res_data["state_data"]["estimation"]
    }
    response = client.post(f"/analyze/{task_id}/approve-est", json=est_payload)
    if response.status_code != 200:
        print(f"Error approving estimates: {response.text}")
        return False
        
    res_data = response.json()
    status = res_data["status"]
    print(f"Resumed Status: {status}")
    
    # Correction loop runner - handles multiple consecutive critic self-correction rounds
    max_loops = 5
    for loop_idx in range(max_loops):
        if status == "COMPLETED" or status == "CORRECTION_LOOP":
            break
            
        if status == "AWAITING_REQ_APPROVAL":
            critic_feedback = res_data["state_data"].get("critic_feedback", "")
            print(f"\n[Correction Loop Round {loop_idx + 1}] Quality Critic Feedback: {critic_feedback}")
            
            # Approve requirements
            print(f"--- Approving Requirements (Round {loop_idx + 1}) ---")
            req_payload = {
                "requirements": res_data["state_data"]["requirements"]
            }
            response = client.post(f"/analyze/{task_id}/approve-req", json=req_payload)
            if response.status_code != 200:
                print(f"Error approving requirements: {response.text}")
                return False
            res_data = response.json()
            
            # Approve estimates again
            print(f"--- Approving Estimates (Round {loop_idx + 1}) ---")
            est_payload = {
                "estimation": res_data["state_data"]["estimation"]
            }
            response = client.post(f"/analyze/{task_id}/approve-est", json=est_payload)
            if response.status_code != 200:
                print(f"Error approving estimates: {response.text}")
                return False
            res_data = response.json()
            status = res_data["status"]
            print(f"Resumed Status: {status}")
        else:
            break

    if status == "COMPLETED":
        print("SUCCESS: Pipeline completed successfully!")
        print("\n--- STEP 6: Sprint Backlog Allocated Task Board ---")
        backlog = res_data["state_data"]["sprint_backlog"]
        for task in backlog:
            print(f"- Task: {task['task_id']} | {task['title']} ({task['estimated_hours']} hrs) -> Assigned: {task['assigned_developer']}")
            
        # Verify PDF report file creation
        pdf_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports", f"{task_id}.pdf")
        if os.path.exists(pdf_file):
            print(f"\nPDF Report successfully compiled and verified at: {pdf_file}")
            return True
        else:
            print("FAILED: Completed status returned but PDF report file is missing!")
            return False
            
    elif status == "CORRECTION_LOOP":
        print(f"Pipeline entered CORRECTION_LOOP: {res_data['state_data']['critic_feedback']}")
        # The agent self-corrected and we need to check again
        # Let's poll for status
        for i in range(3):
            print(f"Polling status (attempt {i+1})...")
            time.sleep(2)
            response = client.get(f"/analyze/{task_id}/status")
            res_data = response.json()
            if res_data["status"] == "COMPLETED":
                print("SUCCESS: Pipeline self-corrected and completed!")
                return True
        print("FAILED: Pipeline got stuck in correction loop.")
        return False
    else:
        print(f"FAILED: Unexpected final status {status}")
        return False

if __name__ == "__main__":
    success = run_integration_test()
    if success:
        print("\n==============================================")
        print("  INTEGRATION TEST PASSED SUCCESSFULLY!")
        print("==============================================")
        sys.exit(0)
    else:
        print("\n==============================================")
        print("  INTEGRATION TEST FAILED.")
        print("==============================================")
        sys.exit(1)
