"""Runs the snippet Gemini wrote BEFORE it is posted. SQL runs on SQLite, Python in an isolated subprocess
with an empty environment (no secrets), a temp folder and a 5 second limit."""
import os, sqlite3, subprocess, sys, tempfile

def _clip(s, lines=4, width=44):
    rows = [r[:width] for r in str(s).strip().splitlines() if r.strip()]
    return "\n".join(rows[:lines])

def verify(lang, code, setup=""):
    """Returns (ok, output_or_error)."""
    if lang == "sql":
        db = sqlite3.connect(":memory:")
        try:
            if setup.strip():
                db.executescript(setup)
            cols = rows = None
            for stmt in [x.strip() for x in code.split(";") if x.strip()]:
                cur = db.execute(stmt)
                if cur.description:
                    cols, rows = [d[0] for d in cur.description], cur.fetchall()
            out = ""
            if rows is not None:
                out = " | ".join(cols) + "\n" + "\n".join(" | ".join(str(v) for v in row) for row in rows[:3])
            return True, _clip(out)
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"
        finally:
            db.close()
    if lang == "python":
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=5,
                                   cwd=tmp, env={"PATH": os.environ.get("PATH", "")})
            except subprocess.TimeoutExpired:
                return False, "timed out after 5s"
        if r.returncode != 0:
            return False, (r.stderr.strip().splitlines() or ["failed"])[-1]
        return True, _clip(r.stdout)
    return True, ""
