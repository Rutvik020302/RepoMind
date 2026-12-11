import ast
import re
from collections import Counter
from pathlib import Path
import networkx as nx

SECRET_RE = re.compile(r"""(?i)\b(api[_-]?key|secret|password|token)\b\s*=\s*['"][^'"]{6,}['"]""")

def analyze_python_file(path: Path, relative_path: str) -> dict:
    source = path.read_text(encoding="utf-8", errors="replace")
    lines = source.splitlines()
    loc = sum(bool(line.strip()) for line in lines)
    findings = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"path": relative_path, "language": "Python", "loc": loc,
                "function_count": 0, "class_count": 0, "complexity": 0.0,
                "imports": [], "findings": [{"severity": "Medium", "rule": "syntax-error",
                "message": f"Python syntax could not be parsed: {exc.msg}", "line": exc.lineno or 1}]}

    functions = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    imports = []
    branch_nodes = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.ExceptHandler,
                    ast.With, ast.AsyncWith, ast.IfExp, ast.BoolOp, ast.comprehension)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module.split(".")[0])
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            findings.append({"severity": "High", "rule": "dynamic-code-execution",
                             "message": f"Use of {node.func.id}() can execute dynamically supplied code.",
                             "line": getattr(node, "lineno", 1)})
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append({"severity": "Medium", "rule": "bare-except",
                             "message": "Bare except catches all exceptions and may hide errors.",
                             "line": getattr(node, "lineno", 1)})
        if isinstance(node, ast.ExceptHandler) and any(isinstance(c, ast.Pass) for c in node.body):
            findings.append({"severity": "Medium", "rule": "empty-exception-handler",
                             "message": "Exception handler contains pass; failures may be silently ignored.",
                             "line": getattr(node, "lineno", 1)})

    for number, line in enumerate(lines, 1):
        if SECRET_RE.search(line):
            findings.append({"severity": "High", "rule": "possible-hardcoded-secret",
                             "message": "Assignment resembles a hard-coded credential; verify and move secrets to secure configuration.",
                             "line": number})

    return {"path": relative_path, "language": "Python", "loc": loc,
            "function_count": len(functions), "class_count": len(classes),
            "complexity": float(1 + sum(isinstance(n, branch_nodes) for n in ast.walk(tree))),
            "imports": sorted(set(imports)), "findings": findings}

def calculate_risk(item: dict):
    # Explainable prototype heuristic; deliberately not represented as ML.
    score = min(item["complexity"] * 1.5, 30) + min(item["loc"] / 20, 20)
    score += min(item["function_count"] * 1.5, 15) + min(item["dependency_count"] * 2, 15)
    score += sum(15 if f["severity"] == "High" else 7 for f in item["findings"])
    score = round(min(score, 100), 1)
    return score, ("High" if score >= 60 else "Medium" if score >= 30 else "Low")

def analyze_repository(root: Path):
    excluded = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}
    paths = [p for p in root.rglob("*") if p.is_file() and not any(x in excluded for x in p.parts)]
    langs = Counter()
    analyzed = []
    module_map = {}
    for p in paths:
        ext = p.suffix.lower()
        lang = {".py":"Python", ".js":"JavaScript", ".jsx":"JavaScript", ".ts":"TypeScript",
                ".tsx":"TypeScript", ".java":"Java", ".cs":"C#", ".go":"Go", ".rb":"Ruby",
                ".php":"PHP"}.get(ext, "Other")
        langs[lang] += 1
        if ext == ".py":
            rel = p.relative_to(root).as_posix()
            result = analyze_python_file(p, rel)
            analyzed.append(result)
            module_map[p.stem] = rel

    graph = nx.DiGraph()
    graph.add_nodes_from(x["path"] for x in analyzed)
    for item in analyzed:
        for module in item["imports"]:
            target = module_map.get(module)
            if target and target != item["path"]:
                graph.add_edge(item["path"], target)
    for item in analyzed:
        item["dependency_count"] = graph.out_degree(item["path"])
        item["risk_score"], item["risk_level"] = calculate_risk(item)

    findings = [{"file": item["path"], **f} for item in analyzed for f in item["findings"]]
    return {"total_files": len(paths), "analyzed_files": len(analyzed), "languages": dict(langs),
            "dependency_edges": graph.number_of_edges(), "files": analyzed, "findings": findings}
