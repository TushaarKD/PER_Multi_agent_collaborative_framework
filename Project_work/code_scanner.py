# Project_work/code_scanner.py
import os
import ast

class CodeScanner:
    """Uses Python's AST parser to inspect code structure without executing it."""
    
    @staticmethod
    def scan_file(file_path: str) -> dict:
        """Parses a single python file and extracts structural metadata."""
        if not os.path.exists(file_path):
            return {"error": f"File {file_path} not found"}

        with open(file_path, "r", encoding="utf-8") as f:
            code = f.read()

        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return {"error": f"Syntax error during parsing: {str(e)}"}

        file_metadata = {
            "classes": [],
            "functions": []
        }

        for node in tree.body:
            # Extract Class Metadata
            if isinstance(node, ast.ClassDef):
                class_info = {
                    "name": node.name,
                    "docstring": ast.get_docstring(node) or "",
                    "methods": []
                }
                
                for item in node.body:
                    if isinstance(item, ast.FunctionDef):
                        args = [arg.arg for arg in item.args.args]
                        class_info["methods"].append({
                            "name": item.name,
                            "arguments": args,
                            "docstring": ast.get_docstring(item) or ""
                        })
                file_metadata["classes"].append(class_info)
                
            # Extract Module-level Function Metadata
            elif isinstance(node, ast.FunctionDef):
                args = [arg.arg for arg in node.args.args]
                file_metadata["functions"].append({
                    "name": node.name,
                    "arguments": args,
                    "docstring": ast.get_docstring(node) or ""
                })

        return file_metadata

    @classmethod
    def scan_directory(cls, dir_path: str) -> dict:
        """Scans all python files in the directory (recursively) and aggregates structures."""
        repo_structure = {}
        
        if not os.path.isdir(dir_path):
            return {"error": f"Directory {dir_path} not found"}

        for root, _, files in os.walk(dir_path):
            for file in files:
                if file.endswith(".py"):
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, dir_path).replace("\\", "/")
                    repo_structure[rel_path] = cls.scan_file(full_path)

        return repo_structure

    @classmethod
    def get_codebase_summary(cls, dir_path: str) -> str:
        """Generates a text summary of the codebase structure suitable for LLM injection."""
        structure = cls.scan_directory(dir_path)
        if "error" in structure:
            return f"Error scanning codebase: {structure['error']}"

        summary_lines = ["Codebase Structure Summary:\n"]
        for filepath, content in structure.items():
            summary_lines.append(f"File: {filepath}")
            
            # Append class details
            for cls_info in content.get("classes", []):
                summary_lines.append(f"  Class: {cls_info['name']}")
                if cls_info['docstring']:
                    summary_lines.append(f"    Docstring: {cls_info['docstring']}")
                for method in cls_info.get("methods", []):
                    summary_lines.append(f"    Method: {method['name']}({', '.join(method['arguments'])})")
                    if method['docstring']:
                        summary_lines.append(f"      Docstring: {method['docstring']}")
            
            # Append standalone function details
            for func_info in content.get("functions", []):
                summary_lines.append(f"  Function: {func_info['name']}({', '.join(func_info['arguments'])})")
                if func_info['docstring']:
                    summary_lines.append(f"    Docstring: {func_info['docstring']}")
            summary_lines.append("") # Blank line separator
            
        return "\n".join(summary_lines)

if __name__ == "__main__":
    # Test scanner on the mock repo
    base_dir = os.path.dirname(os.path.abspath(__file__))
    sim_repo_dir = os.path.join(base_dir, "simulated_repo")
    print(CodeScanner.get_codebase_summary(sim_repo_dir))
