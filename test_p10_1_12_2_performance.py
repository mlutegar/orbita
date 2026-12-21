# -*- coding: utf-8 -*-
"""P10.1.12.2 — desempenho e paginação (Trilha A). Dados 100% sintéticos; nenhuma IA real; nenhuma rede externa.

Cobre: paginação por cursor (ordem natural, sem duplicar/perder ao inserir/editar durante a navegação, busca e filtro no projeto inteiro,
cursor inválido), histórico de execuções paginado, contrato HTTP (aditivo: sem parâmetros = lista completa como na rc30), concorrência REAL de
escritores/leitores no SQLite, e o isolamento do push (ntfy) do pool compartilhado de threads (causa-raiz do soak da rc30).

Rodar:  python -m pytest test_p10_1_12_2_performance.py -q
"""
import asyncio
import os
import threading
import time

import pytest

import claude_web as cw
from cw.obrain import prompt_ids
from cw.obrain import store as storemod
from test_p10_1_12_exec_loop import env, http, mkrun  # noqa: F401  (fixtures reaproveitadas)


def _seed(store, key, n, subs=3):
    """n prompts de nível 0 (P0..P{n-1}), cada um com `subs` subprompts em P1.. (ordem natural ≠ ordem alfabética)."""
    for i in range(n):
        store.create_prompt(key, f"objetivo {i}", f"corpo do prompt {i} " * 5, code=f"P{i}")
        if i < 12:
            for j in range(1, subs + 1):
                store.create_prompt(key, f"sub {i}.{j}", f"corpo sub {i}.{j}", code=f"P{i}.{j}")


def _walk(store, key, limit, **kw):
    seen, cur, pages = [], None, 0
    while True:
        pg = store.list_prompts_page(key, limit=limit, cursor=cur, **kw)
        seen += [p["code"] for p in pg["items"]]
        pages += 1
        assert len(pg["items"]) <= limit
        if not pg["next_cursor"]:
            assert pg["has_more"] is False
            return seen, pages
        assert pg["has_more"] is True
        cur = pg["next_cursor"]


# ───────────────────────── paginação de prompts ─────────────────────────
def test_pagina_em_ordem_natural_completa_e_sem_duplicar(env):
    st = env.svc.store
    _seed(st, env.ka, 120)
    full = [p["code"] for p in st.list_prompts(env.ka, True)]
    seen, pages = _walk(st, env.ka, 25)
    assert seen == full and len(set(seen)) == len(seen) and pages == -(-len(full) // 25)
    assert seen.index("P2") < seen.index("P2.1") < seen.index("P3") and seen.index("P9") < seen.index("P10")        # natural, não alfabética


def test_limite_e_cursor_invalidos_e_limite_maximo(env):
    st = env.svc.store
    _seed(st, env.ka, 5)
    assert st.list_prompts_page(env.ka, limit=10_000)["limit"] == st.PAGE_MAX
    assert st.list_prompts_page(env.ka, limit=0)["limit"] == 1
    assert st.list_prompts_page(env.ka)["limit"] == st.PAGE_DEFAULT
    for bad in ("###", "e30", "W10", "bnVsbA", "WzEsMV0"):
        with pytest.raises(storemod.StoreError) as ei:
            st.list_prompts_page(env.ka, cursor=bad)
        assert ei.value.code == "bad_cursor"
    with pytest.raises(storemod.StoreError):
        st.list_prompts_page(env.ka, limit="abc")
    with pytest.raises(storemod.StoreError):
        st.list_prompts_page(env.ka, status="inexistente")


def test_inserir_e_editar_durante_a_navegacao_nao_duplica_nem_perde(env):
    st = env.svc.store
    _seed(st, env.ka, 60, subs=0)
    p1 = st.list_prompts_page(env.ka, limit=20)
    first = [p["code"] for p in p1["items"]]
    assert first == [f"P{i}" for i in range(20)]
    # outra janela: cria prompt ANTES do cursor (subprompt P3.1), um no fim (P60) e edita um item já visto e um ainda não visto
    st.create_prompt(env.ka, "novo antes", "c", code="P3.1")
    st.create_prompt(env.ka, "novo fim", "c", code="P60")
    st.update_prompt(env.ka, "P5", objective="editado")
    st.update_prompt(env.ka, "P45", objective="editado depois")
    rest, cur = [], p1["next_cursor"]
    while cur:
        pg = st.list_prompts_page(env.ka, limit=20, cursor=cur)
        rest += [p["code"] for p in pg["items"]]
        cur = pg["next_cursor"]
    assert not (set(first) & set(rest))                                               # nada repetido entre páginas
    assert [f"P{i}" for i in range(20, 61)] == rest                                   # nada perdido; o novo no fim aparece; o novo "antes" não desloca
    assert "P3.1" not in rest                                                         # (o item novo antes do cursor só aparece numa recarga — esperado)
    assert st.list_prompts_page(env.ka, limit=200)["total"] == 62


def test_busca_e_filtro_valem_para_o_projeto_inteiro(env):
    st = env.svc.store
    _seed(st, env.ka, 300, subs=0)
    st.create_prompt(env.ka, "Ação com acentuação ÇÃO", "texto no corpo: agulha-no-palheiro", code="P900")
    st.update_prompt(env.ka, "P299", status="done")
    pg = st.list_prompts_page(env.ka, limit=20, q="AGULHA-no-PALHEIRO")             # só no corpo; o item NÃO está na 1ª página
    assert [p["code"] for p in pg["items"]] == ["P900"] and pg["total"] == 1 and pg["total_all"] == 301
    assert [p["code"] for p in st.list_prompts_page(env.ka, q="ação")["items"]] == ["P900"]            # casefold com acento
    assert [p["code"] for p in st.list_prompts_page(env.ka, q="p29")["items"]][:2] == ["P29", "P290"]
    assert st.list_prompts_page(env.ka, q="nao-existe-xyz") == {**st.list_prompts_page(env.ka, q="nao-existe-xyz"), "items": [], "total": 0, "next_cursor": None, "has_more": False}
    d = st.list_prompts_page(env.ka, status="done")
    assert [p["code"] for p in d["items"]] == ["P299"] and d["total_all"] == 301
    assert st.list_prompts_page(env.ka, q="%", limit=5)["total"] == 0                 # curinga não é curinga
    seen, _ = _walk(st, env.ka, 7, q="corpo do prompt 1")
    assert len(seen) == len(set(seen)) and all(c.startswith("P1") for c in seen)


def test_isolamento_por_projeto_na_paginacao(env):
    st = env.svc.store
    _seed(st, env.ka, 30, subs=0)
    _seed(st, env.kb, 7, subs=0)
    assert st.list_prompts_page(env.kb, limit=100)["total"] == 7
    seen, _ = _walk(st, env.kb, 3)
    assert seen == [f"P{i}" for i in range(7)]


def test_lista_leve_nao_traz_corpo(env):
    st = env.svc.store
    _seed(st, env.ka, 3, subs=0)
    it = st.list_prompts_page(env.ka)["items"][0]
    assert "body" not in it and it["code"] == "P0" and it["objective"]


# ───────────────────────── histórico de execuções paginado ─────────────────────────
def test_historico_de_execucoes_recentes_primeiro_sem_duplicar(env):
    st = env.svc.store
    env.svc.create_prompt(env.ka, "o", "c", code="P1")
    ids = []
    for _ in range(45):
        r = st.create_prompt_run(env.ka, "P1", text="t", cwd=env.pa, force_new=True)
        ids.append(r["id"])
    pg = st.list_prompt_runs_page(env.ka, limit=20)
    assert [r["id"] for r in pg["items"]] == ids[::-1][:20] and pg["total"] == 45 and pg["has_more"]
    for _ in range(5):                                                                 # execuções novas durante a navegação não deslocam as páginas
        st.create_prompt_run(env.ka, "P1", text="t", cwd=env.pa, force_new=True)
    got, cur = [r["id"] for r in pg["items"]], pg["next_cursor"]
    while cur:
        p = st.list_prompt_runs_page(env.ka, limit=20, cursor=cur)
        got += [r["id"] for r in p["items"]]
        cur = p["next_cursor"]
    assert got == ids[::-1] and len(set(got)) == 45
    with pytest.raises(storemod.StoreError):
        st.list_prompt_runs_page(env.ka, cursor="@@")
    assert "text" not in pg["items"][0] and "report_text" not in pg["items"][0]
    assert st.list_prompt_runs_page(env.kb)["items"] == []


# ───────────────────────── contrato HTTP ─────────────────────────
def test_http_paginacao_aditiva_e_compativel(http):
    with http.client() as c:
        c.get("/api/obrain/config")
        svc = cw._obrain_service()
        key = cw.norm(http.pa)
        _seed(svc.store, key, 40, subs=0)
        legado = c.get("/api/obrain/prompts", params={"project": http.pa, "light": "1"}).json()
        assert len(legado["prompts"]) == 40 and "next_cursor" not in legado and "paged" not in legado          # sem parâmetros: igual à rc30
        pg = c.get("/api/obrain/prompts", params={"project": http.pa, "limit": 15}).json()
        assert pg["ok"] and len(pg["items"]) == 15 and pg["prompts"] == pg["items"] and pg["next_cursor"] and pg["total"] == 40
        assert pg["next"] == "P40" and "conflicts" in pg
        p2 = c.get("/api/obrain/prompts", params={"project": http.pa, "limit": 15, "cursor": pg["next_cursor"]}).json()
        assert p2["conflicts"] == [] and p2["items"][0]["code"] == "P15"                                       # conflitos (lê a base) só na 1ª página
        bad = c.get("/api/obrain/prompts", params={"project": http.pa, "cursor": "@@@"})
        assert bad.status_code == 400 and bad.json()["code"] == "bad_cursor"
        s = c.get("/api/obrain/prompts", params={"project": http.pa, "q": "prompt 3", "limit": 100}).json()
        assert {p["code"] for p in s["items"]} >= {"P3", "P30", "P39"} and s["total_all"] == 40
        # isolamento: outro projeto não vê os prompts
        other = c.get("/api/obrain/prompts", params={"project": http.pb, "limit": 50}).json()
        assert other["total"] == 0 and other["items"] == []
        # exige autenticação e administrador
        assert http.client(cookie=False).get("/api/obrain/prompts", params={"project": http.pa, "limit": 5}).status_code in (401, 403)


def test_http_execucoes_paginadas_e_legado(http):
    with http.client() as c:
        c.get("/api/obrain/config")
        svc = cw._obrain_service()
        key = cw.norm(http.pa)
        svc.create_prompt(key, "o", "c", code="P1")
        for _ in range(12):
            svc.store.create_prompt_run(key, "P1", text="t", cwd=http.pa, force_new=True)
        leg = c.get("/api/obrain/prompts/runs", params={"project": http.pa}).json()
        assert leg["ok"] and len(leg["runs"]) == 12 and "next_cursor" not in leg
        pg = c.get("/api/obrain/prompts/runs", params={"project": http.pa, "limit": 5}).json()
        assert pg["paged"] and len(pg["items"]) == 5 and pg["runs"] == pg["items"] and pg["next_cursor"] and pg["total"] == 12
        assert all("_has_report" not in r and "text" not in r for r in pg["items"])
        pg2 = c.get("/api/obrain/prompts/runs", params={"project": http.pa, "limit": 50, "cursor": pg["next_cursor"]}).json()
        assert len(pg2["items"]) == 7 and not pg2["has_more"] and not {r["id"] for r in pg["items"]} & {r["id"] for r in pg2["items"]}


# ───────────────────────── concorrência real (SQLite, vários escritores/leitores) ─────────────────────────
def test_concorrencia_real_escritores_e_leitores_sem_erro_nem_duplicata(env):
    st = env.svc.store
    _seed(st, env.ka, 200, subs=0)
    errs, created, lock = [], [], threading.Lock()
    stop = time.time() + 4.0

    def writer(i):
        n = 0
        while time.time() < stop:
            n += 1
            try:
                p = env.svc.create_prompt(env.ka, f"w{i}-{n}", f"corpo w{i}-{n}")
                with lock:
                    created.append(p["code"])
                r = st.create_prompt_run(env.ka, p["code"], text="t", cwd=env.pa, force_new=True)
                st.update_prompt_run(r["id"], state="sent")
            except Exception as e:  # noqa: BLE001
                errs.append(repr(e))

    def reader():
        while time.time() < stop:
            try:
                cur, got = None, []
                while True:
                    pg = st.list_prompts_page(env.ka, limit=40, cursor=cur)
                    got += [p["code"] for p in pg["items"]]
                    cur = pg["next_cursor"]
                    if not cur:
                        break
                assert len(got) == len(set(got)), "duplicata dentro da mesma navegação"
                st.list_prompt_runs_page(env.ka, limit=50)
                st.list_prompt_runs_light(env.ka, limit=300)
            except Exception as e:  # noqa: BLE001
                errs.append(repr(e))
    ths = [threading.Thread(target=writer, args=(i,)) for i in range(6)] + [threading.Thread(target=reader) for _ in range(4)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    assert errs == []
    assert len(created) == len(set(created)) and len(created) > 20                       # códigos únicos mesmo com 6 janelas criando
    assert st.integrity()
    final = [p["code"] for p in st.list_prompts(env.ka, True)]
    assert len(final) == len(set(final)) == 200 + len(created)


def test_fila_de_escritores_e_justa_fifo():
    lk = storemod._FifoLock()
    order, ready = [], threading.Event()
    lk.acquire()
    ths = []
    for i in range(8):
        def w(i=i):
            lk.acquire()
            order.append(i)
            lk.release()
        t = threading.Thread(target=w)
        t.start()
        ths.append(t)
        time.sleep(0.05)                       # garante a ordem de chegada
    lk.release()
    [t.join() for t in ths]
    assert order == list(range(8))


# ───────────────────────── isolamento do push (causa-raiz do soak da rc30) ─────────────────────────
def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@pytest.fixture
def ntfy(monkeypatch):
    """Push ligado com um 'servidor' que trava; reinicia o estado do disjuntor/contador entre testes. Nenhuma rede."""
    monkeypatch.setattr(cw, "NTFY_TOPIC", "topico-de-teste")
    monkeypatch.setattr(cw, "_NTFY_POOL", None)
    monkeypatch.setattr(cw, "_NTFY_PENDING", 0)
    monkeypatch.setattr(cw, "_NTFY_DOWN_UNTIL", 0.0)
    gate = threading.Event()
    calls = []

    def fake(title, message, tags, priority, click):
        calls.append(threading.current_thread().name)
        gate.wait(20)
        raise OSError("sem rota")
    monkeypatch.setattr(cw, "_ntfy_sync", fake)
    yield type("N", (), dict(gate=gate, calls=calls))
    gate.set()


def test_push_travado_nao_ocupa_o_pool_compartilhado(ntfy):
    async def go():
        tasks = [asyncio.create_task(cw.notify("t", "m")) for _ in range(30)]
        await asyncio.sleep(0.3)
        t0 = time.perf_counter()
        # o pool PADRÃO continua livre: 40 tarefas simultâneas terminam na hora, mesmo com o push preso
        await asyncio.gather(*[asyncio.to_thread(lambda: 1) for _ in range(40)])
        dt = time.perf_counter() - t0
        ntfy.gate.set()
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return dt
    dt = _run(go())
    assert dt < 1.0
    assert set(ntfy.calls) and all(n.startswith("ntfy") for n in ntfy.calls) and len(set(ntfy.calls)) <= cw.NTFY_WORKERS


def test_push_limita_pendentes_e_abre_disjuntor(ntfy, monkeypatch):
    monkeypatch.setattr(cw, "NTFY_MAX_PENDING", 5)

    async def go():
        tasks = [asyncio.create_task(cw.notify("t", "m")) for _ in range(12)]
        await asyncio.sleep(0.3)
        pend = cw._NTFY_PENDING
        ntfy.gate.set()                                   # a rede "responde" com falha: as retentativas (0/5/15 s) seguem em segundo plano
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return pend
    assert _run(go()) == 5                                # excedentes descartados, sem fila infinita
    assert cw._NTFY_PENDING == 0                          # contador volta a zero mesmo com cancelamento


def test_push_disjuntor_pausa_apos_falha_total(ntfy, monkeypatch):
    ntfy.gate.set()
    monkeypatch.setattr(cw.asyncio, "sleep", lambda s: _fast_sleep())      # sem esperar 5 s/15 s reais entre tentativas

    async def _go():
        await cw.notify("t", "m")                         # 3 tentativas falham -> abre o disjuntor
        n = len(ntfy.calls)
        await cw.notify("t", "m")                         # com o disjuntor aberto: nem tenta
        return n, len(ntfy.calls)
    n1, n2 = _run(_go())
    assert n1 == 3 and n2 == 3 and cw._NTFY_DOWN_UNTIL > time.monotonic()


async def _fast_sleep():
    return None


def test_push_sucesso_nao_abre_disjuntor(monkeypatch):
    monkeypatch.setattr(cw, "NTFY_TOPIC", "t")
    monkeypatch.setattr(cw, "_NTFY_POOL", None)
    monkeypatch.setattr(cw, "_NTFY_PENDING", 0)
    monkeypatch.setattr(cw, "_NTFY_DOWN_UNTIL", 0.0)
    got = []
    monkeypatch.setattr(cw, "_ntfy_sync", lambda *a: got.append(a))
    _run(cw.notify("titulo", "msg"))
    assert len(got) == 1 and cw._NTFY_DOWN_UNTIL == 0.0 and cw._NTFY_PENDING == 0


def test_push_desligado_sem_topico_nao_faz_nada(monkeypatch):
    monkeypatch.setattr(cw, "NTFY_TOPIC", "")
    monkeypatch.setattr(cw, "_ntfy_sync", lambda *a: pytest.fail("não deveria enviar"))
    _run(cw.notify("t", "m"))


# ───────────────────────── consulta de modelos fora do event loop ─────────────────────────
def test_consulta_de_modelos_nao_trava_o_event_loop(monkeypatch):
    """api_models fazia rede síncrona (até 6 s/provedor) DENTRO do loop. Agora vai para executor próprio: o loop segue respondendo."""
    monkeypatch.setenv("OPENAI_API_KEY", "chave-de-teste-falsa")
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setitem(cw._MODELS_CACHE, "data", None)
    monkeypatch.setattr(cw, "_NET_POOL", None)
    called = []

    def slow(url, headers):
        called.append(url)
        time.sleep(1.0)
        return {"data": [{"id": "gpt-teste"}]}
    monkeypatch.setattr(cw, "_fetch_models_json", slow)
    req = type("R", (), {"query_params": {"refresh": "1"}})()

    async def go():
        t = asyncio.create_task(cw.api_models(req))
        lag = 0.0
        t0 = time.perf_counter()
        while not t.done():
            a = time.perf_counter()
            await asyncio.sleep(0.02)
            lag = max(lag, time.perf_counter() - a - 0.02)
        return await t, lag, time.perf_counter() - t0
    resp, lag, total = _run(go())
    assert called == ["https://api.openai.com/v1/models"]
    assert lag < 0.25 and total >= 0.9                    # a espera acontece, mas o loop nunca fica parado
    assert resp.status_code == 200 and b"gpt-teste" in resp.body


# ───────────────────────── numeração de prompts sem colisão entre janelas ─────────────────────────
def test_criacao_concorrente_sem_codigo_e_de_tentativa_unica(env):
    """Sem código explícito, o código é escolhido DENTRO da transação: 6 janelas criando ao mesmo tempo = 1 chamada ao store por criação
    (antes: ler fora, escolher e repetir a cada colisão ≈ 4 tentativas por criação, p95 > 1 s)."""
    st = env.svc.store
    _seed(st, env.ka, 300, subs=0)
    calls = []
    orig = st.create_prompt
    st.create_prompt = lambda *a, **k: (calls.append(1), orig(*a, **k))[1]
    out, lock = [], threading.Lock()

    def w():
        for _ in range(10):
            p = env.svc.create_prompt(env.ka, "o", "corpo " + str(time.time()))
            with lock:
                out.append(p["code"])
    ths = [threading.Thread(target=w) for _ in range(6)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    assert len(out) == 60 and len(set(out)) == 60 and len(calls) == 60
    assert sorted(prompt_ids.parse(c)[0] for c in out) == list(range(300, 360))                   # sequência contínua, sem buracos


def test_criacao_com_pai_e_codigos_da_base_pulados(env, monkeypatch):
    st = env.svc.store
    env.svc.create_prompt(env.ka, "o", "c", code="P1")
    monkeypatch.setattr(env.svc, "_kb_prompt_codes", lambda key: ["P2", "P3", "P1.1"])            # arquivos de outro colaborador na base
    assert env.svc.create_prompt(env.ka, "o", "c2")["code"] == "P4"                                  # pula P2/P3 da base
    assert env.svc.create_prompt(env.ka, "o", "c3", parent="P1")["code"] == "P1.2"                   # pula P1.1 da base
    with pytest.raises(Exception) as ei:
        env.svc.create_prompt(env.ka, "o", "c4", code="P2")                                          # explícito e já na base: recusa (como antes)
    assert getattr(ei.value, "code", "") == "code_taken"
    with pytest.raises(Exception) as ei:
        env.svc.create_prompt(env.ka, "o", "c5", code="P1")                                          # explícito e já no banco
    assert getattr(ei.value, "code", "") == "code_taken"
    with pytest.raises(Exception) as ei:
        env.svc.create_prompt(env.ka, "o", "c6", parent="XYZ")
    assert getattr(ei.value, "code", "") == "bad_parent"
    assert st.get_prompt(env.ka, "P4")["objective"] == "o"


# ───────────────────────── base de conhecimento: varredura e conflitos baratos ─────────────────────────
def _legacy_list_docs(root, sub):
    """Cópia fiel da implementação da rc30 (os.walk) para provar que a nova devolve o MESMO resultado na MESMA ordem."""
    from cw.obrain import kb
    base = kb.safe_join(root, sub)
    out = []
    if not os.path.isdir(base):
        return out
    root_real = os.path.realpath(root)
    for dp, dns, fns in os.walk(base, followlinks=False):
        dns[:] = [d for d in dns if d.lower() not in kb._RESERVED and not d.startswith('.') and not os.path.islink(os.path.join(dp, d))]
        for fn in sorted(fns):
            fp = os.path.join(dp, fn)
            if os.path.islink(fp) or not fn.lower().endswith(kb.DOC_EXTS):
                continue
            st = os.stat(fp)
            out.append({"rel": os.path.relpath(fp, root_real).replace("\\", "/"), "bytes": st.st_size, "mtime": int(st.st_mtime)})
    return out


def test_list_docs_scandir_equivale_a_implementacao_anterior(tmp_path):
    from cw.obrain import kb
    root = tmp_path / "kb"
    for rel in ("a/z.md", "a/b.md", "a/B2.MD", "a/c.json", "a/img.png", "a/n.txt", "a/sub/x.md", "a/sub/deep/y.md", "a/.oculta/h.md", "a/.git/cfg.md",
                "a/GitHub/q.md", "a/.github/w.md", "a/sub2/ç ã.md", "a/sem_ext"):
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x" * (len(rel) + 3), encoding="utf-8")
    try:
        os.symlink(str(root / "a" / "b.md"), str(root / "a" / "link.md"))
        os.symlink(str(root / "a" / "sub"), str(root / "a" / "linkdir"), target_is_directory=True)
    except (OSError, NotImplementedError):
        pass                                                                          # sem privilégio de symlink no Windows: o restante já prova a equivalência
    novo = kb.list_docs(str(root), "a")
    velho = _legacy_list_docs(str(root), "a")
    assert [{k: v for k, v in d.items() if k != "mtime_ns"} for d in novo] == velho and len(velho) >= 8
    assert all(isinstance(d["mtime_ns"], int) for d in novo)
    assert kb.list_docs(str(root), "nao_existe") == [] and ".git" not in " ".join(d["rel"] for d in novo)


def test_conflitos_leem_so_cabecalho_usam_cache_e_veem_alteracoes(tmp_path):
    from cw.obrain import kb
    from test_p10_1_brain import make_svc, setup_kb
    svc = make_svc(tmp_path)
    root = setup_kb(tmp_path)
    b = svc.add_base(root)["base"]
    p = str(tmp_path / "Ch")
    svc.associate(p, b["id"], "charlote")
    key = svc.norm(p)
    svc.store.create_prompt(key, "local", "corpo local", code="P7")
    h = lambda sha: "<!-- orbita-prompt code=P7 sha256=" + sha * 64 + " -->\n"      # noqa: E731
    kb.write_doc(root, "projects/charlote/prompts/P7.md", h("c") + "x")
    assert {c["code"]: c["kind"] for c in svc.prompt_conflicts(key)} == {"P7": "diverged"}
    reads = []
    real = kb.read_head
    kb.read_head = lambda *a, **k: (reads.append(a[1]), real(*a, **k))[1]
    try:
        for _ in range(3):
            svc.prompt_conflicts(key)
        assert reads == []                                                             # arquivo inalterado: nenhuma leitura (cache por mtime_ns+tamanho)
        sha_local = svc.store.get_prompt(key, "P7")["sha"]
        time.sleep(0.02)
        kb.write_doc(root, "projects/charlote/prompts/P7.md", h("d") + "yy")           # outra versão do colega (mesmo nome)
        assert {c["code"]: c["kind"] for c in svc.prompt_conflicts(key)} == {"P7": "diverged"} and reads == ["projects/charlote/prompts/P7.md"]
        kb.write_doc(root, "projects/charlote/prompts/P7.md", "<!-- orbita-prompt code=P7 sha256=" + sha_local + " -->\ncorpo")
        assert svc.prompt_conflicts(key) == []                                         # alinhou com a base: o conflito some
    finally:
        kb.read_head = real
    big = "<!-- orbita-prompt code=P8 sha256=" + "e" * 64 + " -->\n" + "z" * 300_000        # acima do limite de leitura de 256 KB: não derruba a lista
    os.makedirs(os.path.join(root, "projects", "charlote", "prompts"), exist_ok=True)
    open(os.path.join(root, "projects", "charlote", "prompts", "P8.md"), "w", encoding="utf-8").write(big)
    assert {c["code"]: c["kind"] for c in svc.prompt_conflicts(key)} == {"P8": "remote_only"}


# ── flush de fim de turno fora do loop (C6) ─────────────────────────────────────
def test_flush_force_grava_tudo_sem_bloquear_o_loop(monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(cw, "TRANSCRIPTS_FILE", str(tmp_path / "t.json"))
    monkeypatch.setattr(cw, "SESSION_META_FILE", str(tmp_path / "m.json"))
    monkeypatch.setattr(cw, "flush_history", lambda: None)
    monkeypatch.setattr(cw.S, "transcripts", {"a::1": [{"type": "user", "text": "oi"}]})
    monkeypatch.setattr(cw.S, "session_meta", {"a::1": {"name": "n"}})
    orig = cw._atomic_write_json

    def lento(path, data, indent=2):
        time.sleep(0.3)
        orig(path, data, indent=indent)
    monkeypatch.setattr(cw, "_atomic_write_json", lento)

    async def go():
        cw._transcripts_dirty = cw._session_meta_dirty = False   # nada sujo: sem force não grava
        await cw.flush_transcripts_async()
        assert not (tmp_path / "t.json").exists()
        maxlag = 0.0
        stop = False

        async def tick():
            nonlocal maxlag
            while not stop:
                t = time.perf_counter()
                await asyncio.sleep(0.01)
                maxlag = max(maxlag, time.perf_counter() - t - 0.01)
        tk = asyncio.create_task(tick())
        await cw.flush_transcripts_async(force=True)             # a durabilidade é aguardada
        stop = True
        await tk
        assert maxlag < 0.15, f"loop bloqueado por {maxlag:.2f}s"
    asyncio.run(go())
    assert json.loads((tmp_path / "t.json").read_text())["a::1"][0]["text"] == "oi"
    assert json.loads((tmp_path / "m.json").read_text())["a::1"]["name"] == "n"
