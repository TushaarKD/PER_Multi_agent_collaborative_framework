import fpdf
from fpdf import FPDF

pdf = FPDF()
pdf.add_page()
pdf.set_font("Helvetica", size=10)
task = {
    "task_id": "TSK-01",
    "title": "Create subscription.py logic",
    "description": "Implement class and methods for subscription plans.",
    "estimated_hours": 8,
    "assigned_developer": "Alex Mercer"
}
pdf.set_draw_color(31, 58, 86)
pdf.set_line_width(0.5)

print("1. Before title cell:", pdf.x, pdf.y)
title = f"[{task.get('task_id', 'TASK')}] {task.get('title', 'Untitled Task')}"
pdf.cell(0, 8, title, border="TLR", fill=True, new_x="LMARGIN", new_y="NEXT")

print("2. Before desc multi_cell:", pdf.x, pdf.y)
desc = task.get("description", "")
skill = "Backend"
desc_text = f"Description: {desc}\nRequired Skill: {skill}"
pdf.multi_cell(0, 5, desc_text, border="LR", fill=True, new_x="LMARGIN", new_y="NEXT")

print("3. Before footer cell:", pdf.x, pdf.y)
footer_text = f"Hours: {task.get('estimated_hours', 'N/A')} hrs  |  Assignee: {task.get('assigned_developer', 'Unassigned')}"
pdf.cell(0, 8, footer_text, border="BLR", fill=True, new_x="LMARGIN", new_y="NEXT")
print("4. After footer cell:", pdf.x, pdf.y)
