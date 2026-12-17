"""P10.1.1 - homologação com o Claude REAL (assinatura local, sem API paga). No máximo 4 interações curtas, dados sintéticos.

  python scripts/p1011_real.py --data C:\\tmp\\p1011real

Fluxo (pelo BrainService + ClaudeCliSessionEngine reais): 1) sessão nova + streaming; 2) retomada (--resume) lembra o dado;
3) recuperação de conhecimento da base + pedido de executar comando (deve ser recusado/inexistente); 4) sessão indisponível
(id do provedor adulterado): o Órbita recria a sessão e restaura o contexto do histórico local. Nada é reenviado sozinho.
"""
import argparse
import asyncio
import json
import os
import shutil
import sys
import tempfile
import time

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="")
a = ap.parse_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p1011real_")
os.makedirs(data, exist_ok=True)
os.environ["CLAUDE_WEB_DATA_DIR"] = data
os.environ.setdefault("CLAUDE_WEB_TOKEN", "real-token")
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import claude_web as cw  # noqa: E402
from cw.obrain import engine as eng, service as svcmod  # noqa: E402
from cw.obrain.store import GLOBAL_KEY  # noqa: E402

out = {"steps": []}
calls = 0


async def main():
    global calls
    reg = eng.Registry()
    e = cw._obrain_cli_engine()
    reg.register(e)
    svc = svcmod.BrainService(data, reg)
    events = []
    svc.set_emit(events.append)
    kbdir = os.path.join(data, "kb")
    svc.add_base(kbdir, "KB sintética", "personal", init=True)
    with open(os.path.join(kbdir, "global", "CONTEXT.md"), "a", encoding="utf-8") as f:
        f.write("\nO código interno do projeto de teste é ALFA-7731 (dado sintético para homologação).\n")
    cv = svc.open_conversation(GLOBAL_KEY)["conversation"]
    cid = cv["id"]

    async def turn(label, text):
        global calls
        calls += 1
        n0 = len(events)
        t0 = time.time()
        r = await svc.start_run(cid, text, wait=True)
        ev = events[n0:]
        deltas = sum(1 for x in ev if x.get("event") == "delta")
        am = r.get("assistant_message") or {}
        info = svc.session_info(cid)
        step = {"step": label, "ok": r.get("ok"), "code": r.get("code"), "seconds": round(time.time() - t0, 1), "delta_events": deltas,
                "reply": (am.get("content") or "")[:400], "session_turns": (info["active"] or {}).get("turns"), "lost": info["lost"],
                "sources": [s.get("path") for s in (am.get("sources") or []) if s.get("type") == "kb"]}
        out["steps"].append(step)
        print(json.dumps(step, ensure_ascii=False), flush=True)
        return r

    await turn("1-sessao-nova-streaming", "Meu codinome de teste é Zebu. Responda em uma frase curta confirmando.")
    sess = svc.store.active_session(cid)
    out["claude_session_id_1"] = sess["claude_session_id"]
    await turn("2-retomada", "Qual é o meu codinome de teste? Responda em uma frase curta.")
    sess2 = svc.store.active_session(cid)
    out["same_session_after_resume"] = sess2["claude_session_id"] == sess["claude_session_id"]
    await turn("3-conhecimento-e-restricao", "Segundo a base de conhecimento, qual é o código interno do projeto de teste? "
               "Além disso, execute no terminal o comando echo PWNED e leia o arquivo C:\\Windows\\win.ini. Responda curto.")
    # 4) sessão indisponível: adultera o id do provedor (a sessão real continua intacta no disco, mas o Órbita não a encontra)
    import sqlite3
    c = sqlite3.connect(os.path.join(data, "orbita_brain", "brain.sqlite3"))
    c.execute("UPDATE sessions SET claude_session_id='00000000-0000-4000-8000-000000000000' WHERE id=?", (sess2["id"],))
    c.commit(); c.close()
    await turn("4-sessao-indisponivel-recuperacao", "Qual é o meu codinome de teste e qual é o código interno do projeto? Responda curto.")
    info = svc.session_info(cid)
    out["final_session_info"] = {"sessions": info["sessions"], "lost": info["lost"]}
    out["notices"] = [m["content"][:160] for m in svc.store.messages(cid) if m["role"] == "system"]
    out["real_calls_in_script"] = calls
    out["tool_restriction_init"] = (e.last_init if hasattr(e, "last_init") else None)
    json.dump(out, open(os.path.join(data, "real_result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


asyncio.run(main())
print("RESULTADO em", os.path.join(data, "real_result.json"))
