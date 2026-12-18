"""P10.1.11 - SOAK (derivado do P10.1.10) com agentes de ACESSO A ARQUIVOS (leitura automática e pedida pelo modelo, bloqueios, configuração de pastas, auditoria) concorrentes ao restante.

P10.1.10 - SOAK (derivado do P10.1.7) com memória/prompts AUTOMÁTICOS concorrentes e invariantes novos (códigos únicos, sem duplicata, banco íntegro).

P10.1.7 - SOAK do Órbita Brain: ANEXOS + vários Brains + instruções + execução de prompts em abas SIMULADAS, CLI falso, nenhuma IA real.

(Derivado do soak do P10.1.6; acrescenta agentes de cadastro/Brains, instruções (local e na base, com conflito), execução de prompts com duplo clique/nova tentativa/cancelamento e relatório ao Brain, tudo concorrente.)

(Derivado do soak do P10.1.1: mantém os agentes de conversa e acrescenta agentes de anexos: upload íntegro, inválido, cancelado/interrompido,
reuso de anexo antigo, envio só com anexo, remoção de pendente, backup criptografado v2 com anexos e verificação de integridade.)

  python scripts/p1017_soak.py --minutes 60 --port 18816 --out C:\\tmp\\soak1017 [--agents 8]

Sobe scripts/p1017_server.py e roda `agents` agentes simulados em paralelo sobre 3 projetos + conversa global:
envios normais e lentos, duplicados (mesmo client_msg_id), cancelamentos, falhas (limite de uso/queda), compactação,
perda de sessão (apaga o arquivo da sessão falsa), checkpoints, edição externa da base, backup criptografado e janelas
SSE que conectam/reconectam. Mede CPU, memória, threads, handles, subprocessos, latência do backend e atraso do event loop.
Ao fim verifica invariantes: nenhuma execução presa, nenhuma mensagem 'streaming', nenhuma mensagem do usuário duplicada.
Só números na saída (sem conteúdo de conversa).
"""
import argparse
import http.client
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import uuid

TOKEN = "soak-1017-descartavel"
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def pct(a, q):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * q))] if a else 0.0


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
        t0 = time.perf_counter()
        st, data = None, b""
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
            c.request(method, f"{path}{'&' if '?' in path else '?'}t={TOKEN}", json.dumps(body) if body is not None else None,
                      {"Content-Type": "application/json"})
            r = c.getresponse()
            data, st = r.read(), r.status
            c.close()
        except Exception as e:  # noqa: BLE001
            st = "ERR:" + type(e).__name__
        return time.perf_counter() - t0, st, data

    def j(self, method, path, body=None, timeout=60):
        dt, st, data = self.req(method, path, body, timeout)
        try:
            return dt, st, json.loads(data)
        except Exception:  # noqa: BLE001
            return dt, st, {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--port", type=int, default=18816)
    ap.add_argument("--out", required=True)
    ap.add_argument("--agents", type=int, default=8)
    a = ap.parse_args()
    import psutil
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(a.out, exist_ok=True)
    data = tempfile.mkdtemp(prefix="soak1017d_")
    env = dict(os.environ, CLAUDE_WEB_TOKEN=TOKEN, PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([os.environ.get("SOAK_SERVER_PYTHON", sys.executable), os.path.join(repo, "scripts", "p1017_server.py"), "--port", str(a.port), "--data", data],
                           env=env, stdout=open(os.path.join(data, "server.log"), "w"), stderr=subprocess.STDOUT, **NOWIN)
    cl = Client(a.port)
    for _ in range(120):
        if cl.req("GET", "/api/ping", timeout=2)[1] == 200:
            break
        time.sleep(0.5)
    else:
        print("servidor não subiu")
        return 2
    proc = psutil.Process(srv.pid)
    for c in psutil.net_connections(kind="inet"):
        if c.laddr and c.laddr.port == a.port and c.status == "LISTEN" and c.pid:
            proc = psutil.Process(c.pid)
            break
    # base de conhecimento + conversas
    kbdir = os.path.join(data, "adapt-brain")
    _, st, r = cl.j("POST", "/api/obrain/bases", {"path": kbdir, "name": "Soak KB", "scope": "personal", "init": True})
    bid = r["base"]["id"]
    # P10.1.4: repositório Git + remoto bare local para o agente de sincronização (primeiro push, receber, enviar)
    bare = os.path.join(data, "remote.git")
    subprocess.run(["git", "init", "--bare", "-b", "main", bare], capture_output=True, **NOWIN)
    cl.j("POST", "/api/obrain/git/init", {"base": bid, "confirm": True}, timeout=60)
    subprocess.run(["git", "remote", "add", "origin", bare], cwd=kbdir, capture_output=True, **NOWIN)
    NAMES = ("Charlote", "MAIA", "Lowtax", "Ginasio", "Zeta", "Omega", "Delta")
    projs = [os.path.join(data.rstrip("\\/") + "_proj", n) for n in NAMES]
    for p, pid in zip(projs[:4], ("charlote", "maia", "lowtax", "ginasio")):          # os demais ficam sem base (instruções locais)
        cl.j("POST", "/api/obrain/associate", {"project_path": p, "base_id": bid, "project_id": pid, "title": pid})
    convs = []
    for p in projs + ["global"]:
        _, _, r = cl.j("GET", "/api/obrain/conversation?project=" + p.replace("\\", "%5C").replace(":", "%3A"))
        convs.append(r["conversation"]["id"])
    fake_sessions = os.path.join(data, "fakehome", "sessions")
    t_start, t_end = time.time(), time.time() + a.minutes * 60
    stop = threading.Event()
    lock = threading.Lock()
    lat = {"send": [], "run": [], "ping": [], "health": [], "turn": [], "checkpoint": [], "sync": [], "upload": [], "attsend": []}
    cnt = {"req": 0, "bad": 0, "sent": 0, "dups": 0, "cancels": 0, "losses": 0, "checkpoints": 0, "sse_events": 0, "sse_reconnects": 0,
           "backups": 0, "ext_edits": 0, "stuck": 0, "uploads": 0, "uploads_rejected_expected": 0, "uploads_cut": 0, "att_sends": 0,
           "att_reuse": 0, "att_only": 0, "att_deleted": 0, "att_msg_mismatch": 0, "bytes_up": 0}
    sent_ids = {c: set() for c in convs}

    from collections import Counter
    fivexx = Counter()                                  # (rota, status, code) das respostas >= 500 / erros de transporte

    def rec(name, dt, st, code=""):
        with lock:
            lat[name].append((time.time() - t_start, dt))
            cnt["req"] += 1
            if not (isinstance(st, int) and st < 500):
                cnt["bad"] += 1
                fivexx[(name, str(st), code or "")] += 1

    def wait_idle(cid, limit=90):
        t0 = time.time()
        while time.time() - t0 < limit and not stop.is_set():
            dt, st, r = cl.j("GET", "/api/obrain/run?conv=" + cid)
            rec("run", dt, st)
            if not r.get("run"):
                return True
            time.sleep(0.4)
        return False

    def agent(i):
        rnd = random.Random(i * 7919)
        cid = convs[i % len(convs)]
        n = 0
        while not stop.is_set():
            n += 1
            roll = rnd.random()
            cm = "soak%d-%d-%s" % (i, n, uuid.uuid4().hex[:6])
            text = "msg %d do agente %d. meu codinome é A%d" % (n, i, i)
            if roll < 0.12:
                text += " [[SLOW 12]]"
            elif roll < 0.16:
                text += " [[CRASH]]"
            elif roll < 0.20:
                text += " [[LIMIT]]"
            elif roll < 0.24:
                text += " [[COMPACT]]"
            elif roll < 0.40:
                text += " [[AUTO %d]]" % rnd.randrange(0, 25)        # P10.1.10: registro automático (muitas repetições entre agentes)
            t0 = time.perf_counter()
            dt, st, r = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm})
            rec("send", dt, st, r.get("code", ""))
            if st == 409 or r.get("code") == "busy":
                time.sleep(rnd.uniform(1, 3))                     # outra janela/agente está executando nesta conversa
                continue
            if r.get("ok"):
                with lock:
                    cnt["sent"] += 1
                    sent_ids[cid].add(cm)
                if rnd.random() < 0.15:                           # reconexão/duplo clique: mesmo envio repetido
                    _, _, r2 = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm})
                    with lock:
                        cnt["dups"] += 1
                    if not r2.get("duplicate"):
                        with lock:
                            cnt["bad"] += 1
                if "[[SLOW" in text and rnd.random() < 0.4:
                    time.sleep(1.2)
                    cl.j("POST", "/api/obrain/cancel", {"conv_id": cid})
                    with lock:
                        cnt["cancels"] += 1
                if not wait_idle(cid) and not stop.is_set():
                    with lock:
                        cnt["stuck"] += 1
                else:
                    with lock:
                        lat["turn"].append((time.time() - t_start, time.perf_counter() - t0))
            if rnd.random() < 0.05 and os.path.isdir(fake_sessions):   # sessão do provedor some (troca de PC/limpeza)
                for f in os.listdir(fake_sessions)[:2]:
                    try:
                        os.unlink(os.path.join(fake_sessions, f))
                        with lock:
                            cnt["losses"] += 1
                    except OSError:
                        pass
            if rnd.random() < 0.04:
                dt, st, rr = cl.j("POST", "/api/obrain/checkpoints", {"conv_id": cid}, timeout=120)
                rec("checkpoint", dt, st, rr.get("code", ""))
                with lock:
                    cnt["checkpoints"] += 1
            time.sleep(rnd.uniform(0.3, 2.5))

    def chores():
        k = 0
        while not stop.is_set():
            k += 1
            try:                                                  # edição externa da base (Obsidian) com o app aberto
                with open(os.path.join(kbdir, "global", "CONTEXT.md"), "a", encoding="utf-8") as f:
                    f.write("\nnota externa %d\n" % k)
                with lock:
                    cnt["ext_edits"] += 1
                cl.j("GET", "/api/obrain/context?project=global&q=nota")
                if k % 20 == 0:
                    cl.j("POST", "/api/obrain/backups/encrypted", {"password": "soak-senha-123"}, timeout=120)
                    with lock:
                        cnt["backups"] += 1
            except OSError:
                pass
            stop.wait(15)

    def syncer():
        k = 0
        while not stop.is_set():
            k += 1
            try:
                with open(os.path.join(kbdir, "global", "SYNC-%d.md" % (k % 40)), "a", encoding="utf-8") as f:
                    f.write("# sync %d\n" % k)
                dt, st, r = cl.j("GET", "/api/obrain/sync/plan?base=%s&fetch=0" % bid)
                rec("sync", dt, st, r.get("code", ""))
                dt, st, r = cl.j("POST", "/api/obrain/sync/run", {"base": bid, "confirm": True, "push": True}, timeout=180)
                rec("sync", dt, st, r.get("code", ""))
                if (not isinstance(st, int)) or st >= 400 or (st == 200 and r.get("ok") is False):
                    with lock:
                        cnt["bad"] += 1                               # sync inesperadamente falhou/conflitou
                with lock:
                    cnt["syncs"] = cnt.get("syncs", 0) + 1
            except OSError:
                pass
            stop.wait(8)


    # ── P10.1.6: agentes de anexos ──
    import io
    import socket
    import zipfile
    from PIL import Image

    def mk_png(seed):
        b = io.BytesIO()
        Image.new("RGB", (160 + seed % 80, 120), (seed * 37 % 255, seed * 91 % 255, seed * 13 % 255)).save(b, "PNG")
        return b.getvalue()

    def mk_pdf(seed):
        body = ("BT /F1 12 Tf 72 720 Td (Documento sintetico %d) Tj ET" % seed).encode()
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
                b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        out = b"%PDF-1.4\n"
        for i, o in enumerate(objs, 1):
            out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
        return out + b"trailer << /Root 1 0 R /Size 6 >>\n%%EOF\n"

    def mk_docx(seed):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="x"/>')
            z.writestr("word/document.xml", '<w:document xmlns:w="u"><w:body><w:p><w:r><w:t>Contrato %d prazo %d meses</w:t></w:r></w:p></w:body></w:document>' % (seed, seed % 24))
        return b.getvalue()

    def mk_text(seed, kb):
        return (("# Relatorio %d\n" % seed) + ("linha de log do servidor numero %d com dados sinteticos\n" % seed) * (kb * 17)).encode()

    def make_file(rnd, seed):
        k = rnd.random()
        if k < 0.25:
            return "print%d.png" % seed, mk_png(seed)
        if k < 0.40:
            return "doc%d.pdf" % seed, mk_pdf(seed)
        if k < 0.55:
            return "rel%d.md" % seed, mk_text(seed, rnd.choice([2, 20, 200]))
        if k < 0.65:
            return "contrato%d.docx" % seed, mk_docx(seed)
        if k < 0.75:
            return "dados%d.csv" % seed, ("a,b,c\n" + "1,2,3\n" * rnd.choice([10, 5000])).encode()
        if k < 0.82:
            return "grande%d.log" % seed, mk_text(seed, 3000)                # ~3 MB (streaming)
        if k < 0.90:
            return "falso%d.png" % seed, b"isto nao e uma imagem"           # esperado: 415
        if k < 0.95:
            return "mal%d.exe" % seed, b"MZ\x90\x00"                         # esperado: 415
        return "vazio%d.txt" % seed, b""                                     # esperado: 400

    def upload(cid, name, data, mime=""):
        t0 = time.perf_counter()
        st, body = None, {}
        try:
            c = http.client.HTTPConnection("127.0.0.1", a.port, timeout=120)
            c.request("POST", "/api/obrain/attachments/upload?conv=%s&name=%s&t=%s" % (cid, urllib.parse.quote(name), TOKEN), data,
                      {"Content-Type": "application/octet-stream", "X-File-Type": mime})
            r = c.getresponse()
            st, raw = r.status, r.read()
            c.close()
            body = json.loads(raw or b"{}")
        except Exception as e:  # noqa: BLE001
            st = "ERR:" + type(e).__name__
        dt = time.perf_counter() - t0
        with lock:
            lat["upload"].append((time.time() - t_start, dt))
            cnt["req"] += 1
            cnt["bytes_up"] += len(data)
        return st, body

    def cut_upload(cid, name, size):
        """Cliente que cai no meio do envio (Content-Length declarado, corpo incompleto, socket fechado)."""
        try:
            s = socket.create_connection(("127.0.0.1", a.port), timeout=10)
            head = ("POST /api/obrain/attachments/upload?conv=%s&name=%s&t=%s HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/octet-stream\r\n"
                    "Content-Length: %d\r\n\r\n" % (cid, urllib.parse.quote(name), TOKEN, size)).encode()
            s.sendall(head + b"x" * (size // 3))
            time.sleep(0.2)
            s.close()
            with lock:
                cnt["uploads_cut"] += 1
        except OSError:
            pass

    def attach_agent(i):
        rnd = random.Random(1000 + i)
        n = 0
        mine = []                                                     # anexos já enviados por este agente (para reuso)
        while not stop.is_set():
            n += 1
            seed = i * 100000 + n
            cid = convs[(i + n) % len(convs)]
            ids = []
            for _ in range(rnd.choice([1, 1, 2, 3])):
                if rnd.random() < 0.08:
                    cut_upload(cid, "cortado%d.log" % seed, 4_000_000)
                    continue
                name, data = make_file(rnd, seed + len(ids))
                st, r = upload(cid, name, data)
                with lock:
                    cnt["uploads"] += 1
                if st == 200 and r.get("ok"):
                    ids.append(r["attachment"]["id"])
                elif st in (400, 413, 415):
                    with lock:
                        cnt["uploads_rejected_expected"] += 1
                else:
                    with lock:
                        cnt["bad"] += 1
                        fivexx[("upload", str(st), (r or {}).get("code", ""))] += 1
            reuse = []
            if mine and rnd.random() < 0.35:
                reuse = [rnd.choice(mine)]
            if not ids and not reuse:
                time.sleep(rnd.uniform(0.3, 1.5))
                continue
            if ids and rnd.random() < 0.12:                           # remove um pendente antes de enviar
                dt, st, r = cl.j("POST", "/api/obrain/attachments/delete", {"conv_id": cid, "id": ids.pop()})
                rec("attsend", dt, st, r.get("code", ""))
                with lock:
                    cnt["att_deleted"] += 1
            text = "" if rnd.random() < 0.2 else "analise os anexos %d" % seed
            cm = "att%d-%d-%s" % (i, n, uuid.uuid4().hex[:6])
            dt, st, r = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm, "attachment_ids": ids,
                                                         "reuse_attachment_ids": reuse})
            rec("attsend", dt, st, r.get("code", ""))
            if st == 409 or r.get("code") == "busy" or not r.get("ok"):
                for x in ids:                                          # conversa ocupada: remove o que ficou pendente (sem lixo)
                    cl.j("POST", "/api/obrain/attachments/delete", {"conv_id": cid, "id": x})
                if r.get("code") == "empty":
                    continue
                time.sleep(rnd.uniform(1, 3))
                continue
            with lock:
                cnt["att_sends"] += 1
                cnt["att_reuse"] += 1 if reuse else 0
                cnt["att_only"] += 1 if not text else 0
            um = r.get("user_message") or {}
            got = [x["id"] for x in um.get("attachments", [])]
            if len(got) != len(ids) + len(reuse):
                with lock:
                    cnt["att_msg_mismatch"] += 1
            mine.extend(ids[:2])
            mine[:] = mine[-20:]
            wait_idle(cid)
            time.sleep(rnd.uniform(0.3, 2.0))


    def q(p):
        return urllib.parse.quote(p, safe="")

    sent_file = os.path.join(data, "sent.jsonl")
    ex_cnt = {"exec_runs": 0, "exec_dups": 0, "exec_new_attempts": 0, "exec_cancel": 0, "exec_reports": 0, "exec_open_retries": 0, "instr_saves": 0,
              "instr_conflicts": 0, "cfg_polls": 0, "cfg_bad_dups": 0}
    cnt.update(ex_cnt)

    open_tabs = []

    def exec_agent(i):
        rnd = random.Random(i * 104729)
        n = 0
        while not stop.is_set():
            n += 1
            proj = projs[(i + n) % len(projs)]
            code_ = None
            dt, st, r = cl.j("POST", "/api/obrain/prompts", {"project": proj, "objective": "Soak %d.%d" % (i, n), "body": "Passo 1\n    indentado\n" + "x" * rnd.choice([50, 3000, 40000])})
            rec("send", dt, st, r.get("code", ""))
            if not r.get("ok"):
                time.sleep(2)
                continue
            code_ = r["prompt"]["code"]
            for attempt in range(2 if rnd.random() < 0.15 else 1):
                dt, st, ex = cl.j("POST", "/api/obrain/prompts/exec", {"project": proj, "code": code_, "force_new": attempt > 0})
                rec("send", dt, st, ex.get("code", ""))
                if not ex.get("ok"):
                    with lock:
                        cnt["bad"] += 1
                    break
                run = ex["run"]
                if attempt > 0:
                    with lock:
                        cnt["exec_new_attempts"] += 1
                if rnd.random() < 0.3:                                 # clique duplo / reconexão: NÃO pode criar outra execução
                    _, _, ex2 = cl.j("POST", "/api/obrain/prompts/exec", {"project": proj, "code": code_})
                    with lock:
                        cnt["exec_dups"] += 1
                    if not (ex2.get("run") or {}).get("existing") or ex2["run"]["id"] != run["id"]:
                        with lock:
                            cnt["bad"] += 1
                if rnd.random() < 0.1:                                 # usuário cancela antes de abrir a aba
                    cl.j("POST", "/api/obrain/prompts/exec/fail", {"run_id": run["id"], "state": "cancelled"})
                    with lock:
                        cnt["exec_cancel"] += 1
                    continue
                dt, st, op = cl.j("POST", "/api/open", {"path": ex["path"], "label": code_, "request_id": run["id"]})
                rec("send", dt, st, "")
                key = op.get("key")
                if not key:
                    cl.j("POST", "/api/obrain/prompts/exec/fail", {"run_id": run["id"], "state": "failed", "error": "open"})
                    continue
                ok = {}
                for _ in range(20):
                    _, st, ok = cl.j("POST", "/api/obrain/prompts/exec/opened", {"run_id": run["id"], "tab_key": key})
                    if ok.get("ok"):
                        break
                    with lock:
                        cnt["exec_open_retries"] += 1
                    time.sleep(0.3)
                if not ok.get("ok"):
                    with lock:
                        cnt["bad"] += 1
                    continue
                for _ in range(20):
                    _, st, sd = cl.j("POST", "/api/send", {"key": key, "text": run["text"], "msg_id": run["id"]})
                    if sd.get("ok"):
                        break
                    time.sleep(0.4)
                if sd.get("ok"):
                    open_tabs.append(key)
                    while len(open_tabs) > 5:                          # uso realista: poucas abas abertas (fechar não apaga nada)
                        cl.j("POST", "/api/close", {"key": open_tabs.pop(0)})
                    cl.j("POST", "/api/obrain/prompts/exec/sent", {"run_id": run["id"], "msg_id": run["id"]})
                    with lock:
                        cnt["exec_runs"] += 1
                    if rnd.random() < 0.4:
                        dt, st, rp = cl.j("POST", "/api/obrain/prompts/exec/report", {"run_id": run["id"], "report": "Relatório sintético %d.%d\nOK" % (i, n)}, timeout=60)
                        rec("send", dt, st, rp.get("code", ""))
                        with lock:
                            cnt["exec_reports"] += 1
                else:
                    with lock:
                        cnt["bad"] += 1
            time.sleep(rnd.uniform(6, 14))

    def instr_agent(i):
        rnd = random.Random(i * 31337)
        shas = {}
        n = 0
        while not stop.is_set():
            n += 1
            proj = rnd.choice(projs + ["global"])
            scope = "global" if proj == "global" else rnd.choice(["global", "project"])
            dt, st, g = cl.j("GET", "/api/obrain/instr?project=%s&scope=%s" % (q(proj), scope))
            rec("health", dt, st, g.get("code", ""))
            if g.get("ok"):
                sha = g["sha"]
                if rnd.random() < 0.15:
                    sha = "0" * 64                                       # editor com versão velha → conflito esperado (base) / ignorado (local)
                dt, st, sv = cl.j("POST", "/api/obrain/instr", {"project": proj, "scope": scope, "text": "Regra %d.%d\n" % (i, n) + "y" * rnd.choice([10, 2000]), "sha": sha})
                if st == 409:
                    with lock:
                        cnt["instr_conflicts"] += 1
                elif st == 200:
                    with lock:
                        cnt["instr_saves"] += 1
                else:
                    rec("health", dt, st, sv.get("code", ""))
            dt, st, _e = cl.j("GET", "/api/obrain/instr/effective?project=" + q(proj))
            rec("health", dt, st)
            time.sleep(rnd.uniform(1, 4))

    wrong_samples = []
    SECRET = "SEGREDO-SOAK-" + uuid.uuid4().hex[:10]

    def access_agent(i):
        """P10.1.11: leitura de arquivos autorizados, bloqueios (.env, traversal) e churn de configuração, concorrentes às conversas."""
        rnd = random.Random(i * 131 + 7)
        k = 4 + (i % 3)
        proj, cid = projs[k], convs[k]
        os.makedirs(os.path.join(proj, "docs"), exist_ok=True)
        open(os.path.join(proj, ".env"), "w", encoding="utf-8").write("DB_PASSWORD=" + SECRET + "\n")
        for n in range(8):
            open(os.path.join(proj, "docs", "doc%d_%d.md" % (i, n)), "w", encoding="utf-8").write("# Doc %d\nMARCA-%d-%d texto sintético\n" % (n, i, n))
        n_ = 0
        while not stop.is_set():
            n_ += 1
            roll = rnd.random()
            n = rnd.randrange(8)
            path = "docs/doc%d_%d.md" % (i, n)
            kind = "read"
            if roll < 0.25:
                kind, spec = "secret", [{"op": "read", "path": ".env"}]
            elif roll < 0.40:
                kind, spec = "traversal", [{"op": "read", "path": "../../../etc/passwd"}, {"op": "read", "path": "..\\..\\x.txt"}]
            elif roll < 0.55:
                kind, spec = "find", [{"op": "find", "query": "doc%d_%d" % (i, n)}]
            else:
                spec = [{"op": "read", "path": path}]
            text = "confira [[CONSULTA %s]]" % json.dumps(spec)
            if roll > 0.9:
                kind, text = "auto", "veja o arquivo %s do relatório" % path
            cm = "acc%d-%d-%s" % (i, n_, uuid.uuid4().hex[:6])
            dt, st, r = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm})
            rec("send", dt, st, r.get("code", ""))
            if r.get("ok"):
                with lock:
                    cnt["access_sent"] = cnt.get("access_sent", 0) + 1
                if not wait_idle(cid) and not stop.is_set():
                    with lock:
                        cnt["stuck"] += 1
                else:
                    _, _, m = cl.j("GET", "/api/obrain/messages?conv=%s&limit=80" % cid)
                    amid = (r.get("assistant_message") or {}).get("id")
                    last = [x for x in (m.get("messages") or []) if x["id"] == amid]       # a resposta DESTE envio (outros agentes dividem a conversa)
                    body = last[-1]["content"] if last else ""
                    good = {"read": "LIDO diretamente" in body, "find": "ENCONTRADO" in body, "secret": body.count("BLOQUEADO") >= 1,
                            "traversal": body.count("BLOQUEADO") >= 1 or "NÃO ENCONTRADO" in body,
                            "auto": any(s_.get("type") == "file" for s_ in (last[-1].get("sources") or [])) if last else False}[kind]
                    with lock:
                        cnt["access_verified"] = cnt.get("access_verified", 0) + (1 if good else 0)
                        cnt["access_" + kind] = cnt.get("access_" + kind, 0) + 1
                        if not good and last and last[-1].get("status") == "ok":
                            cnt["access_wrong"] = cnt.get("access_wrong", 0) + 1
                            cnt["bad"] += 1
                            wrong_samples.append((kind, text[:120], body[:260]))
                        if SECRET in body:
                            cnt["access_leaks"] = cnt.get("access_leaks", 0) + 1
            r2 = rnd.random()
            if r2 < 0.15:                                    # churn de configuração concorrente (pasta extra, auditoria, estado)
                ev = os.path.join(os.path.dirname(proj), "evid_%d" % i)
                os.makedirs(ev, exist_ok=True)
                dt, st, rr = cl.j("POST", "/api/obrain/access/roots/add", {"path": ev, "label": "Ev%d" % i})
                rec("health", dt, st)
                if rr.get("ok"):
                    dt, st, _x = cl.j("POST", "/api/obrain/access/roots/remove", {"id": rr["root"]["id"]})
                    rec("health", dt, st)
            elif r2 < 0.30:
                dt, st, _x = cl.j("GET", "/api/obrain/access?project=" + q(proj))
                rec("health", dt, st)
                dt, st, _x = cl.j("GET", "/api/obrain/access/audit?limit=50")
                rec("health", dt, st)
            time.sleep(rnd.uniform(0.3, 2.0))

    def brains_agent(i):
        """Imita a barra lateral: consulta periódica do cadastro; confere que não há Brains duplicados e que os de histórico continuam."""
        rnd = random.Random(i)
        while not stop.is_set():
            dt, st, r = cl.j("GET", "/api/obrain/config")
            rec("health", dt, st)
            with lock:
                cnt["cfg_polls"] += 1
            keys = [p["key"] for p in (r.get("projects") or [])]
            if r.get("projects") is not None and (len(keys) != len(set(keys)) or len(keys) != len(NAMES)):
                with lock:
                    cnt["cfg_bad_dups"] += 1
                    cnt["bad"] += 1
            if rnd.random() < 0.3 and keys:
                p = rnd.choice(r["projects"])["path"]
                dt, st, _c = cl.j("GET", "/api/obrain/conversation?project=" + q(p))
                rec("health", dt, st)
            time.sleep(rnd.uniform(0.8, 3))

    def verifier():
        while not stop.is_set():
            dt, st, r = cl.j("GET", "/api/obrain/attachments/verify", timeout=120)
            rec("health", dt, st)
            if r.get("corrupt_or_missing"):
                with lock:
                    cnt["bad"] += 1
                    cnt["att_corrupt"] = cnt.get("att_corrupt", 0) + len(r["corrupt_or_missing"])
            stop.wait(60)

    def pinger():
        while not stop.is_set():
            dt, st, _ = cl.req("GET", "/api/ping")
            rec("ping", dt, st)
            stop.wait(0.5)

    def sse(mode):
        while not stop.is_set():
            try:
                c = http.client.HTTPConnection("127.0.0.1", a.port, timeout=90)
                c.request("GET", "/api/events?t=" + TOKEN)
                r = c.getresponse()
                until = time.time() + (45 if mode == "reconnect" else 3600)
                while not stop.is_set() and time.time() < until:
                    ch = r.read1(65536)
                    if not ch:
                        break
                    with lock:
                        cnt["sse_events"] += ch.count(b'"obrain"')
                c.close()
            except Exception:  # noqa: BLE001
                stop.wait(2)
            with lock:
                cnt["sse_reconnects"] += 1

    samples = []

    def sampler():
        while not stop.is_set():
            try:
                kids = proc.children(recursive=True)
                s = {"t": round(time.time() - t_start), "rss_mb": round(proc.memory_info().rss / 1e6, 1), "threads": proc.num_threads(),
                     "handles": proc.num_handles() if hasattr(proc, "num_handles") else proc.num_fds(),
                     "cpu": proc.cpu_percent(interval=None), "children": len(kids)}
                dt, st, h = cl.j("GET", "/api/health/loop", timeout=10)
                rec("health", dt, st)
                lp = h.get("loop") or {}
                s["loop_p95_ms"], s["loop_max_ms"], s["stalls"] = lp.get("p95_ms"), lp.get("max_recent_ms"), lp.get("stalls")
                samples.append(s)
                with open(os.path.join(a.out, "samples.jsonl"), "a") as f:
                    f.write(json.dumps(s) + "\n")
            except Exception as e:  # noqa: BLE001
                samples.append({"err": str(e)})
            stop.wait(30)

    proc.cpu_percent(interval=None)
    ths = [threading.Thread(target=agent, args=(i,), daemon=True) for i in range(a.agents)]
    ths += [threading.Thread(target=attach_agent, args=(i,), daemon=True) for i in range(4)]
    ths += [threading.Thread(target=exec_agent, args=(i,), daemon=True) for i in range(2)]
    ths += [threading.Thread(target=instr_agent, args=(i,), daemon=True) for i in range(2)]
    ths += [threading.Thread(target=brains_agent, args=(i,), daemon=True) for i in range(3)]
    ths += [threading.Thread(target=access_agent, args=(i,), daemon=True) for i in range(3)]
    ths += [threading.Thread(target=f, daemon=True) for f in (chores, syncer, pinger, sampler, verifier)]
    ths += [threading.Thread(target=sse, args=(m,), daemon=True) for m in ("steady", "reconnect", "reconnect")]
    [t.start() for t in ths]
    print("soak iniciado; fim previsto em %.0f min" % a.minutes, flush=True)
    while time.time() < t_end and srv.poll() is None:
        time.sleep(5)
    stop.set()
    time.sleep(3)
    for c in convs:                                               # espera execuções em curso terminarem
        wait_idle_local = time.time() + 120
        while time.time() < wait_idle_local:
            _, _, r = cl.j("GET", "/api/obrain/run?conv=" + c)
            if not r.get("run"):
                break
            time.sleep(1)
    alive = srv.poll() is None
    final_verify = cl.j("GET", "/api/obrain/attachments/verify", timeout=300)[2]
    att_dir = os.path.join(data, "orbita_brain", "attachments")
    tmp_left = len(os.listdir(os.path.join(att_dir, "_tmp"))) if os.path.isdir(os.path.join(att_dir, "_tmp")) else 0
    n_blobs = sum(1 for _r, _d, fs in os.walk(att_dir) for f in fs if f.endswith(".dat"))
    disk_mb = round(sum(os.path.getsize(os.path.join(_r, f)) for _r, _d, fs in os.walk(att_dir) for f in fs) / 1e6, 1)
    # invariantes
    inv = {"running_left": 0, "streaming_left": 0, "dup_user_msgs": 0}
    for c in convs:
        _, _, r = cl.j("GET", "/api/obrain/run?conv=" + c)
        inv["running_left"] += 1 if r.get("run") else 0
        _, _, m = cl.j("GET", "/api/obrain/messages?conv=%s&limit=500" % c)
        msgs = m.get("messages") or []
        inv["streaming_left"] += sum(1 for x in msgs if x.get("status") == "streaming")
    runs_all = []
    for p_ in projs:
        runs_all += cl.j("GET", "/api/obrain/prompts/runs?project=" + q(p_))[2].get("runs", [])
    live = {}
    for r_ in runs_all:
        if r_["state"] in ("prepared", "opened", "sent"):
            live[(r_["project_key"], r_["code"])] = live.get((r_["project_key"], r_["code"]), 0) + 1
    sent_lines = sum(1 for _ in open(sent_file, encoding="utf-8")) if os.path.exists(sent_file) else 0
    n_sent_runs = sum(1 for r_ in runs_all if r_["state"] == "sent")
    aud = cl.j("GET", "/api/obrain/access/audit?limit=500")[2].get("items") or []
    inv["access_audit_items"] = len(aud)
    inv["access_secret_in_audit"] = sum(1 for x in aud if SECRET in json.dumps(x))
    inv["access_secret_in_messages"] = 0
    for c in convs:
        _, _, m = cl.j("GET", "/api/obrain/messages?conv=%s&limit=500" % c)
        inv["access_secret_in_messages"] += sum(1 for x in (m.get("messages") or []) if SECRET in json.dumps(x))
    inv["access_audit_blocked"] = sum(1 for x in aud if x.get("status") == "bloqueado")
    inv["audit_file_mb"] = round(os.path.getsize(os.path.join(data, "orbita_brain", "access_audit.jsonl")) / 1e6, 2) if os.path.exists(os.path.join(data, "orbita_brain", "access_audit.jsonl")) else 0
    inv["runs_total"] = len(runs_all)
    inv["runs_sent"] = n_sent_runs
    inv["tab_sends_logged"] = sent_lines
    inv["live_runs_duplicated"] = max(0, sum(1 for v in live.values() if v > 1) - cnt["exec_new_attempts"])   # só "nova tentativa" confirmada pode duplicar
    inv["sent_vs_logged_mismatch"] = abs(n_sent_runs - sent_lines)
    cfg_end = cl.j("GET", "/api/obrain/config")[2].get("projects") or []
    inv["brains_listed_at_end"] = len(cfg_end)
    import sqlite3
    dbc = sqlite3.connect("file:" + os.path.join(data, "orbita_brain", "brain.sqlite3").replace("\\", "/") + "?mode=ro", uri=True)
    inv["db_integrity"] = dbc.execute("PRAGMA integrity_check").fetchone()[0]
    inv["db_version"] = dbc.execute("PRAGMA user_version").fetchone()[0]
    inv["prompts_total"] = dbc.execute("SELECT COUNT(*) FROM prompts").fetchone()[0]
    inv["prompts_auto_dup_body"] = dbc.execute("SELECT COUNT(*) FROM (SELECT 1 FROM prompts WHERE origin='auto' GROUP BY project_key, sha HAVING COUNT(*)>1)").fetchone()[0]
    inv["prompts_auto"] = dbc.execute("SELECT COUNT(*) FROM prompts WHERE origin='auto'").fetchone()[0]
    inv["memory_total"] = dbc.execute("SELECT COUNT(*) FROM memory").fetchone()[0]
    inv["memory_dup_active"] = dbc.execute("SELECT COUNT(*) FROM (SELECT 1 FROM memory WHERE status!='rejected' AND origin='auto' GROUP BY project_key, dedup HAVING COUNT(*)>1)").fetchone()[0]
    inv["facts_from_model"] = dbc.execute("SELECT COUNT(*) FROM memory WHERE kind='fact' AND origin='auto'").fetchone()[0]
    inv["sensitive_active_without_confirmation"] = dbc.execute("SELECT COUNT(*) FROM memory WHERE origin='auto' AND status='active' AND text LIKE '%R$ 100%'").fetchone()[0]
    inv["prompt_runs_created_by_registration"] = dbc.execute("SELECT COUNT(*) FROM prompt_runs").fetchone()[0]
    dbc.close()
    dur = time.time() - t_start
    third = dur / 3
    res = {"minutes": round(dur / 60, 1), "server_alive_at_end": alive, "agents": a.agents, **cnt, "invariants": inv,
           "failure_rate": round(cnt["bad"] / max(1, cnt["req"]), 5),
           "attachments_final": {"verify_ok": final_verify.get("ok"), "corrupt_or_missing": final_verify.get("corrupt_or_missing"), "tmp_files_left": tmp_left,
                                 "blobs_on_disk": n_blobs, "disk_mb": disk_mb}}
    for name, v in lat.items():
        allv = [d for _t, d in v]
        res[name] = {"n": len(allv), "p50_ms": round(statistics.median(allv) * 1000, 1) if allv else 0,
                     "p95_ms": round(pct(allv, .95) * 1000, 1), "max_ms": round(max(allv) * 1000, 1) if allv else 0,
                     "p95_ms_per_third": [round(pct([d for t, d in v if i * third <= t < (i + 1) * third], .95) * 1000, 1) for i in range(3)]}
    ok = [s for s in samples if "rss_mb" in s]
    if len(ok) >= 4:
        q = max(1, len(ok) // 4)
        first, last = ok[1:q + 1] or ok[:q], ok[-q:]
        for fld in ("rss_mb", "threads", "handles", "children", "cpu"):
            res["resource_" + fld] = {"start_avg": round(statistics.mean(s[fld] for s in first), 1),
                                      "end_avg": round(statistics.mean(s[fld] for s in last), 1), "max": max(s[fld] for s in ok)}
    try:
        res["loop_health"] = (cl.j("GET", "/api/health/loop")[2] or {}).get("loop")
        kids_end = len(proc.children(recursive=True))
        res["children_at_end"] = kids_end
    except Exception:  # noqa: BLE001
        pass
    res["bad_breakdown"] = [{"route": k[0], "status": k[1], "code": k[2], "n": v} for k, v in fivexx.most_common()]
    # esperado: falha de motor simulada em checkpoint (502/503 com código explícito). Inesperado: 500 internal_error ou erro de transporte.
    res["unexpected_5xx"] = sum(v for k, v in fivexx.items() if not (k[1] in ("502", "503") and k[2] and k[2] != "internal_error"))
    res["access_wrong_samples"] = wrong_samples[:5]
    json.dump(res, open(os.path.join(a.out, "summary.json"), "w"), indent=2)
    print(json.dumps(res, indent=2))
    kids = []
    try:
        kids = proc.children(recursive=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        srv.terminate()
        srv.wait(15)
    except Exception:  # noqa: BLE001
        srv.kill()
    for k in kids:
        try:
            k.kill()
        except Exception:  # noqa: BLE001
            pass
    try:
        shutil.copy(os.path.join(data, "server.log"), os.path.join(a.out, "server.log"))
    except Exception:  # noqa: BLE001
        pass
    try:        # P10.1.8: preserva os diagnósticos de travamento do laço (só nomes de arquivo/função/linha) para classificar stalls
        dg = os.path.join(data, "diag")
        if os.path.isdir(dg):
            shutil.copytree(dg, os.path.join(a.out, "diag"), dirs_exist_ok=True)
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(data, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
