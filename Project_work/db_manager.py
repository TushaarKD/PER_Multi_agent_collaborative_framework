# Project_work/db_manager.py
import os
import json
import sqlite3
import logging
from typing import Optional
# pyrefly: ignore [missing-import]
import chromadb
# pyrefly: ignore [missing-import]
from chromadb.config import Settings
# pyrefly: ignore [missing-import]
from langchain_huggingface import HuggingFaceEmbeddings

logger = logging.getLogger("app")

# Define path configurations
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "chroma_db")
SEED_DATA_PATH = os.path.join(BASE_DIR, "simulated_repo", "oscar_seed_data.json")

# Initialize embedding model locally (runs on GPU if available, else CPU)
logger.info("Initializing HuggingFace embedding model (all-MiniLM-L6-v2) locally...")
embeddings_model = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

# Wrapper for ChromaDB to use HuggingFace Embeddings
class LocalEmbeddingFunction:
    def __call__(self, input):
        return embeddings_model.embed_documents(input)

chroma_embedding_fn = LocalEmbeddingFunction()

# Initialize Chroma client
client = chromadb.PersistentClient(path=DB_DIR)

def get_or_create_collections():
    """Retrieves or creates collections for system docs and historical tickets."""
    docs_col = client.get_or_create_collection(
        name="system_documentation",
        embedding_function=chroma_embedding_fn
    )
    tickets_col = client.get_or_create_collection(
        name="historical_tickets",
        embedding_function=chroma_embedding_fn
    )
    return docs_col, tickets_col

def seed_database():
    """Reads seed_data.json and populates the vector store collections."""
    if not os.path.exists(SEED_DATA_PATH):
        raise FileNotFoundError(f"Seed data file not found at {SEED_DATA_PATH}")

    with open(SEED_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Clear existing collections to refresh seeds
    try:
        client.delete_collection(name="system_documentation")
        client.delete_collection(name="historical_tickets")
    except Exception:
        pass

    docs_col, tickets_col = get_or_create_collections()

    # Seed System Documentation
    logger.info("Seeding system documentation collection...")
    doc_ids = []
    doc_texts = []
    doc_metadatas = []
    
    for i, doc in enumerate(data["system_documentation"]):
        doc_ids.append(f"doc_{i}")
        doc_texts.append(f"Module: {doc['module']}\nDescription: {doc['description']}")
        doc_metadatas.append({"module": doc["module"]})
        
    if doc_ids:
        docs_col.add(ids=doc_ids, documents=doc_texts, metadatas=doc_metadatas)

    # Seed Historical Tickets
    logger.info("Seeding historical tickets collection...")
    ticket_ids = []
    ticket_texts = []
    ticket_metadatas = []
    
    for i, ticket in enumerate(data["historical_tickets"]):
        ticket_ids.append(ticket["ticket_id"])
        # Format textual representation for semantic similarity matching
        text_rep = (
            f"Title: {ticket['title']}\n"
            f"Description: {ticket['description']}\n"
            f"Complexity: {ticket['complexity']}\n"
            f"Impacted areas: {', '.join(ticket['code_changes'])}\n"
            f"Root Cause Analysis: {ticket.get('root_cause_analysis', 'N/A')}\n"
            f"Resolution Artifacts: {ticket.get('resolution_artifacts', 'N/A')}"
        )
        ticket_texts.append(text_rep)
        ticket_metadatas.append({
            "ticket_id": ticket["ticket_id"],
            "title": ticket["title"],
            "complexity": ticket["complexity"],
            "estimated_hours": ticket["estimated_hours"],
            "actual_hours": ticket["actual_hours"],
            "risks": json.dumps(ticket["risks"]),
            "code_changes": json.dumps(ticket["code_changes"]),
            "root_cause_analysis": ticket.get("root_cause_analysis", "N/A"),
            "resolution_artifacts": ticket.get("resolution_artifacts", "N/A")
        })
        
    if ticket_ids:
        tickets_col.add(ids=ticket_ids, documents=ticket_texts, metadatas=ticket_metadatas)

    logger.info("Database seeding completed successfully.")

def search_docs(query: str, limit: int = 3) -> list:
    """Searches the system documentation collection for relevant modules."""
    logger.info(f"Querying system documentation vector DB. Query: {query!r}")
    docs_col, _ = get_or_create_collections()
    results = docs_col.query(query_texts=[query], n_results=limit)
    
    formatted_results = []
    if results and "documents" in results and results["documents"]:
        for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
            formatted_results.append({
                "document": doc,
                "metadata": meta
            })
    logger.info(f"Retrieved {len(formatted_results)} system document matches.")
    return formatted_results

def search_tickets(query: str, limit: int = 3) -> list:
    """Searches historical tickets for similar development tasks."""
    logger.info(f"Querying historical tickets vector DB. Query: {query!r}")
    _, tickets_col = get_or_create_collections()
    results = tickets_col.query(query_texts=[query], n_results=limit)
    
    formatted_results = []
    if results and "documents" in results and results["documents"]:
        for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
            # Deserialize JSON fields
            metadata = dict(meta)
            metadata["risks"] = json.loads(metadata["risks"])
            metadata["code_changes"] = json.loads(metadata["code_changes"])
            
            formatted_results.append({
                "document": doc,
                "metadata": metadata
            })
    logger.info(f"Retrieved {len(formatted_results)} historical ticket matches.")
    return formatted_results

def get_team_roster() -> list:
    """Loads and returns the team roster, prioritizing dynamic_roster.json if extracted from Git log."""
    dynamic_path = os.path.join(BASE_DIR, "simulated_repo", "dynamic_roster.json")
    if os.path.exists(dynamic_path):
        logger.info("Loading dynamic developer roster extracted from Git log.")
        with open(dynamic_path, "r", encoding="utf-8") as f:
            return json.load(f)
            
    if not os.path.exists(SEED_DATA_PATH):
        return []
    with open(SEED_DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("team_roster", [])

# SQLite Session History Database Configuration
HISTORY_DB_PATH = os.path.join(BASE_DIR, "operational_data", "history.db")

def init_history_db():
    """Initializes the SQLite database for session history persistence."""
    conn = sqlite3.connect(HISTORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            task_id TEXT PRIMARY KEY,
            client_request TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            status TEXT NOT NULL,
            state_data TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def save_session(task_id: str, client_request: str, status: str, state_data: dict):
    """Saves or updates a session's persistent state data in SQLite."""
    logger.info(f"Saving session state to SQLite. task_id={task_id}, status={status}")
    init_history_db()  # Ensure table exists
    conn = sqlite3.connect(HISTORY_DB_PATH)
    cursor = conn.cursor()
    from datetime import datetime
    local_timestamp = datetime.now().astimezone().isoformat()
    cursor.execute("""
        INSERT INTO sessions (task_id, client_request, status, state_data, timestamp)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(task_id) DO UPDATE SET
            status=excluded.status,
            state_data=excluded.state_data,
            timestamp=excluded.timestamp
    """, (task_id, client_request, status, json.dumps(state_data), local_timestamp))
    conn.commit()
    conn.close()

def get_session(task_id: str) -> Optional[dict]:
    """Retrieves a single session state from the SQLite database."""
    logger.info(f"Retrieving session state from SQLite. task_id={task_id}")
    init_history_db()
    conn = sqlite3.connect(HISTORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT client_request, status, state_data FROM sessions WHERE task_id = ?", (task_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            "task_id": task_id,
            "client_request": row[0],
            "status": row[1],
            "state_data": json.loads(row[2])
        }
    return None

def list_sessions() -> list:
    """Lists all stored sessions metadata ordered by date (newest first)."""
    logger.info("Listing all historical session metadata from SQLite.")
    init_history_db()
    conn = sqlite3.connect(HISTORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT task_id, client_request, timestamp, status FROM sessions ORDER BY timestamp DESC")
    rows = cursor.fetchall()
    conn.close()
    
    sessions_list = []
    for r in rows:
        sessions_list.append({
            "task_id": r[0],
            "client_request": r[1],
            "timestamp": r[2],
            "status": r[3]
        })
    logger.info(f"Found {len(sessions_list)} sessions in SQLite.")
    return sessions_list

def delete_session(task_id: str):
    """Deletes a session from the SQLite database."""
    logger.info(f"Deleting session from SQLite. task_id={task_id}")
    init_history_db()
    conn = sqlite3.connect(HISTORY_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM sessions WHERE task_id = ?", (task_id,))
    conn.commit()
    conn.close()

def cleanup_stale_sessions():
    """Finds any sessions in SQLite with status 'PROCESSING' on server startup and marks them as 'FAILED' to prevent UI lockup."""
    try:
        init_history_db()
        conn = sqlite3.connect(HISTORY_DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT task_id, state_data FROM sessions WHERE status = 'PROCESSING'")
        rows = cursor.fetchall()
        for task_id, state_data_str in rows:
            try:
                state_data = json.loads(state_data_str)
                if "agent_logs" in state_data:
                    state_data["agent_logs"].append("System Error: Server restarted or connection lost while executing this node. Execution aborted.")
                state_data["next_action"] = "failed"
                cursor.execute(
                    "UPDATE sessions SET status = 'FAILED', state_data = ? WHERE task_id = ?",
                    (json.dumps(state_data), task_id)
                )
            except Exception:
                cursor.execute("UPDATE sessions SET status = 'FAILED' WHERE task_id = ?", (task_id,))
        conn.commit()
        conn.close()
        logger.info("Cleaned up stale processing sessions from SQLite.")
    except Exception as e:
        logger.error(f"Failed to cleanup stale sessions: {e}")

if __name__ == "__main__":
    # Seed the database and initialize the history schema when run directly
    seed_database()
    init_history_db()
