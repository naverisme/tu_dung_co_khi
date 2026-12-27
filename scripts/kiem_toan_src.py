"""Read-only source audit: imports, route collisions and unreferenced modules."""

import argparse
import ast
from collections import defaultdict
import json
from pathlib import Path


def audit(root: Path) -> dict:
    files = sorted((root / "src").rglob("*.py"))
    modules = {}
    trees = {}
    errors = []
    for path in files:
        parts = path.relative_to(root).with_suffix("").parts
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        modules[module] = path
        try:
            trees[path] = ast.parse(path.read_text(encoding="utf-8-sig"))
        except (SyntaxError, UnicodeError) as error:
            errors.append({"file": str(path.relative_to(root)), "error": str(error)})
    incoming = defaultdict(set)
    import_candidates = []
    routes = defaultdict(list)
    functions = defaultdict(list)
    consumers = list(trees) + sorted((root / "scripts").rglob("*.py")) + sorted((root / "tests").rglob("*.py"))
    consumers += [root / "run_server.py"]
    for path in consumers:
        try:
            tree = trees.get(path) or ast.parse(path.read_text(encoding="utf-8-sig"))
        except (OSError, SyntaxError, UnicodeError):
            continue
        rel = str(path.relative_to(root))
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        parts = path.relative_to(root).with_suffix("").parts
        package = list(parts[:-1])
        # PEP 562 package export tables use relative module names as strings.
        if path.name == "__init__.py":
            prefix = ".".join(package)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    candidate = prefix + "." + node.value
                    if candidate in modules:
                        incoming[candidate].add(rel + " (lazy export)")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                dependencies = [alias.name for alias in node.names]
                aliases = [(alias.asname or alias.name.split(".")[0], alias.name) for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                prefix = ".".join(package[:len(package) - node.level + 1]) if node.level else ""
                base = ".".join(part for part in (prefix, node.module or "") if part)
                dependencies = [base] + [base + "." + alias.name for alias in node.names]
                aliases = [(alias.asname or alias.name, base + "." + alias.name) for alias in node.names]
            else:
                continue
            for dependency in dependencies:
                if dependency in modules and modules[dependency] != path:
                    incoming[dependency].add(rel)
            if path in trees and path.name != "__init__.py":
                for alias, dependency in aliases:
                    if alias != "*" and alias not in names:
                        import_candidates.append({"file": rel, "line": node.lineno,
                                                  "alias": alias, "dependency": dependency})
        if path not in trees:
            continue
        router_prefix = {"app": ""}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                if getattr(node.value.func, "id", None) == "APIRouter":
                    prefix = next((kw.value.value for kw in node.value.keywords if kw.arg == "prefix"
                                   and isinstance(kw.value, ast.Constant)), "")
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            router_prefix[target.id] = prefix
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            location = {"file": rel, "line": node.lineno, "name": node.name}
            body = list(node.body)
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                body = body[1:]
            if len(body) >= 3:
                functions[ast.dump(ast.Module(body=body, type_ignores=[]))].append(location)
            for decorator in node.decorator_list:
                if (not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute)
                        or decorator.func.attr not in {"get", "post", "put", "delete", "patch"}
                        or not decorator.args or not isinstance(decorator.args[0], ast.Constant)):
                    continue
                owner = getattr(decorator.func.value, "id", None)
                if owner in router_prefix:
                    key = (decorator.func.attr.upper(), router_prefix[owner] + decorator.args[0].value)
                    routes[key].append(location)
    return {
        "python_files": len(files), "python_lines": sum(len(p.read_text(encoding="utf-8-sig").splitlines()) for p in files),
        "syntax_errors": errors,
        "route_collisions": [{"method": key[0], "path": key[1], "locations": rows}
                             for key, rows in routes.items() if len(rows) > 1],
        "duplicate_function_candidates": [rows for rows in functions.values() if len(rows) > 1],
        "unused_import_candidates": import_candidates,
        "unreferenced_module_candidates": [str(path.relative_to(root)) for module, path in modules.items()
                                            if not incoming[module] and path.name != "__init__.py"
                                            and module != "src.system.app.main"],
        "warning": "Candidates need manual validation of reexports, dynamic imports, JS callers and scripts. No deletion performed.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = audit(root)
    if args.output:
        import sys
        sys.path.insert(0, str(root))
        from src.system.thị_giác_vận_hành.tệp_nguyên_tử import ghi_json
        ghi_json(args.output, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
