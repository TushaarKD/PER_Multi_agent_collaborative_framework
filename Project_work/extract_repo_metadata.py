# Project_work/extract_repo_metadata.py
import os
import subprocess
import json
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.join(os.path.dirname(BASE_DIR), "dummy_project_data")
OUTPUT_ROSTER_PATH = os.path.join(BASE_DIR, "simulated_repo", "dynamic_roster.json")
OUTPUT_HOTSPOTS_PATH = os.path.join(BASE_DIR, "simulated_repo", "hotspots.json")

def run_git_cmd(args, cwd):
    """Safely runs a git command and returns output as string."""
    try:
        # On Windows, shell=True can be helpful for standard git installations
        result = subprocess.run(["git"] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", shell=True)
        if result.returncode != 0:
            print(f"Git warning/error running command {args}: {result.stderr.strip()}")
            return ""
        return result.stdout
    except Exception as e:
        print(f"Failed to run git command: {str(e)}")
        return ""

def main():
    print(f"Analyzing Git repository in: {REPO_DIR}")
    if not os.path.exists(REPO_DIR) or not os.path.isdir(os.path.join(REPO_DIR, ".git")):
        print("Error: Target dummy_project_data is not a git repository. Verify clone.")
        return

    # 1. Extract Top Contributors
    print("Extracting commit logs for developer roster...")
    # git log --format="%aN" - count how many commits per author
    author_logs = run_git_cmd(["log", "--format=%aN"], REPO_DIR)
    if not author_logs:
        print("Could not retrieve authors from git log.")
        return

    author_counts = {}
    for line in author_logs.split("\n"):
        name = line.strip()
        if name:
            author_counts[name] = author_counts.get(name, 0) + 1

    # Sort authors by commit count
    sorted_authors = sorted(author_counts.items(), key=lambda x: x[1], reverse=True)
    # Take top 5 active developers
    top_authors = sorted_authors[:5]
    print(f"Top contributors found: {top_authors}")

    # 2. Extract Author Code Module Familiarity
    team_roster = []
    default_skills = [["Backend"], ["Database"], ["Frontend"], ["DevOps"], ["Testing"]]
    roles = ["Principal Architect", "Senior Backend Dev", "Full-Stack Dev", "Database Lead", "QA Automation Engineer"]

    for idx, (name, commit_count) in enumerate(top_authors):
        # Scan what files this author modified to map their skills dynamically
        author_files_log = run_git_cmd(["log", f"--author={name}", "--name-only", "--format="], REPO_DIR)
        
        # Determine skill set from modified files
        skills = set()
        for file_line in author_files_log.split("\n"):
            file_path = file_line.strip()
            if not file_path:
                continue
            # If they touched checkout/payment/order/shipping files -> Backend
            if re.search(r"checkout|payment|order|shipping|basket", file_path):
                skills.add("Backend")
            # If they touched database models or migrations -> Database
            if "models.py" in file_path or "migrations" in file_path:
                skills.add("Database")
            # If they touched HTML/CSS/JS or static files -> Frontend
            if re.search(r"\.html|\.css|\.js|static", file_path):
                skills.add("Frontend")
            # If they touched test files -> Testing
            if "test" in file_path or "tests/" in file_path:
                skills.add("Testing")

        # Fallback skill if none detected
        if not skills:
            skills.update(default_skills[idx % len(default_skills)])

        # Assign experience based on commit density
        exp_years = max(2, min(10, int(commit_count / 150) + 2))
        role = roles[idx % len(roles)]
        
        team_roster.append({
            "name": name,
            "role": role,
            "skills": list(skills),
            "experience_years": exp_years,
            "available_sprint_hours": 32 if idx % 2 == 1 else 40
        })

    # Save Dynamic Team Roster
    os.makedirs(os.path.dirname(OUTPUT_ROSTER_PATH), exist_ok=True)
    with open(OUTPUT_ROSTER_PATH, "w", encoding="utf-8") as f:
        json.dump(team_roster, f, indent=2)
    print(f"Saved dynamic team roster ({len(team_roster)} members) to {OUTPUT_ROSTER_PATH}")

    # 3. Extract Codebase Hotspots (top modified python files)
    print("Extracting code modification hotspots...")
    hotspot_logs = run_git_cmd(["log", "--name-only", "--format="], REPO_DIR)
    
    file_counts = {}
    for line in hotspot_logs.split("\n"):
        file_path = line.strip()
        # Filter only oscar core source code python files
        if file_path.startswith("src/oscar/") and file_path.endswith(".py"):
            file_counts[file_path] = file_counts.get(file_path, 0) + 1

    sorted_files = sorted(file_counts.items(), key=lambda x: x[1], reverse=True)
    hotspots = [{"file": path, "changes_count": count} for path, count in sorted_files[:30]]

    with open(OUTPUT_HOTSPOTS_PATH, "w", encoding="utf-8") as f:
        json.dump(hotspots, f, indent=2)
    print(f"Saved codebase hotspot list ({len(hotspots)} files) to {OUTPUT_HOTSPOTS_PATH}")

if __name__ == "__main__":
    main()
