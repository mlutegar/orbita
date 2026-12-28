"""rc41 — migração do banco do Brain v12 (rc39) e v14 (rc40) -> v15 com o CÓDIGO REAL de cada versão (worktrees só de leitura).
  python scripts/rc41_migration_check.py --rc39 <worktree rc39> --rc40 <worktree rc40>
Dados 100% sintéticos, em pasta temporária. Cada etapa roda em subprocesso (o pacote `cw` tem o mesmo nome em todas as versões)."""
import argparse, json, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser(); ap.add_argument("--rc39", required=True); ap.add_argument("--rc40", required=True)
A = ap.parse_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="rc41mig_")
fails = []
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}      # sem janela de console (regra do test_p34)


def check(n, c, extra=""):
    print(("OK   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)


def py(root, code, *args):
    p = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); " + code, root, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=root, env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **NOWIN)
    return p.returncode, (p.stdout + p.stderr).strip()


SEED = r'''
import sqlite3, time, sys
from cw.obrain import store as sm
db = sys.argv[2]
sm.Store(db)                                  # cria o banco com o código REAL da versão
v = sqlite3.connect(db).execute("PRAGMA user_version").fetchone()[0]
c = sqlite3.connect(db); t = time.time()
c.execute("INSERT INTO conversations VALUES('c1','K','project','Conversa sintética','claude',?,?)", (t, t))
for i in range(1, 7):
    c.execute("INSERT INTO messages(id,conv_id,seq,role,content,status,created_at) VALUES(?,?,?,?,?,'ok',?)", (f"m{i}", "c1", i, "user" if i % 2 else "assistant", f"mensagem {i} \u00e7\u00e3o", t))
for n in (1, 2):
    c.execute("INSERT INTO prompts(id,project_key,code,objective,body,status,rev,sha,created_at,updated_at) VALUES(?,?,?,?,?,'sent',1,'s',?,?)", (f"pr{n}", "K", f"P{n}", "obj", "corpo", t, t))
    c.execute("INSERT INTO prompt_runs(id,project_key,code,prompt_rev,prompt_sha,attempt,text,text_sha,cwd,state,created_at,updated_at,claude_session_id) VALUES(?,?,?,1,'s',1,'t','h','/x','completed',?,?,?)", (f"run{n}", "K", f"P{n}", t, t, f"sess-{n}"))
c.commit(); print(v)
'''
CHECK = r'''
import sqlite3, sys, os, json
from cw.obrain import store as sm
db = sys.argv[2]
s = sm.Store(db)
c = sqlite3.connect(db)
q = lambda x: c.execute(x).fetchone()[0]
bk = os.path.join(os.path.dirname(db), "backups", "pre-migracao")
print(json.dumps({"ver": q("PRAGMA user_version"), "integrity": q("PRAGMA integrity_check"), "conv": q("SELECT COUNT(*) FROM conversations"), "msgs": q("SELECT COUNT(*) FROM messages"),
  "prompts": q("SELECT COUNT(*) FROM prompts"), "runs": q("SELECT COUNT(*) FROM prompt_runs"), "sess": q("SELECT claude_session_id FROM prompt_runs WHERE id='run2'"), "txt": q("SELECT content FROM messages WHERE id='m6'"),
  "received": q("SELECT COUNT(*) FROM sqlite_master WHERE name='received_results'"), "backups": sorted(os.listdir(bk)) if os.path.isdir(bk) else []}))
'''
OLD = r'''
import sys
from cw.obrain import store as sm
try:
    sm.Store(sys.argv[2]); print("ABRIU")
except sm.StoreError as e:
    print("RECUSOU", e.code, e)
'''
for tag, root, vwant in (("v12 (rc39)", A.rc39, 12), ("v14 (rc40)", A.rc40, 14)):
    d = os.path.join(T, tag.split()[0]); os.makedirs(d); db = os.path.join(d, "brain.sqlite3")
    rc, out = py(root, SEED, db)
    check(f"{tag}: banco criado pelo código real da versão", rc == 0 and out.splitlines()[-1] == str(vwant), out[-200:])
    rc, out = py(HERE, CHECK, db)
    r = json.loads(out.splitlines()[-1]) if rc == 0 else {}
    check(f"{tag} -> v15: user_version=15, integrity ok", r.get("ver") == 15 and r.get("integrity") == "ok", out[-300:])
    check(f"{tag}: dados preservados (1 conversa, 6 msgs, 2 prompts, 2 execuções, sessão e acentos)", (r.get("conv"), r.get("msgs"), r.get("prompts"), r.get("runs"), r.get("sess"), r.get("txt")) == (1, 6, 2, 2, "sess-2", "mensagem 6 ção"), str(r))
    check(f"{tag}: tabela received_results criada", r.get("received") == 1)
    check(f"{tag}: backup pré-migração criado (brain-v{vwant}-*.sqlite3)", len(r.get("backups", [])) == 1 and r["backups"][0].startswith(f"brain-v{vwant}-"), str(r.get("backups")))
    rc, out2 = py(HERE, CHECK, db)
    r2 = json.loads(out2.splitlines()[-1])
    check(f"{tag}: idempotente (2ª abertura: mesmos dados, nenhum backup novo)", r2["ver"] == 15 and r2["backups"] == r["backups"] and (r2["msgs"], r2["runs"]) == (6, 2))
    rc, o = py(root, OLD, db)
    check(f"{tag}: código da {'rc39' if vwant == 12 else 'rc40'} RECUSA o banco v15 (db_too_new) sem alterá-lo", "RECUSOU db_too_new" in o, o[-200:])
    rc, out3 = py(HERE, CHECK, db)
    check(f"{tag}: banco intacto depois da recusa", json.loads(out3.splitlines()[-1])["ver"] == 15 and json.loads(out3.splitlines()[-1])["msgs"] == 6)
    print("   mensagem da rc:", o.strip()[-120:])
shutil.rmtree(T, ignore_errors=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
