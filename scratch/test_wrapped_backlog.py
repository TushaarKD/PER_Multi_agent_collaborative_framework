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
        "non_functional": []
    },
    "impact_analysis": {
        "modified_files": [],
        "new_files": [],
        "database_tables": []
    },
    "estimation": {
        "optimistic_hours": 10,
        "expected_hours": 15,
        "pessimistic_hours": 20,
        "confidence_rating": "High",
        "risk_register": []
    },
    "sprint_backlog": [
        {
            "task_id": "TSK-01",
            "title": "Implement transaction safety blocks around checkout order placement using Django's transaction.atomic",
            "description": "Ensure that all database operations related to checkout order placement are wrapped in a transaction block to prevent partial updates and ensure data integrity.",
            "estimated_hours": 5,
            "skill_required": "Backend",
            "assigned_developer": "Samir Shah (Full-Stack Dev)"
        },
        {
            "task_id": "TSK-02",
            "title": "Reduce Stripe API connection latency to ensure payment processing is not impacted during peak hours and for larger transactions.",
            "description": "Optimize Stripe API calls to reduce latency during peak hours and for larger transactions.",
            "estimated_hours": 3,
            "skill_required": "Backend",
            "assigned_developer": "Maik Hoepfel (Senior Backend Dev)"
        }
    ]
}

pdf = ProjectReportPDF()
pdf.create_report(sample_state, "test_wrapped_report.pdf")
print("Wrapped report compiled successfully!")
