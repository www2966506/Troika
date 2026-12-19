# -*- coding: utf-8 -*-
"""AST-поиск незащищённых .group() вызовов: X = re.search/match(...); X.group(...) без 'if X'."""
import ast
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8").read()
tree = ast.parse(src)

issues = []
for func in ast.walk(tree):
    if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
        continue
    # собрать: name -> (line_assigned_from_re_search, line_used_group)
    assigned = {}
    for node in ast.walk(func):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            f = node.value.func
            is_re = (isinstance(f, ast.Attribute) and f.attr in ("search", "match", "fullmatch")
                     and isinstance(f.value, ast.Name) and f.value.id == "re")
            if is_re:
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        assigned[t.id] = node.lineno
    for node in ast.walk(func):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "group":
            base = node.func.value
            if isinstance(base, ast.Name) and base.id in assigned:
                # ищем If-тест переменной между присвоением и использованием
                guarded = False
                for nd in ast.walk(func):
                    if isinstance(nd, ast.If) and isinstance(nd.test, ast.Name) \
                            and nd.test.id == base.id \
                            and assigned[base.id] < nd.lineno <= node.lineno:
                        guarded = True
                    # ternary: _abs_url(x, m.group(1)) if m else None  -> IfExp
                    if isinstance(nd, ast.IfExp) and isinstance(nd.test, ast.Name) \
                            and nd.test.id == base.id:
                        guarded = True
                    # for m in re.finditer(...)  — m всегда валиден
                if not guarded:
                    issues.append((node.lineno, base.id, assigned[base.id],
                                   ast.get_source_segment(src, node)[:90]))

for ln, var, decl, frag in sorted(issues):
    print(f"строка {ln}: переменная {var} (задана на {decl}): {frag}")
print("всего подозрительных:", len(issues))
