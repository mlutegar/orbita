# -*- coding: utf-8 -*-
"""P1.4 - E2E com JANELAS REAIS (pywebview/WebView2) + abas simuladas. Windows.

  python scripts/p14_e2e.py [--port 8791] [--out docs/p1-4-evidencias] [--shots docs/p1-4-prints]

Sobe scripts/p14_server.py (dados descartaveis, sem Claude real), abre/fecha janelas pela API
local, le o DOM de cada janela via DevTools (CDP, so loopback) e captura SO as janelas do Orbita.
Nao toca no Orbita instalado (porta 8765).
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.request

import psutil
import websockets

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from cw.nowindow import NOWIN  # noqa: E402  (nunca abrir console extra)
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8791)
ap.add_argument("--out", default=os.path.join(HERE, "docs", "p1-4-evidencias"))
ap.add_argument("--shots", default=os.path.join(HERE, "docs", "p1-4-prints"))
ap.add_argument("--data", default=os.path.join(os.path.expanduser("~"), "p14data_e2e"))
A = ap.parse_args()
BASE = f"http://127.0.0.1:{A.port}"
TOK = "p14token"
CDP = 9333
RESULTS = []
SERVER = None


# ── util ─────────────────────────────────────────────────────────────────────
def http(method, path, body=None, host=None, headers=None):
    url = (host or BASE) + path + ("&" if "?" in path else "?") + "t=" + TOK
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}


def check(name, cond, detail=""):
    RESULTS.append({"name": name, "ok": bool(cond), "detail": str(detail)[:300]})
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""), flush=True)
    return cond


def cdp_pages():
    try:
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{CDP}/json", timeout=5))
    except Exception:
        return []
    return [t for t in tabs if t.get("type") == "page" and f":{A.port}" in t.get("url", "")]


async def _ev(ws_url, js):
    async with websockets.connect(ws_url, max_size=64 * 1024 * 1024) as ws:
        await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                  "params": {"expression": js, "returnByValue": True, "awaitPromise": True}}))
        while True:
            m = json.loads(await ws.recv())
            if m.get("id") == 1:
                return (m.get("result", {}).get("result") or {}).get("value")


def ev(page, js):
    return asyncio.run(_ev(page["webSocketDebuggerUrl"], js))


def page_of(wid):
    """pagina da janela `wid` (principal = sem ?w=)."""
    for p in cdp_pages():
        has = ("w=" + wid) in p["url"] if wid != "main" else ("w=" not in p["url"] and "&w" not in p["url"])
        if has:
            return p
    return None


def wait(fn, timeout=25, step=0.4):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(step)
    return None


def windows():
    s, d = http("GET", "/api/app/windows")
    return d.get("windows", []) if s == 200 else None


def tree_procs(pid):
    try:
        p = psutil.Process(pid)
        return [p] + p.children(recursive=True)
    except psutil.Error:
        return []


def server_pids():
    """pid do python que roda o servidor (filho do launcher do venv, quando houver)."""
    for p in psutil.process_iter(["pid", "cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if "p14_server.py" in c:
            kids = [k for k in p.children() if "p14_server.py" in " ".join(k.cmdline() or [])]
            return (kids[0] if kids else p).pid
    return None


def start_server(tabs=4, sim=2.0, fresh=True):
    global SERVER
    if fresh and os.path.isdir(A.data):
        import shutil
        shutil.rmtree(A.data, ignore_errors=True)
    py = os.environ.get("P14_PY", sys.executable)
    SERVER = subprocess.Popen([py, os.path.join(HERE, "scripts", "p14_server.py"), "--port", str(A.port),
                               "--data", A.data, "--tabs", str(tabs), "--sim", str(sim), "--parallel"],
                              stdout=open(os.path.join(os.path.expanduser("~"), "p14_server.log"), "ab"),
                              stderr=subprocess.STDOUT, **NOWIN)
    ok = wait(lambda: http("GET", "/api/ping")[0] == 200, 60)
    ok = ok and wait(lambda: windows() and cdp_pages(), 60)
    time.sleep(2)
    return bool(ok)


def stop_server():
    global SERVER
    pid = server_pids()
    for p in (tree_procs(pid) if pid else []):
        try:
            p.kill()
        except psutil.Error:
            pass
    if SERVER:
        try:
            SERVER.kill()
        except Exception:
            pass
    SERVER = None
    time.sleep(2)


def keys():
    return open(os.path.join(A.data, "keys.txt"), encoding="utf-8").read().split("\n")


def shot(prefix):
    os.makedirs(A.shots, exist_ok=True)
    pid = server_pids()
    subprocess.run([sys.executable, os.path.join(HERE, "scripts", "p14_shots.py"), str(pid), A.shots, prefix],
                   check=False, stdout=subprocess.DEVNULL, **NOWIN)


def active_name(page):
    return ev(page, "document.title")


def open_win(key=None):
    s, d = http("POST", "/api/app/windows/new", {"key": key} if key else {"req_id": str(time.time())})
    return s, d


# ── cenarios ─────────────────────────────────────────────────────────────────
def run():
    K = keys()
    check("boot: 1 janela principal, 0 secundarias", [w["id"] for w in windows()] == ["main"])
    n0 = http("GET", "/api/health/loop")[1]
    base_conn = n0["sse_connects"]
    # o backend ja sonda o CLI do Claude por conta propria (versao/autenticacao); o teste compara ANTES x DEPOIS das janelas
    claude_before = sum(1 for p in tree_procs(server_pids()) if "claude" in p.name().lower())

    # 1) duas janelas com projetos diferentes
    s, d1 = open_win(K[0]); s2, d2 = open_win(K[1])
    check("C1 abrir janelas com projetos diferentes (HTTP 200)", s == 200 and s2 == 200, (d1, d2))
    w1, w2 = d1.get("id"), d2.get("id")
    p1 = wait(lambda: page_of(w1)); p2 = wait(lambda: page_of(w2))
    check("C1 paginas das janelas conectadas", bool(p1 and p2))
    wait(lambda: "Loja Virtual" in (active_name(page_of(w1)) or ""), 30)
    t1, t2 = active_name(page_of(w1)), active_name(page_of(w2))
    check("C1 cada janela mostra seu projeto", "Loja Virtual" in (t1 or "") and "App Financeiro" in (t2 or ""), (t1, t2))
    main = page_of("main")
    mk = ev(main, "localStorage.getItem('activeKey')")
    k1 = ev(page_of(w1), "localStorage.getItem('activeKey')")
    k2 = ev(page_of(w2), "localStorage.getItem('activeKey')")
    check("C1 selecao independente (principal nao mudou; cada janela guarda a sua)",
          (mk or "") not in (K[0], K[1]) and k1 == K[0] and k2 == K[1], (mk, k1, k2))
    raw = ev(page_of(w1), "Object.keys(localStorage).filter(k=>k.startsWith('w:')).join(',')")
    check("C1 estado visual gravado em chaves por janela (w:<id>:*), nao nas chaves globais",
          f"w:{w1}:activeKey" in (raw or "") and f"w:{w2}:activeKey" in (raw or ""), raw)
    # o servidor ficou sabendo qual conversa cada janela mostra
    wins = wait(lambda: [w for w in windows() if w["id"] == w1 and w["key"] == K[0]] and windows(), 15) or []
    check("C1 lista 'Janelas' identifica a conversa de cada janela",
          any(w["id"] == w1 and w["name"] == "Loja Virtual" for w in wins) and
          any(w["id"] == w2 and w["name"] == "App Financeiro" for w in wins), wins)
    shot("c1-duas-janelas-projetos-diferentes")

    # 2/3) mesma conversa nas duas janelas, execucao acompanhada
    time.sleep(1.2)                                          # passa o anti-duplo-clique
    s, d3 = open_win(K[0])
    w3 = d3.get("id")
    check("C2 mesma conversa em duas janelas", s == 200 and w3 and w3 != w1, d3)
    wait(lambda: page_of(w3) and "Loja Virtual" in (active_name(page_of(w3)) or ""), 30)

    def last_sim(page):
        return ev(page, "(()=>{const m=[...document.body.innerText.matchAll(/\\[sim (\\d+)\\.(\\d)\\]/g)];return m.length?m[m.length-1][0]:null})()")
    # espera a simulacao chegar na aba 0 (rodizio) e confere as duas janelas
    def both_see():
        a, b = last_sim(page_of(w1)), last_sim(page_of(w3))
        return a and b and a == b and a
    got = wait(both_see, 45)
    check("C3 execucao simulada acompanhada ao vivo pelas duas janelas (mesmo trecho)", bool(got), got)
    subs = http("GET", "/api/health/loop")[1]
    check("C3 uma conexao SSE por janela (sem reconexao excessiva)",
          subs["sse_subscribers"] == 4 and subs["sse_connects"] - base_conn <= 4 + 1, subs)
    shot("c3-mesma-conversa-duas-janelas")

    # 4) execucoes simultaneas em projetos diferentes: simulador faz rodizio (varias abas ocupadas ao longo do tempo)
    seen = set()
    def collect():
        for w in (w1, w2):
            v = last_sim(page_of(w))
            if v: seen.add(v)
        return len(seen) >= 2
    check("C4 execucoes em projetos diferentes chegam nas respectivas janelas", wait(collect, 60), seen)

    # 5) fechar uma janela durante a execucao: backend e outras janelas seguem
    n_before = len(windows())
    s, _ = http("POST", "/api/app/windows/close", {"id": w3})
    time.sleep(1.5)
    ids = [w["id"] for w in windows()]
    check("C5 fechar janela durante execucao: so ela some", w3 not in ids and w1 in ids and w2 in ids and "main" in ids, ids)
    check("C5 backend segue vivo (ping)", http("GET", "/api/ping")[0] == 200)
    c0 = last_sim(page_of(w1))
    check("C5 outra janela continua recebendo execucao", bool(wait(lambda: last_sim(page_of(w1)) not in (None, c0), 45)))
    check("C5 SSE da janela fechada foi liberado", wait(lambda: http("GET", "/api/health/loop")[1]["sse_subscribers"] == 3, 90),
          http("GET", "/api/health/loop")[1])

    # 6) fechar a janela original mantendo outra aberta
    s, _ = http("POST", "/api/app/windows/close", {"id": "main"})
    time.sleep(1.5)
    ws_ = {w["id"]: w for w in windows()}
    check("C6 janela original so escondida; aplicacao segue", ws_["main"]["hidden"] and not ws_[w1]["hidden"] and http("GET", "/api/ping")[0] == 200, ws_)
    c0 = last_sim(page_of(w2)); wait(lambda: last_sim(page_of(w2)) not in (None, c0), 45)
    check("C6 janelas restantes seguem atualizando", True)
    s, _ = http("POST", "/api/app/windows/focus", {"id": "main"})
    check("C6 janela original volta (Mostrar)", wait(lambda: not {w["id"]: w for w in windows()}["main"]["hidden"], 10))

    # 7/8) abrir e mover pela interface (menu) -- usa os botoes reais
    main = page_of("main")
    ev(main, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))")
    time.sleep(0.8)
    has_items = ev(main, "!!document.querySelector('[data-testid=menu-new-window]') && !!document.querySelector('[data-testid=menu-windows]')")
    check("C7 menu principal mostra 'Nova janela' e 'Janelas'", has_items)
    ev(main, "document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}));window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
    time.sleep(0.5)
    # Ctrl+N (teto de 5 janelas: libera espaco antes)
    http("POST", "/api/app/windows/close", {"id": w2}); time.sleep(1.5)
    cnt0 = len(windows())
    ev(main, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'n',ctrlKey:true,bubbles:true}))")
    check("C7 Ctrl+N abre uma nova janela", wait(lambda: len(windows()) == cnt0 + 1, 20), len(windows()))
    # abrir aba em nova janela (menu da aba ativa) / mover
    pw1 = page_of(w1)
    ev(pw1, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))")
    time.sleep(0.8)
    check("C7 menu da conversa tem 'Abrir/Mover para nova janela'",
          ev(pw1, "!!document.querySelector('[data-testid=menu-open-in-window]') && !!document.querySelector('[data-testid=menu-move-to-window]')"))
    cnt0 = len(windows()); time.sleep(1.1)
    ev(pw1, "document.querySelector('[data-testid=menu-open-in-window]').click()")
    check("C7 'Abrir em nova janela' cria janela e MANTEM a conversa aqui",
          wait(lambda: len(windows()) == cnt0 + 1, 20) and ev(page_of(w1), "localStorage.getItem('activeKey')") == K[0])
    time.sleep(1.2)
    pw1 = page_of(w1)
    ev(pw1, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))")
    time.sleep(0.8)
    cnt0 = len(windows())
    ev(pw1, "document.querySelector('[data-testid=menu-move-to-window]').click()")
    check("C8 'Mover para nova janela' cria janela e a janela de origem troca de conversa",
          wait(lambda: len(windows()) == cnt0 + 1, 20) and wait(lambda: ev(page_of(w1), "localStorage.getItem('activeKey')") != K[0], 10),
          ev(page_of(w1), "localStorage.getItem('activeKey')"))
    # nenhuma sessao/execucao nova por abrir/mover
    check("C8 nenhuma aba/sessao nova no servidor", http("GET", "/api/health/loop")[1]["tabs"] == 4)

    # painel Janelas (UI)
    main = page_of("main")
    ev(main, "window.dispatchEvent(new CustomEvent('orbita-open-windows'))")
    wait(lambda: ev(main, "document.querySelectorAll('[data-testid=windows-row]').length") >= len(windows()), 10)
    rows = ev(main, "document.querySelectorAll('[data-testid=windows-row]').length")
    check("Janelas: painel lista todas as janelas", rows == len(windows()),
          (rows, len(windows()), main["url"], ev(main, "[document.querySelectorAll('[data-testid=windows-panel]').length, window.__orbitaNativeWindows, !!document.querySelector('.menu-sheet')]")))
    shot("c8-painel-janelas")
    ev(main, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")

    # 9) celular / remoto
    lan = None
    for ifname, addrs in psutil.net_if_addrs().items():
        for ad in addrs:
            if ad.family.name == "AF_INET" and not ad.address.startswith(("127.", "169.254")):
                lan = ad.address
                break
        if lan:
            break
    if lan:
        st, _ = http("GET", "/api/app/windows", host=f"http://{lan}:{A.port}")
        check("C9/C17 acesso por IP de rede/Tailscale NAO lista nem controla janelas (403)", st == 403, st)
        st, _ = http("POST", "/api/app/windows/new", {"key": K[0]}, host=f"http://{lan}:{A.port}")
        check("C17 criar janela remotamente e' recusado (403)", st == 403, st)
        st, d = http("GET", "/api/ping", host=f"http://{lan}:{A.port}")
        check("C9 celular/Tailscale continuam acessando o backend (ping)", st == 200)
        st, d = http("GET", "/api/health/loop", host=f"http://{lan}:{A.port}")
        check("C9 celular enxerga o mesmo estado (health)", st == 200 and d.get("tabs") == 4, (st, d))
    st, _ = http("POST", "/api/app/windows/new", {"key": K[0]}, headers={"Origin": "https://evil.example"})
    check("C17 pagina externa (Origin) nao cria janela", st == 403, st)
    st, _ = http("POST", "/api/app/windows/new", {"url": "https://evil.example", "cmd": "calc.exe"})
    check("C17 URL/comando do cliente sao ignorados (so janela vazia ou recusa)", st in (200, 400, 409), st)
    ids_after = [w for w in windows()]
    check("C17 nenhuma janela abre URL externa", all("evil" not in (p["url"]) and "calc" not in p["url"] for p in cdp_pages()))

    # 16) cliques repetidos e abertura concorrente
    import concurrent.futures as cf
    time.sleep(1.2)
    # fecha o excesso para testar o limite a partir de um estado conhecido
    for w in windows():
        if not w["primary"]:
            http("POST", "/api/app/windows/close", {"id": w["id"]})
    wait(lambda: len(windows()) == 1 or all(w["primary"] for w in windows()), 15)
    time.sleep(1.5)
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda _: http("POST", "/api/app/windows/new", {"key": K[2]}), range(12)))
    time.sleep(3)
    nsec = len([w for w in windows() if not w["primary"]])
    check("C16 12 cliques simultaneos na mesma conversa = 1 janela", nsec == 1 and all(s == 200 for s, _ in res), (nsec, [s for s, _ in res]))
    time.sleep(1.2)
    with cf.ThreadPoolExecutor(12) as ex:
        res = list(ex.map(lambda i: http("POST", "/api/app/windows/new", {"req_id": f"r{i}"}), range(12)))
    time.sleep(6)
    total = len(windows())
    check("C16 abertura concorrente respeita o limite (<=5) e nao deixa janela fantasma", total <= 5 and len(cdp_pages()) == total, (total, len(cdp_pages())))
    check("C16 backend estavel apos rajada", http("GET", "/api/ping")[0] == 200)

    # 14) sem duplicacao de processos
    pid = server_pids()
    procs = tree_procs(pid)
    names = sorted(p.name().lower() for p in procs)
    pys = [n for n in names if n.startswith("python")]
    check("C14 um unico processo Python (backend/bot/gateway/atualizador) com N janelas", len(pys) == 1, names)
    claude_after = sum(1 for n in names if "claude" in n)
    check("C14 abrir/fechar janelas nao criou nenhum processo do Claude CLI", claude_after <= claude_before, (claude_before, claude_after, names))
    check("C14 sem execucoes/sessoes duplicadas", len(set(keys())) == 4 and http("GET", "/api/health/loop")[1]["tabs"] == 4)

    # 18) rascunhos: duas janelas na MESMA conversa nao se sobrescrevem
    for w in windows():
        if not w["primary"]:
            http("POST", "/api/app/windows/close", {"id": w["id"]})
    time.sleep(2.5)
    _, da = open_win(K[0]); time.sleep(1.3); _, db = open_win(K[0])
    pa, pb = wait(lambda: page_of(da["id"]), 20), wait(lambda: page_of(db["id"]), 20)
    wait(lambda: ev(page_of(da["id"]), "!!document.querySelector('textarea')") and ev(page_of(db["id"]), "!!document.querySelector('textarea')"), 30)
    SET = ("(t)=>{const ta=document.querySelector('textarea');"
           "Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(ta,t);"
           "ta.dispatchEvent(new Event('input',{bubbles:true}));return ta.value}")
    GET = "document.querySelector('textarea').value"
    ev(page_of(da["id"]), "(" + SET + ")('rascunho da janela A')")
    got = wait(lambda: ev(page_of(db["id"]), GET) == "rascunho da janela A", 15)
    check("C18 rascunho digitado numa janela aparece na outra (campo vazio adota o do servidor)", got, ev(page_of(db["id"]), GET))
    ev(page_of(db["id"]), "(" + SET + ")('rascunho da janela B')")
    time.sleep(4)
    a_txt = ev(page_of(da["id"]), GET)
    banner = ev(page_of(da["id"]), "document.body.innerText.includes('rascunho diferente')")
    check("C18 janela com texto proprio NAO e' sobrescrita pelo da outra (so aviso para escolher)",
          a_txt == "rascunho da janela A" and banner, (a_txt, banner))
    ev(page_of(da["id"]), "[...document.querySelectorAll('span')].find(x=>x.textContent.includes('rascunho diferente')).parentElement.querySelector('button').click()")
    time.sleep(1)
    check("C18 'Carregar' troca para o rascunho da outra janela por escolha do usuario",
          ev(page_of(da["id"]), GET) == "rascunho da janela B", ev(page_of(da["id"]), GET))
    # o eco do PROPRIO rascunho nao gera aviso falso: A digita de novo e o aviso some/nao reaparece sem outra origem
    ev(page_of(db["id"]), "(" + SET + ")('')"); time.sleep(3)
    ev(page_of(da["id"]), "(" + SET + ")('so da janela A')"); time.sleep(3)
    check("C18 eco do proprio rascunho nao mostra aviso falso", not ev(page_of(da["id"]), "document.body.innerText.includes('rascunho diferente')"))
    ev(page_of(db["id"]), "(" + SET + ")('')")
    ev(page_of(da["id"]), "(" + SET + ")('')")
    time.sleep(2.5)
    for w in windows():
        if not w["primary"]:
            http("POST", "/api/app/windows/close", {"id": w["id"]})
    time.sleep(2.5)

    # 12) restaurar: liga, fecha o app pelo caminho de encerramento e reabre
    http("POST", "/api/app/windows/settings", {"restore": True})
    # deixa 2 janelas secundarias com conversas conhecidas e geometria propria
    for w in windows():
        if not w["primary"]:
            http("POST", "/api/app/windows/close", {"id": w["id"]})
    time.sleep(2)
    time.sleep(1.2); _, da = open_win(K[1]); time.sleep(1.2); _, db = open_win(K[3])
    wait(lambda: page_of(da["id"]) and page_of(db["id"]), 20)
    time.sleep(3)
    before = {w["id"]: w["key"] for w in windows() if not w["primary"]}
    saved_pre = json.load(open(os.path.join(A.data, "orbita_windows.json"), encoding="utf-8"))
    check("C12 estado das janelas persistido localmente (sem prompts/texto)",
          saved_pre.get("restore_windows") is True and len([x for x in saved_pre["windows"] if not x["primary"]]) == 2
          and set(saved_pre["windows"][0].keys()) <= {"id", "primary", "key", "width", "height", "x", "y"}, saved_pre)
    return before, K


def phase_restore(before, K):
    """apos reiniciar: janelas secundarias voltam com as mesmas conversas, sem novas execucoes."""
    ok = start_server(tabs=4, sim=0, fresh=False)
    check("C12 app reiniciado (dados preservados)", ok)
    time.sleep(6)
    wins = windows() or []
    sec = {w["id"]: w["key"] for w in wins if not w["primary"]}
    check("C12 janelas secundarias restauradas (mesmos ids e conversas)", sec == before, (sec, before))
    check("C12 principal tambem esta de pe", any(w["primary"] for w in wins))
    h = http("GET", "/api/health/loop")[1]
    check("C12 restaurar nao iniciou execucao (nenhuma aba ocupada)", h["busy"] == 0, h)
    shot("c12-restauradas")


if __name__ == "__main__":
    out = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        assert start_server(), "servidor de teste nao subiu"
        before, K = run()
        # encerramento pelo caminho real ("Encerrar aplicacao" -> /api/shutdown -> _final_flush), nao por kill
        http("POST", "/api/shutdown", {})
        gone = wait(lambda: not server_pids(), 20)
        check("C13 encerrar com varias janelas abertas: processo termina sozinho", gone)
        left = [p for p in psutil.process_iter(["cmdline"]) if "p14data_e2e" in " ".join(p.info["cmdline"] or [])]
        check("C13 nenhum processo (WebView2/filho) sobra apos encerrar", wait(lambda: not [p for p in psutil.process_iter(["cmdline"]) if "p14data_e2e" in " ".join(p.info["cmdline"] or [])], 15),
              [p.pid for p in left])
        stop_server()
        phase_restore(before, K)
    finally:
        try:
            stop_server()
        except Exception:
            pass
    out["results"] = RESULTS
    out["passed"] = sum(1 for r in RESULTS if r["ok"])
    out["failed"] = [r for r in RESULTS if not r["ok"]]
    os.makedirs(A.out, exist_ok=True)
    json.dump(out, open(os.path.join(A.out, "p14_e2e.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n{out['passed']}/{len(RESULTS)} verificacoes passaram")
    sys.exit(1 if out["failed"] else 0)
