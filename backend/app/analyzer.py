
import ast
import re
from collections import Counter
from pathlib import Path

import networkx as nx


SECRET_RE = re.compile(
    r"""(?i)\b(api[_-]?key|secret|password|token)\b\s*[:=]\s*['"][^'"]{6,}['"]"""
)

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".idea",
    ".vscode",
}

LANGUAGE_MAP = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".cs": "C#",
    ".go": "Go",
    ".rb": "Ruby",
    ".php": "PHP",
}

BRANCH_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.Try,
    ast.ExceptHandler,
    ast.With,
    ast.AsyncWith,
    ast.IfExp,
    ast.BoolOp,
    ast.comprehension,
)


def analyze_python_file(path: Path, relative_path: str) -> dict:
    """Analyze a Python file using AST-based static analysis."""

    try:
        source = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {
            "path": relative_path,
            "language": "Python",
            "loc": 0,
            "function_count": 0,
            "class_count": 0,
            "complexity": 0.0,
            "imports": [],
            "findings": [
                {
                    "severity": "Medium",
                    "rule": "file-read-error",
                    "message": f"Unable to read this file: {exc.__class__.__name__}.",
                    "line": 1,
                }
            ],
        }

    lines = source.splitlines()
    loc = sum(bool(line.strip()) for line in lines)
    findings = []

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {
            "path": relative_path,
            "language": "Python",
            "loc": loc,
            "function_count": 0,
            "class_count": 0,
            "complexity": 0.0,
            "imports": [],
            "findings": [
                {
                    "severity": "Medium",
                    "rule": "syntax-error",
                    "message": (
                        f"Python syntax could not be parsed: {exc.msg}"
                    ),
                    "line": exc.lineno or 1,
                }
            ],
        }

    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    ]

    classes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
    ]

    imports = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):
            imports.extend(
                alias.name.split(".")[0]
                for alias in node.names
            )

        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module.split(".")[0])

        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in {"eval", "exec"}
        ):
            findings.append(
                {
                    "severity": "High",
                    "rule": "dynamic-code-execution",
                    "message": (
                        f"Use of {node.func.id}() can execute "
                        "dynamically supplied code."
                    ),
                    "line": getattr(node, "lineno", 1),
                }
            )

        if isinstance(node, ast.ExceptHandler):

            if node.type is None:
                findings.append(
                    {
                        "severity": "Medium",
                        "rule": "bare-except",
                        "message": (
                            "Bare except catches all exceptions "
                            "and may hide errors."
                        ),
                        "line": getattr(node, "lineno", 1),
                    }
                )

            if any(isinstance(child, ast.Pass) for child in node.body):
                findings.append(
                    {
                        "severity": "Medium",
                        "rule": "empty-exception-handler",
                        "message": (
                            "Exception handler contains pass; "
                            "failures may be silently ignored."
                        ),
                        "line": getattr(node, "lineno", 1),
                    }
                )

    for number, line in enumerate(lines, start=1):
        if SECRET_RE.search(line):
            findings.append(
                {
                    "severity": "High",
                    "rule": "possible-hardcoded-secret",
                    "message": (
                        "Assignment resembles a hard-coded credential; "
                        "verify and move secrets to secure configuration."
                    ),
                    "line": number,
                }
            )

    complexity = 1 + sum(
        isinstance(node, BRANCH_NODES)
        for node in ast.walk(tree)
    )

    return {
        "path": relative_path,
        "language": "Python",
        "loc": loc,
        "function_count": len(functions),
        "class_count": len(classes),
        "complexity": float(complexity),
        "imports": sorted(set(imports)),
        "findings": findings,
    }


def calculate_risk(item: dict):
    """
    Calculate an explainable heuristic risk score.

    This is a rule-based prototype, not a trained machine-learning model.
    """

    score = min(item["complexity"] * 1.5, 30)
    score += min(item["loc"] / 20, 20)
    score += min(item["function_count"] * 1.5, 15)
    score += min(item["dependency_count"] * 2, 15)

    score += sum(
        15 if finding["severity"] == "High" else 7
        for finding in item["findings"]
    )

    score = round(min(score, 100), 1)

    if score >= 60:
        risk_level = "High"
    elif score >= 30:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return score, risk_level


def analyze_repository(root: Path):
    """Analyze supported source files in a repository directory."""

    root = Path(root).resolve()

    paths = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        relative_parts = path.relative_to(root).parts

        if any(part in EXCLUDED_DIRS for part in relative_parts):
            continue

        paths.append(path)

    paths.sort()

    languages = Counter()
    analyzed = []
    module_map = {}

    for path in paths:
        extension = path.suffix.lower()
        language = LANGUAGE_MAP.get(extension, "Other")

        languages[language] += 1

        if extension != ".py":
            continue

        relative_path = path.relative_to(root).as_posix()

        result = analyze_python_file(path, relative_path)
        analyzed.append(result)

        module_map[path.stem] = relative_path

    graph = nx.DiGraph()

    graph.add_nodes_from(
        item["path"] for item in analyzed
    )

    for item in analyzed:
        for module in item["imports"]:
            target = module_map.get(module)

            if target and target != item["path"]:
                graph.add_edge(item["path"], target)

    for item in analyzed:
        item["dependency_count"] = graph.out_degree(
            item["path"]
        )

        item["risk_score"], item["risk_level"] = calculate_risk(
            item
        )

    findings = [
        {
            "file": item["path"],
            **finding,
        }
        for item in analyzed
        for finding in item["findings"]
    ]

    return {
        "total_files": len(paths),
        "analyzed_files": len(analyzed),
        "languages": dict(languages),
        "dependency_edges": graph.number_of_edges(),
        "files": analyzed,
        "findings": findings,
    }
