"""Diagnóstico temporário (CI): mostra o que a plataforma enxerga numa árvore de processos descartável."""
import subprocess, sys, time
from cw import exec_recovery as er, lifecycle as lc

TREE = ("import subprocess, sys, time; c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
        "print(c.pid, flush=True); time.sleep(60)")
p = subprocess.Popen([sys.executable, "-c", TREE], stdout=subprocess.PIPE, text=True)
kid = int(p.stdout.readline())
time.sleep(0.3)
table = lc._process_table()
print("root", p.pid, "kid", kid, "table(root)", table.get(p.pid), "table(kid)", table.get(kid))
print("desc", lc.descendants(p.pid, table))
print("tok root/kid", er.proc_start_token(p.pid), "|", er.proc_start_token(kid))
own = er.Ownership()
own.record("k", p.pid)
print("reg", own.registered("k"))
print("plan", own.plan("k", p.pid))
print("listeners", {k: v for k, v in list(own._listen().items())[:8]})
p.kill()
