import os
import sys
from fpdf import FPDF

# Import our class
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "Project_work"))
# pyrefly: ignore [missing-import]
from report_builder import ProjectReportPDF

sample_state = {
    "task_id": "test_id_101",
    "client_request": "Need support for subscription models during checkout.",
    "requirements": {
        "functional": [{"requirement": "Add support for Stripe gateway subscriptions", "priority": "High"}],
        "non_functional": [{"requirement": "Token processing must be under 2s", "priority": "Medium"}]
    },
    "impact_analysis": {
        "modified_files": ["routes.py"],
        "new_files": ["services/subscription.py"],
        "database_tables": ["users", "subscriptions"]
    },
    "estimation": {
        "optimistic_hours": 12,
        "expected_hours": 16,
        "pessimistic_hours": 24,
        "confidence_rating": "Medium",
        "risk_register": [{"risk": "Integration lockup", "mitigation": "Write strict unit tests"}]
    },
    "sprint_backlog": [
        {
            "task_id": "TSK-01",
            "title": "Create subscription.py logic",
            "description": "Implement class and methods for subscription plans.",
            "estimated_hours": 8,
            "assigned_developer": "Alex Mercer"
        }
    ]
}

pdf = ProjectReportPDF()
pdf.add_page()

# Test requirements
reqs = sample_state.get("requirements", {})
pdf.set_font("Helvetica", "", 10)
pdf.set_text_color(50, 50, 50)
for req in reqs.get("functional", []):
    print(f"Before functional req multi_cell: X: {pdf.x}, Y: {pdf.y}")
    pdf.multi_cell(0, 6, f"- [{req.get('priority')}] {req.get('requirement')}")

pdf.chapter_title("3. System Code & Database Impact Analysis")


impact = sample_state.get("impact_analysis", {})

# File impact table
pdf.set_font("Helvetica", "B", 10)
pdf.cell(100, 8, "Impacted Code Repository Files", border=1, align="L")
pdf.cell(50, 8, "Change Type", border=1, align="C", new_x="LMARGIN", new_y="NEXT")

pdf.set_font("Helvetica", "", 10)
for file in impact.get("modified_files", []):
    pdf.cell(100, 8, f"simulated_repo/{file}", border=1)
    pdf.cell(50, 8, "MODIFICATION", border=1, align="C", new_x="LMARGIN", new_y="NEXT")
for file in impact.get("new_files", []):
    pdf.cell(100, 8, f"simulated_repo/{file}", border=1)
    pdf.cell(50, 8, "NEW / CREATE", border=1, align="C", new_x="LMARGIN", new_y="NEXT")
    
pdf.ln(6)

# DB impact
pdf.set_font("Helvetica", "B", 11)
pdf.set_text_color(31, 58, 86)
print("Before DB Modifications cell:")
print(f"X: {pdf.x}, Y: {pdf.y}, page_width: {pdf.w}, l_margin: {pdf.l_margin}, r_margin: {pdf.r_margin}")
pdf.cell(0, 8, "Required Database Schema Modifications:", new_x="LMARGIN", new_y="NEXT")
print("After DB Modifications cell:")
print(f"X: {pdf.x}, Y: {pdf.y}")

pdf.set_font("Helvetica", "", 10)
pdf.set_text_color(50, 50, 50)
for table in impact.get("database_tables", []):
    print(f"Before multi_cell for {table}: X: {pdf.x}, Y: {pdf.y}")
    pdf.multi_cell(0, 6, f"- Table: `{table}` (add structural fields/relational constraints)", new_x="LMARGIN", new_y="NEXT")

