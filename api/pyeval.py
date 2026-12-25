"""pyeval: score model-written Python answers against test cases and log reproducible failures.

Usage: python pyeval.py tasks.json answers.json [-o report.json]
Each task has an id, entrypoint, and tests [{"args": [...], "expected": ...}].
Each answer is {"task_id": ..., "code": "..."}; code runs in a subprocess with a timeout.
"""
import argparse, json, subprocess, sys, tempfile, textwrap, os, ast
from pathlib import Path

RUNNER = textwrap.dedent('''
    import contextlib, json, os, sys, traceback
    from pathlib import Path
    ns = {}
    try:
        # Keep answer output separate from the JSON result, even without a newline.
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
            exec(compile(Path(sys.argv[1]).read_text(encoding="utf-8"), "answer", "exec"), ns)
            fn = ns[sys.argv[2]]
            out = fn(*json.load(sys.stdin))
        print(json.dumps({"ok": True, "value": out}, allow_nan=False))
    except BaseException as exc:
        print(json.dumps({"ok": False, "trace": traceback.format_exc(), "error_type": type(exc).__name__}))
''')

def classify(res, expected):
    if res.get("timeout"):
        return "timeout"
    if not res["ok"]:
        trace = res.get("trace", "").strip().splitlines()
        error_type = res.get("error_type") or (trace[-1].split(":", 1)[0] if trace else "")
        for name in ("SyntaxError", "NameError", "KeyError", "IndexError", "TypeError", "RecursionError"):
            if name == error_type:
                return name
        return "exception"
    return "pass" if res["value"] == expected else "wrong_answer"

def run_case(code, entry, args, timeout=3):
    with tempfile.TemporaryDirectory() as d:
        a, r = os.path.join(d, "a.py"), os.path.join(d, "r.py")
        Path(a).write_text(code, encoding="utf-8")
        Path(r).write_text(RUNNER, encoding="utf-8")
        try:
            p = subprocess.run([sys.executable, "-I", "-X", "utf8", r, a, entry],
                               input=json.dumps(args), encoding="utf-8",
                               capture_output=True, text=True, timeout=timeout)
            return json.loads(p.stdout.strip().splitlines()[-1])
        except subprocess.TimeoutExpired:
            return {"ok": False, "timeout": True}
        except Exception as e:
            return {"ok": False, "trace": f"runner failure: {e}"}

def quality_flags(code):
    flags = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return ["does_not_parse"]
    if not ast.get_docstring(tree) and not any(ast.get_docstring(n) for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        flags.append("no_docstring")
    if any(isinstance(n, ast.ExceptHandler) and n.type is None for n in ast.walk(tree)):
        flags.append("bare_except")
    return flags

def evaluate(tasks, answers):
    by_id = {t["id"]: t for t in tasks}
    if len(by_id) != len(tasks):
        raise ValueError("duplicate task id")
    for answer in answers:
        if answer["task_id"] not in by_id:
            raise ValueError("answer references an unknown task")
        if not isinstance(answer["code"], str):
            raise ValueError("answer code must be text")
    report = []
    for ans in answers:
        t = by_id[ans["task_id"]]
        cases = []
        for c in t["tests"]:
            res = run_case(ans["code"], t["entrypoint"], c["args"])
            cases.append({"args": c["args"], "expected": c["expected"], "verdict": classify(res, c["expected"]),
                          "got": res.get("value"), "trace": res.get("trace")})
        passed = sum(c["verdict"] == "pass" for c in cases)
        report.append({"task_id": t["id"], "passed": passed, "total": len(cases),
                       "failure_modes": sorted({c["verdict"] for c in cases if c["verdict"] != "pass"}),
                       "quality_flags": quality_flags(ans["code"]), "cases": cases})
    return report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks"); ap.add_argument("answers"); ap.add_argument("-o")
    a = ap.parse_args()
    try:
        tasks, answers = [json.loads(Path(path).read_text(encoding="utf-8-sig"))
                          for path in (a.tasks, a.answers)]
        rep = evaluate(tasks, answers)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        ap.error(f"invalid input: {exc}")
    for r in rep:
        print(f'{r["task_id"]}: {r["passed"]}/{r["total"]} modes={r["failure_modes"]} flags={r["quality_flags"]}')
    if a.o: Path(a.o).write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
