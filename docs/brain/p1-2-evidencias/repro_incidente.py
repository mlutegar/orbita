import asyncio, sys, time, types
sys.path.insert(0, ".")
import claude_web as cw
from claude_agent_sdk import AssistantMessage, TextBlock
from cw.run_tracker import RunTracker

K = "C:/repro::s1"
cw.S.paths[K] = "."
cw.emit = lambda *a, **k: None
cw.broadcast = lambda *a, **k: None
for n, v in (("touch_session_meta", lambda k: None), ("flush_transcripts", lambda force=False: None), ("_record_cost", lambda *a, **k: None),
             ("_ensure_idle_listener", lambda k: None), ("_build_fixed_context_prefix", lambda *a, **k: ""),
             ("claude_model_for_key", lambda k: "claude-sonnet-5-5"), ("_session_cli", lambda: ("/f", "externo")), ("_cli_version", lambda p, fresh=False: "2.1.341")):
    setattr(cw, n, v)
cw._cancel_idle_listener = lambda k: asyncio.sleep(0)
cw.RUNS = RunTracker()

class Hung(cw.ClaudeSDKClient):
    def __init__(self):
        self.interrupts = 0
        self._transport = types.SimpleNamespace(_process=types.SimpleNamespace(returncode=None))
    async def query(self, t): pass
    async def receive_response(self):
        yield AssistantMessage(content=[TextBlock(text="x")], model="m")
        await asyncio.Event().wait()                     # o CLI "trava": nunca envia o fim
    async def interrupt(self):
        self.interrupts += 1
        await asyncio.Event().wait()                     # e não responde ao interrupt
    async def disconnect(self): pass

class Req:
    query_params = {"t": cw.TOKEN}; cookies = {}
    async def json(self): return {"key": K}

async def main():
    cw.S.clients[K] = Hung()
    t = asyncio.ensure_future(cw.run_send("tarefa", K))
    await asyncio.sleep(0.3)
    print("1) apos enviar: busy=%s lock_travado=%s UPDATE_GATE.admitted=%s" % (cw.S.busy.get(K), cw.S.send_locks[K].locked(), cw.UPDATE_GATE.admitted))
    t0 = time.time(); await cw.api_interrupt(Req()); print("2) Parar respondeu em %.1fs" % (time.time() - t0))
    print("3) apos Parar:  busy=%s lock_travado=%s UPDATE_GATE.admitted=%s tarefa_da_execucao_terminou=%s" % (cw.S.busy.get(K), cw.S.send_locks[K].locked(), cw.UPDATE_GATE.admitted, t.done()))
    t2 = asyncio.ensure_future(cw.run_send("proxima mensagem", K))
    await asyncio.sleep(1.0)
    print("4) nova mensagem 1s depois: executou=%s (esperando o lock)" % (t2.done() or cw.S.busy.get(K)))
    print("5) atualizador veria execucoes ativas:", cw._ru_activity()["reasons"])
    ls = cw.S.send_locks[K]
    print("6) watchdog antigo so reseta busy se key not in S.clients -> key in S.clients =", K in cw.S.clients)
    t.cancel(); t2.cancel()
asyncio.run(main())
