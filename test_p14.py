"""Orbita P1.4 - multiplas janelas nativas (sem GUI: janelas falsas).

Rodar:  python -m pytest test_p14.py -q

Cobre: registro (ids, limite, anti-duplo-clique), URL montada no servidor, fechar
janela x encerrar, persistencia/restauracao (monitor desconectado), e a seguranca
dos endpoints /api/app/windows* (so loopback, mesma origem, sem URL/caminho do cliente).
A parte que abre janela de verdade (pywebview) e' exercitada em scripts/p14_real_windows.py.
"""
import asyncio
import json
import threading
import types

import pytest

import claude_web as cw
from cw import appwindow as aw
from cw import winmgr


def run(c):
    return asyncio.run(c)


# ── janela falsa com a mesma interface de eventos do pywebview ───────────────
class _Ev:
    def __init__(self):
        self.fns = []

    def __iadd__(self, fn):
        self.fns.append(fn)
        return self

    def fire(self, *a):
        res = None
        for f in self.fns:
            r = f(*a)
            if r is False:
                res = False
        return res


class FakeWin:
    def __init__(self, title, url, **kw):
        self.title, self.url, self.kw = title, url, kw
        self.width, self.height = kw.get("width", 1280), kw.get("height", 820)
        self.x, self.y = kw.get("x") or 100, kw.get("y") or 100
        self.events = types.SimpleNamespace(closing=_Ev(), resized=_Ev(), moved=_Ev(), loaded=_Ev())
        self.hidden = False
        self.destroyed = False

    def show(self): self.hidden = False
    def hide(self): self.hidden = True
    def restore(self): pass
    def evaluate_js(self, js): pass
    def set_title(self, t): self.title = t

    def destroy(self):
        # como o pywebview: destruir dispara "closing"
        if self.destroyed:
            return
        if self.events.closing.fire() is False:
            return
        self.destroyed = True


URL = "http://127.0.0.1:8765/?t=SEGREDO"


@pytest.fixture
def ctl(tmp_path):
    c = aw.AppController(URL, str(tmp_path), str(tmp_path), 8765)
    c.mode = aw.MODE_WINDOW
    c._factory = FakeWin
    c._tray = object()       # ha bandeja
    c.reg.add_primary()
    c._window = c._make_window(winmgr.PRIMARY_ID)
    return c


def _join_threads():
    for t in list(threading.enumerate()):
        if t.name.startswith(("orbita-hide", "orbita-wclose", "orbita-show")):
            t.join(2)


# ── registro / URL ───────────────────────────────────────────────────────────
def test_url_montada_no_servidor():
    u = winmgr.build_url(URL, "w1a2b3c4", "C:\\proj::abc")
    assert u.startswith("http://127.0.0.1:8765/?t=SEGREDO&w=w1a2b3c4&key=")
    assert "C%3A%5Cproj%3A%3Aabc" in u
    assert winmgr.build_url(URL, winmgr.PRIMARY_ID) == "http://127.0.0.1:8765/?t=SEGREDO"


@pytest.mark.parametrize("bad", ["../x", "a b", "", None, 5, "x" * 40, "w;rm"])
def test_id_de_janela_invalido(bad):
    assert not winmgr.valid_window_id(bad)
    with pytest.raises(ValueError):
        winmgr.build_url(URL, bad)


@pytest.mark.parametrize("bad", ["", None, "a\nb", "a\x00b", "x" * 2000, 3])
def test_chave_invalida(bad):
    assert not winmgr.valid_tab_key(bad)


def test_cliente_nao_injeta_url_nem_origem():
    # a chave vai SEMPRE como valor de query codificado: nao vira outra URL/origem
    u = winmgr.build_url(URL, "w1", "http://evil.example/&t=x")
    assert u.startswith("http://127.0.0.1:8765/?")
    assert "evil.example" not in u.split("?")[0]
    assert "&t=x" not in u


def test_limite_e_dedupe():
    t = [0.0]
    r = winmgr.Registry(max_windows=3, clock=lambda: t[0])
    r.add_primary()
    a, e = r.reserve("k1", "open:k1")
    assert a and not e
    b, e = r.reserve("k1", "open:k1")                 # clique repetido
    assert b is None and e == "duplicate:" + a
    t[0] += 2
    c, e = r.reserve("k1", "open:k1")                 # passou o cooldown: outra e' permitida
    assert c and c != a
    d, e = r.reserve("k2", "open:k2")
    assert d is None and e == "limit"


def test_reserva_concorrente_nao_duplica():
    r = winmgr.Registry(max_windows=50)
    out = []
    def go():
        out.append(r.reserve("k", "open:k"))
    ts = [threading.Thread(target=go) for _ in range(30)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert sum(1 for i, e in out if i) == 1
    assert len(r) == 1


# ── controlador ──────────────────────────────────────────────────────────────
def test_nova_janela_usa_mesmo_servidor(ctl):
    wid, err = ctl.new_window("C:\\p::1")
    assert err is None
    w = ctl._wins[wid]
    assert w.url.startswith("http://127.0.0.1:8765/?t=SEGREDO&w=" + wid)
    assert len(ctl.reg) == 2
    # nenhuma outra coisa e' iniciada: so uma janela a mais no registro
    assert ctl._window is ctl._wins[winmgr.PRIMARY_ID]


def test_chave_invalida_recusada(ctl):
    assert ctl.new_window("a\nb") == (None, "bad_key")
    assert len(ctl.reg) == 1


def test_sem_modo_janela_nao_abre(tmp_path):
    c = aw.AppController(URL, str(tmp_path), str(tmp_path), 8765)
    c.mode = aw.MODE_APP_BROWSER
    assert c.new_window("k") == (None, "unavailable")


def test_cliques_repetidos_uma_janela(ctl):
    r = [ctl.new_window("k::1", dedupe="open:k::1") for _ in range(6)]
    ok = [x for x in r if x[0]]
    assert len(ok) == 1
    assert all(e and e.startswith("duplicate:") for i, e in r if not i)
    assert len(ctl.reg) == 2


def test_abertura_concorrente_respeita_limite(ctl):
    res = []
    def go(i):
        res.append(ctl.new_window(f"k{i}::1", dedupe=f"open:k{i}"))
    ts = [threading.Thread(target=go, args=(i,)) for i in range(20)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert len(ctl.reg) == ctl.reg.max
    assert len(ctl._wins) == ctl.reg.max
    assert sum(1 for i, e in res if e == "limit") == 20 - (ctl.reg.max - 1)


def test_fechar_secundaria_nao_encerra(ctl):
    wid, _ = ctl.new_window("k::1")
    w = ctl._wins[wid]
    assert ctl.close_window(wid)
    _join_threads()
    assert w.destroyed
    assert wid not in ctl._wins and ctl.reg.get(wid) is None
    assert ctl._quitting is False
    assert ctl._wins[winmgr.PRIMARY_ID].destroyed is False


def test_fechar_pelo_x_secundaria_remove_do_registro(ctl):
    wid, _ = ctl.new_window()
    w = ctl._wins[wid]
    assert w.events.closing.fire() is not False       # fecha de verdade
    assert ctl.reg.get(wid) is None


def test_fechar_principal_com_outras_abertas_so_esconde(ctl):
    wid, _ = ctl.new_window("k::1")
    prim = ctl._wins[winmgr.PRIMARY_ID]
    assert prim.events.closing.fire() is False         # cancela o fechamento real
    _join_threads()
    assert prim.hidden and not prim.destroyed
    assert ctl.reg.get(winmgr.PRIMARY_ID)["hidden"] is True
    assert ctl.reg.get(wid)["hidden"] is False
    assert ctl._quitting is False
    # fechar a ultima visivel tambem nao encerra (comportamento atual: bandeja)
    ctl._wins[wid].events.closing.fire()
    assert ctl._quitting is False


def test_ultima_janela_mantem_comportamento_atual(ctl):
    prim = ctl._wins[winmgr.PRIMARY_ID]
    assert prim.events.closing.fire() is False
    _join_threads()
    assert prim.hidden and ctl._quitting is False
    assert ctl._state.get("close_notice_shown") is True   # aviso da bandeja so quando e' a ultima


def test_sem_bandeja_e_sem_outras_fecha_de_verdade(ctl):
    ctl._tray = None
    assert ctl._wins[winmgr.PRIMARY_ID].events.closing.fire() is not False


def test_focar_janela_escondida(ctl):
    prim = ctl._wins[winmgr.PRIMARY_ID]
    prim.events.closing.fire()
    _join_threads()
    assert ctl.focus_window(winmgr.PRIMARY_ID)
    _join_threads()
    assert prim.hidden is False
    assert ctl.reg.get(winmgr.PRIMARY_ID)["hidden"] is False
    assert not ctl.focus_window("nao-existe")


def test_sair_destroi_todas_e_salva_antes(ctl, monkeypatch):
    from cw import lifecycle
    monkeypatch.setattr(lifecycle, "arm_watchdog", lambda *a, **k: None)
    monkeypatch.setattr(lifecycle, "shutdown_all", lambda *a, **k: None)
    ctl.set_restore(True)
    a, _ = ctl.new_window("k::A")
    b, _ = ctl.new_window("k::B")
    wins = list(ctl._wins.values())
    ctl.quit()
    assert all(w.destroyed for w in wins)
    saved = winmgr.load_saved(ctl.data_dir)
    assert {w["key"] for w in saved["windows"] if not w["primary"]} == {"k::A", "k::B"}
    assert saved["restore_windows"] is True


def test_report_atualiza_conversa(ctl):
    wid, _ = ctl.new_window()
    assert ctl.report_window(wid, "k::9")
    assert ctl.reg.get(wid)["key"] == "k::9"
    assert not ctl.report_window(wid, "a\nb")
    assert not ctl.report_window("nao-existe", "k")


# ── restauracao ──────────────────────────────────────────────────────────────
def test_restaurar_desligado_por_padrao():
    assert winmgr.restore_plan({"windows": [{"key": "k", "width": 1000, "height": 700, "x": 1, "y": 1}]}) == []


def test_restaurar_monitor_desconectado():
    saved = {"restore_windows": True, "windows": [
        {"id": "main", "primary": True, "key": "p", "x": 0, "y": 0},
        {"id": "w1", "key": "k::1", "width": 1000, "height": 700, "x": 5000, "y": 100},   # fora de qualquer tela
        {"id": "w2", "key": "k::2", "width": 1000, "height": 700, "x": 50, "y": 60},
        {"id": "w3", "key": "a\nb", "width": 10, "height": 10},
    ]}
    plan = winmgr.restore_plan(saved, screens=[(0, 0, 1920, 1080)])
    assert len(plan) == 3                                # principal nao entra
    assert plan[0]["x"] is None and plan[0]["y"] is None  # reposicionada pelo sistema
    assert (plan[1]["x"], plan[1]["y"]) == (50, 60)
    assert plan[2]["key"] is None                         # chave invalida descartada
    assert plan[2]["width"] >= aw.MIN_SIZE[0]


def test_restaurar_conversa_inexistente_abre_sem_conversa():
    saved = {"restore_windows": True, "windows": [{"id": "w1", "key": "sumiu", "x": 1, "y": 1}]}
    assert winmgr.restore_plan(saved, known_keys={"outra"})[0]["key"] is None


def test_restaurar_recria_janelas_sem_executar_nada(ctl):
    ctl._saved = {"restore_windows": True, "windows": [
        {"id": "w1x", "key": "k::1", "width": 1000, "height": 700, "x": 10, "y": 10},
        {"id": "w2x", "key": "k::2", "width": 1000, "height": 700, "x": 20, "y": 20}]}
    ctl._restore_windows()
    assert set(ctl._wins) == {winmgr.PRIMARY_ID, "w1x", "w2x"}      # ids reaproveitados
    for wid in ("w1x", "w2x"):
        assert "&key=" in ctl._wins[wid].url and "w=" + wid in ctl._wins[wid].url


# ── endpoints: so o app local; sem URL/comando do cliente ────────────────────
class Req:
    def __init__(self, host="127.0.0.1", body=None, headers=None, user=True):
        self.client = types.SimpleNamespace(host=host)
        self.headers = headers or {}
        self.query_params = {}
        self.cookies = {}
        self.state = types.SimpleNamespace(user={"id": 1} if user else None)
        self._b = body or {}

    async def json(self):
        return self._b


@pytest.fixture
def app_ctl(ctl, monkeypatch):
    monkeypatch.setattr(aw, "_controller", ctl)
    monkeypatch.setitem(cw.S.paths, "C:\\p::1", "C:\\p")
    return ctl


def body(resp):
    return json.loads(resp.body)


def test_endpoint_remoto_recusado(app_ctl):
    for h in ("100.64.1.2", "192.168.0.9", "8.8.8.8", "::2"):
        for fn in (cw.api_app_windows, cw.api_app_windows_new, cw.api_app_windows_close,
                   cw.api_app_windows_focus, cw.api_app_windows_report, cw.api_app_windows_settings):
            r = run(fn(Req(host=h, body={"key": "C:\\p::1", "id": "main"})))
            assert r.status_code == 403, (fn.__name__, h)
    assert len(app_ctl.reg) == 1


def test_endpoint_origem_externa_recusada(app_ctl):
    r = run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"},
                                       headers={"origin": "https://evil.example", "host": "127.0.0.1:8765"})))
    assert r.status_code == 403 and body(r)["code"] == "bad_origin"
    assert len(app_ctl.reg) == 1


def test_endpoint_cabecalho_forjado_nao_vira_local(app_ctl):
    # X-Forwarded-For/Host sao ignorados: o que vale e' o par TCP
    r = run(cw.api_app_windows_new(Req(host="100.64.1.2", body={},
                                       headers={"x-forwarded-for": "127.0.0.1", "host": "127.0.0.1:8765"})))
    assert r.status_code == 403


def test_endpoint_sem_app_404(monkeypatch):
    monkeypatch.setattr(aw, "_controller", None)
    assert run(cw.api_app_windows(Req())).status_code == 404


def test_endpoint_nova_janela_ok_e_so_chave_existente(app_ctl):
    r = run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"})))
    assert r.status_code == 200 and body(r)["ok"]
    wid = body(r)["id"]
    assert "key=C%3A%5Cp%3A%3A1" in app_ctl._wins[wid].url
    # chave que nao existe no servidor
    r = run(cw.api_app_windows_new(Req(body={"key": "C:\\outro::9"})))
    assert r.status_code == 400
    # o cliente nao consegue passar URL/comando/caminho de executavel
    for evil in ({"url": "https://evil.example"}, {"cmd": "calc.exe"}, {"exe": "C:\\x.exe"}, {"key": "https://evil.example"}):
        n = len(app_ctl.reg)
        r = run(cw.api_app_windows_new(Req(body=evil)))
        for k in ("url", "cmd", "exe"):
            assert all(k not in (w.kw or {}) for w in app_ctl._wins.values())
        assert all("evil" not in w.url and "calc" not in w.url for w in app_ctl._wins.values())


def test_endpoint_duplo_clique(app_ctl):
    rs = [run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"}))) for _ in range(5)]
    assert all(r.status_code == 200 for r in rs)
    assert len(app_ctl.reg) == 2
    assert sum(1 for r in rs if body(r).get("duplicate")) == 4


def test_endpoint_lista_com_nomes_do_servidor(app_ctl):
    wid = body(run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"}))))["id"]
    r = body(run(cw.api_app_windows(Req())))
    row = next(w for w in r["windows"] if w["id"] == wid)
    assert row["key"] == "C:\\p::1" and row["name"] and row["project"]
    assert r["max"] == app_ctl.reg.max and r["restore"] is False


def test_endpoint_fechar_e_focar(app_ctl):
    wid = body(run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"}))))["id"]
    assert body(run(cw.api_app_windows_focus(Req(body={"id": wid}))))["ok"]
    r = run(cw.api_app_windows_close(Req(body={"id": wid})))
    assert r.status_code == 200
    _join_threads()
    assert app_ctl.reg.get(wid) is None
    assert run(cw.api_app_windows_close(Req(body={"id": "../x"}))).status_code == 404
    assert app_ctl._quitting is False


def test_titulo_da_janela_mostra_a_conversa(app_ctl):
    wid = body(run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"}))))["id"]
    run(cw.api_app_windows_report(Req(body={"id": wid, "key": "C:\\p::1"})))
    t = app_ctl._wins[wid].title
    assert t.endswith("— Órbita") and len(t) > len("— Órbita") + 1
    run(cw.api_app_windows_report(Req(body={"id": wid, "key": None})))
    assert app_ctl._wins[wid].title == "Órbita"


def test_endpoint_report_chave_desconhecida_vira_nenhuma(app_ctl):
    wid = body(run(cw.api_app_windows_new(Req(body={"key": "C:\\p::1"}))))["id"]
    run(cw.api_app_windows_report(Req(body={"id": wid, "key": "C:\\fantasma::1"})))
    assert app_ctl.reg.get(wid)["key"] is None


def test_endpoint_configuracao_restaurar(app_ctl):
    r = body(run(cw.api_app_windows_settings(Req(body={"restore": True}))))
    assert r["restore"] is True
    assert winmgr.load_saved(app_ctl.data_dir)["restore_windows"] is True


def test_rotas_registradas_e_privadas():
    paths = {r.path for r in cw.app.routes}
    for p in ("/api/app/windows", "/api/app/windows/new", "/api/app/windows/focus",
              "/api/app/windows/close", "/api/app/windows/report", "/api/app/windows/settings"):
        assert p in paths
        assert not cw._is_public_path(p)        # exigem autenticacao


# ── backend unico: janela nunca inicia servico/processo; atualizar com varias janelas ────────────
def test_janelas_nao_iniciam_servicos_nem_processos(ctl, monkeypatch):
    import inspect
    import subprocess
    # 1) nenhum caminho de codigo das janelas referencia servidor/bot/gateway/atualizador/subprocesso
    src = inspect.getsource(winmgr)
    for proibido in ("subprocess", "Popen", "uvicorn", "telegram", "agent_gateway", "updater", "claude_agent_sdk"):
        assert proibido not in src, proibido
    for fn in (aw.AppController.new_window, aw.AppController._make_window, aw.AppController.close_window,
               aw.AppController._restore_windows, aw.AppController.focus_window):
        s = inspect.getsource(fn)
        for proibido in ("subprocess", "Popen", "uvicorn", "telegram", "gateway", "updater", "start_auto_check"):
            assert proibido not in s, (fn.__name__, proibido)
    # 2) comportamento: abrir/mover/fechar/restaurar nao cria processo
    def boom(*a, **k):
        raise AssertionError("janela tentou criar processo")
    monkeypatch.setattr(subprocess, "Popen", boom)
    a, _ = ctl.new_window("k::1")
    b, _ = ctl.new_window("k::2")
    ctl.focus_window(a)
    ctl.close_window(b)
    ctl._saved = {"restore_windows": True, "windows": [{"id": "wz1", "key": "k::3", "x": 5, "y": 5}]}
    ctl._restore_windows()
    _join_threads()


def test_fechar_janela_nao_toca_no_estado_das_sessoes(ctl, monkeypatch):
    antes = (dict(cw.S.paths), dict(cw.S.busy), dict(cw.S.drafts))
    wid, _ = ctl.new_window("k::1")
    ctl.close_window(wid)
    _join_threads()
    assert (dict(cw.S.paths), dict(cw.S.busy), dict(cw.S.drafts)) == antes


def test_atualizar_com_varias_janelas_salva_e_fecha_todas(ctl, monkeypatch):
    from cw import lifecycle
    monkeypatch.setattr(lifecycle, "arm_watchdog", lambda *a, **k: None)
    monkeypatch.setattr(lifecycle, "shutdown_all", lambda *a, **k: None)
    timers = []

    class FakeTimer:                      # o real chamaria os._exit(0) em 4 s
        def __init__(self, s, fn):
            self.fn, self.daemon = fn, False
            timers.append(self)
        def start(self): pass
        def cancel(self): pass
    monkeypatch.setattr(cw.threading, "Timer", FakeTimer)
    monkeypatch.setattr(aw, "_controller", ctl)
    ctl.set_restore(True)
    ctl.new_window("k::A"); ctl.new_window("k::B")
    wins = list(ctl._wins.values())
    cw._quit_for_update()
    assert all(w.destroyed for w in wins)
    assert any(t.fn is not None for t in timers)          # saida forcada continua armada
    saved = winmgr.load_saved(ctl.data_dir)
    assert {w["key"] for w in saved["windows"] if not w["primary"]} == {"k::A", "k::B"}   # voltam depois da atualizacao
