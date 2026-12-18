# -*- coding: utf-8 -*-
"""P10.1.4 — assistente de primeiro uso, base padrão, pasta padrão, sincronização Git simplificada e conflitos.

Rodar:  python -m pytest test_p10_1_4_onboarding.py -q
Repositórios descartáveis e remotes locais (bare). Nenhuma chamada real de IA nem de rede.
"""
import asyncio
import os
import subprocess
import sys

import pytest

from cw.obrain import claude_cli, kb, paths
from cw.obrain import engine as eng
from cw.obrain import service as svcmod
from cw.obrain import sync as osync
from cw.obrain.claude_cli import TurnResult
from cw.obrain.git import GitError
from cw.obrain.store import GLOBAL_KEY

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "fake_claude.py")


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def git(cwd, *a, check=True):
    r = subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "init.defaultBranch=main", *a], cwd=str(cwd),
                       capture_output=True, text=True)
    if check and r.returncode:
        raise AssertionError(r.stderr)
    return r.stdout


class StubEngine(eng.Engine):
    """Motor de conflito simulado (sem ferramentas): devolve o texto configurado."""
    id, label, streaming = "claude", "Claude", True

    def __init__(self, text="", ok=True, code=""):
        self.text, self.ok, self.code, self.calls = text, ok, code, []

    def workdir(self, b):
        return "."

    async def stream_turn(self, **kw):
        self.calls.append(kw)
        return TurnResult(self.ok, text=self.text, code=self.code, message="indisponível" if not self.ok else "", retryable=not self.ok)


@pytest.fixture
def svc(tmp_path):
    reg = eng.Registry()
    reg.register(claude_cli.ClaudeCliSessionEngine(lambda: [sys.executable, FAKE], lambda: dict(os.environ), str(tmp_path / "wd")))
    s = svcmod.BrainService(str(tmp_path / "data"), reg, norm=lambda p: os.path.normcase(os.path.abspath(p)))
    s.events = []
    s.set_emit(s.events.append)
    return s


# ───────────────────────── pasta padrão ─────────────────────────
def test_pasta_padrao_usa_documentos_do_usuario_e_fallback(tmp_path):
    home = tmp_path / "home"
    (home / "Documents").mkdir(parents=True)
    d = paths.default_brain_dir(str(home))
    assert d.endswith(os.path.join("Orbita", "Brain")) and "Documents" in d or sys.platform.startswith("win")
    assert str(home) in d or sys.platform.startswith("win")
    # sem Documents → pasta pessoal (fallback seguro), nunca caminho fixo
    h2 = tmp_path / "semdocs"
    h2.mkdir()
    if not sys.platform.startswith("win"):
        assert paths.documents_dir(str(h2)) == str(h2)
    assert "mlute" not in paths.SUBDIR


def test_destino_dentro_do_app_ou_dados_e_recusado(tmp_path):
    data, app = tmp_path / "data", tmp_path / "app"
    data.mkdir()
    app.mkdir()
    assert paths.forbidden_location(str(data / "x"), data_dir=str(data), app_dir=str(app))
    assert paths.forbidden_location(str(app / "Brain"), data_dir=str(data), app_dir=str(app))
    assert not paths.forbidden_location(str(tmp_path / "docs" / "Brain"), data_dir=str(data), app_dir=str(app))


def test_check_target_situacoes(tmp_path):
    assert paths.check_target(str(tmp_path / "novo" / "x"))["can_create"]
    f = tmp_path / "arq"
    f.write_text("x")
    assert paths.check_target(str(f))["error"]
    d = tmp_path / "cheia"
    d.mkdir()
    (d / "a.md").write_text("x")
    t = paths.check_target(str(d))
    assert t["is_dir"] and not t["empty"] and t["entries"] == 1 and t["writable"]


# ───────────────────────── assistente / associação ─────────────────────────
def test_assistente_cria_pasta_so_com_confirmacao_e_associa_sem_perder_conversa(svc, tmp_path):
    proj = str(tmp_path / "clube-da-fala")
    os.makedirs(proj)
    cv0 = svc.open_conversation(svc.norm(proj), "Clube")
    assert cv0["linked"] is False and cv0["suggestion"] is None and cv0["has_bases"] is False
    run(svc.start_run(cv0["conversation"]["id"], "antes de associar", wait=True))
    dest = str(tmp_path / "Docs" / "Orbita" / "Brain")
    with pytest.raises(svcmod.ServiceError) as ex:
        run(svc.setup_apply(project_path=proj, mode="new", path=dest, name="Meu Brain"))
    assert ex.value.code == "needs_confirmation" and not os.path.exists(dest)
    r = run(svc.setup_apply(project_path=proj, mode="new", path=dest, name="Meu Brain", create=True))
    assert r["created_dir"] and r["link"]["project_id"] == "clube-da-fala" and kb.is_kb(dest)
    cv1 = svc.open_conversation(svc.norm(proj), "Clube")
    assert cv1["linked"] is True and cv1["link"]["base"]["name"] == "Meu Brain"
    assert cv1["conversation"]["id"] == cv0["conversation"]["id"]                       # conversa preservada
    assert any(m["content"] == "antes de associar" for m in cv1["messages"])
    assert any(e.get("event") == "config" and e.get("linked") for e in svc.events)       # todas as janelas são avisadas
    assert svc.load_cfg()["default_base_id"] == r["base"]["id"]                          # 1ª base vira padrão


def test_pasta_existente_com_git_e_obsidian_e_preservada(svc, tmp_path):
    root = tmp_path / "vault"
    os.makedirs(root / ".obsidian")
    (root / ".obsidian" / "app.json").write_text("{}")
    (root / "nota.md").write_text("MINHA NOTA")
    git(root, "init")
    proj = str(tmp_path / "p1")
    os.makedirs(proj)
    r = run(svc.setup_apply(project_path=proj, mode="folder", path=str(root), name="Vault"))
    assert (root / "nota.md").read_text() == "MINHA NOTA" and (root / ".obsidian" / "app.json").read_text() == "{}"
    assert (root / ".git").is_dir() and r["link"]
    # repetir não cria outra base nem muda nada (idempotente)
    r2 = run(svc.setup_apply(project_path=proj, mode="folder", path=str(root), name="Vault"))
    assert r2["base"]["id"] == r["base"]["id"] and len(svc.load_cfg()["bases"]) == 1


def test_base_padrao_sugere_mas_nunca_associa_sozinha(svc, tmp_path):
    root = tmp_path / "corp"
    p1, p2 = str(tmp_path / "p1"), str(tmp_path / "Meu Projeto 2")
    os.makedirs(p1)
    os.makedirs(p2)
    run(svc.setup_apply(project_path=p1, mode="new", path=str(root), name="Corp", scope="corporate", create=True))
    cv = svc.open_conversation(svc.norm(p2), "P2")
    assert cv["linked"] is False                                       # NÃO associou sozinho
    s = cv["suggestion"]
    assert s["base"]["name"] == "Corp" and s["project_id"] == "meu-projeto-2" and s["needs_scope_confirmation"] is True
    # dois projetos com o mesmo nome de pasta ganham ids distintos na mesma base
    other = str(tmp_path / "x" / "p1")
    os.makedirs(other)
    assert svc.suggest_project_id(other, s["base"]["id"]) == "p1-2"
    # confirmar explicitamente
    run(svc.setup_apply(project_path=p2, mode="registered", base_id=s["base"]["id"], project_id=s["project_id"]))
    assert svc.open_conversation(svc.norm(p2))["linked"] is True


def test_isolamento_entre_bases(svc, tmp_path):
    a, b = tmp_path / "A", tmp_path / "B"
    pa, pb = str(tmp_path / "pa"), str(tmp_path / "pb")
    os.makedirs(pa)
    os.makedirs(pb)
    run(svc.setup_apply(project_path=pa, mode="new", path=str(a), name="A", create=True, use_global=False))
    run(svc.setup_apply(project_path=pb, mode="new", path=str(b), name="B", create=True, use_global=False))
    kb.write_doc(str(a), "projects/pa/CONTEXT.md", "SEGREDO-DA-BASE-A cliente alfa\n", overwrite=True)
    mem, chunks = svc._retrieve(svc.norm(pb), "SEGREDO-DA-BASE-A")
    assert not any("SEGREDO-DA-BASE-A" in c["text"] for c in chunks)
    mem, chunks = svc._retrieve(svc.norm(pa), "SEGREDO-DA-BASE-A")
    assert any("SEGREDO-DA-BASE-A" in c["text"] for c in chunks)


def test_destino_proibido_e_clone_invalido(svc, tmp_path):
    with pytest.raises(svcmod.ServiceError) as ex:
        run(svc.setup_apply(project_path=None, mode="new", path=os.path.join(svc.dir, "meuBrain"), create=True))
    assert ex.value.code in ("bad_location", "bad_path")
    with pytest.raises(svcmod.ServiceError):
        run(svc.setup_apply(project_path=None, mode="clone", path=str(tmp_path / "c"), clone_url="ftp://x/y"))


# ───────────────────────── Git: sincronização simplificada ─────────────────────────
@pytest.fixture
def kbrepo(svc, tmp_path):
    """Base com Git, remote bare VAZIO e branch 'trunk' (não 'main')."""
    bare = tmp_path / "remote.git"
    git(tmp_path, "init", "--bare", "-b", "trunk", str(bare))
    root = tmp_path / "brain"
    proj = str(tmp_path / "proj")
    os.makedirs(proj)
    r = run(svc.setup_apply(project_path=proj, mode="new", path=str(root), name="Brain", create=True))
    git(root, "init", "-b", "trunk")
    git(root, "remote", "add", "origin", str(bare))
    return svc, r["base"]["id"], root, bare, tmp_path


def test_primeiro_push_em_remoto_vazio_com_upstream_e_branch_diferente(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    p = run(svc.sync_plan(bid, fetch=False))
    assert p["state"] == "no_upstream" and p["first_push"] and p["branch"] == "trunk" and not p["has_commits"]
    with pytest.raises(GitError) as ex:
        run(svc.sync_run(bid, files=None, message=None, confirm=False, push=True))
    assert ex.value.code == "needs_confirmation"
    r = run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))
    assert r["ok"] and r["pushed"] and r["plan"]["upstream"] == "origin/trunk" and r["plan"]["state"] == "clean"
    assert git(bare, "log", "--format=%s", "-1", "trunk").strip().startswith("docs(brain)")
    assert svc.load_cfg()["last_sync"][bid]
    again = run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))     # sem alterações: nada a fazer
    assert again["ok"] and not again["pushed"]


def test_arquivos_sensiveis_nunca_sao_enviados(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    (root / ".env").write_text("X=1")
    (root / "brain.sqlite3").write_bytes(b"x")
    (root / "backup.enc").write_bytes(b"x")
    (root / "global" / "SECRETS.md").write_text("senha = hunter2hunter2\n")
    (root / ".obsidian").mkdir(exist_ok=True)
    (root / ".obsidian" / "workspace.json").write_text("{}")
    (root / "global" / "OK.md").write_text("# ok\n")
    p = run(svc.sync_plan(bid, fetch=False))
    assert [e["path"] for e in p["eligible"]] == ["global/OK.md"]
    ex = {e["path"] for e in p["excluded"]}
    assert {"backup.enc", "global/SECRETS.md"} <= ex            # .env/.sqlite3/workspace já são ignorados pelo .gitignore da base
    with pytest.raises(GitError) as e1:                                              # nem escolhendo à mão
        run(svc.sync_run(bid, files=[".env"], message="x", confirm=True, push=True))
    assert e1.value.code == "not_eligible"
    run(svc.sync_run(bid, files=None, message="docs: ok", confirm=True, push=True))
    assert git(bare, "show", "--name-only", "--format=", "trunk").split() == ["global/OK.md"]


def test_alteracoes_staged_de_terceiros_nao_entram(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    (root / "global" / "A.md").write_text("a\n")
    (root / "global" / "B.md").write_text("b\n")
    git(root, "add", "global/B.md")                                                  # alguém deixou B staged
    run(svc.sync_run(bid, files=["global/A.md"], message="docs: a", confirm=True, push=True))
    assert git(bare, "show", "--name-only", "--format=", "trunk").split() == ["global/A.md"]
    assert "global/B.md" in git(root, "diff", "--cached", "--name-only")


def test_receber_atualizacoes_remotas_e_divergencia_sem_conflito(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / "global" / "COLEGA.md").write_text("do colega\n")
    git(other, "add", "-A")
    git(other, "commit", "-m", "colega")
    git(other, "push")
    r = run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))     # só recebe
    assert (root / "global" / "COLEGA.md").exists() and r["ok"]
    (other / "global" / "C2.md").write_text("c2\n")
    git(other, "add", "-A")
    git(other, "commit", "-m", "c2")
    git(other, "push")
    (root / "global" / "MEU.md").write_text("meu\n")                                 # divergência: local + remoto novos
    r = run(svc.sync_run(bid, files=None, message="docs: meu", confirm=True, push=True))
    assert r["ok"] and r["pushed"] and (root / "global" / "C2.md").exists()
    assert git(bare, "ls-tree", "-r", "--name-only", "trunk").split().count("global/MEU.md") == 1


def test_conflito_preserva_as_duas_versoes_e_assistente_so_propoe(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    doc = "global/DECISIONS.md"
    (root / doc).write_text("# Decisões\nbase\n")
    run(svc.sync_run(bid, files=None, message="d0", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / doc).write_text("# Decisões\nversao do colega\n")
    git(other, "commit", "-am", "colega")
    git(other, "push")
    (root / doc).write_text("# Decisões\nminha versao\n")
    r = run(svc.sync_run(bid, files=None, message="minha", confirm=True, push=True))
    assert r["ok"] is False and r["code"] == "conflict" and doc in r["conflicts"]
    with pytest.raises(GitError) as ex:                                              # bloqueia novas sincronizações
        run(svc.sync_run(bid, files=None, message="x", confirm=True, push=True))
    assert ex.value.code == "conflict_pending"
    cf = run(svc.conflicts_list(bid))
    f = cf["files"][0]
    assert f["ours"].count("minha versao") == 1 and "versao do colega" in f["theirs"] and "<<<<<<<" in f["working"]
    # assistente (motor simulado, sem ferramentas): só devolve proposta; nada é aplicado nem enviado
    stub = StubEngine("<<<FILE global/DECISIONS.md>>>\n# Decisões\nVersão local: minha versao\nVersão remota: versao do colega\n<<<END>>>\n"
                      "<<<NOTES>>>\n- contradição\n<<<END>>>")
    svc.engines.register(stub)
    a = run(svc.conflicts_assist(bid))
    assert a["ok"] and doc in a["proposals"] and a["requires_review"] and "contradição" in a["notes"]
    assert "<<<<<<<" in (root / doc).read_text()                                    # nada foi aplicado
    assert git(bare, "log", "--format=%s", "-1", "trunk").strip() == "colega"       # nada foi publicado
    assert "tools" not in stub.calls[0] and "Mescle" in stub.calls[0]["prompt"]
    with pytest.raises(GitError) as e2:
        run(svc.conflicts_apply(bid, {doc: a["proposals"][doc]}, False))
    assert e2.value.code == "needs_confirmation"
    with pytest.raises(GitError) as e3:                                             # marcador de conflito é recusado
        run(svc.conflicts_apply(bid, {doc: "<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> o\n"}, True))
    assert e3.value.code == "bad_resolution"
    res = run(svc.conflicts_apply(bid, {doc: a["proposals"][doc]}, True))
    assert res["merged"] and res["structure"]["ok"] and res["plan"]["state"] == "ahead"
    assert git(bare, "log", "--format=%s", "-1", "trunk").strip() == "colega"       # a aplicação também NÃO publica
    r = run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))
    assert r["ok"] and r["pushed"]


def test_assistente_bloqueia_conflito_comercial_e_cancelar_integracao(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    doc = "global/PRICING.md"
    (root / doc).write_text("pricing base\n")
    run(svc.sync_run(bid, files=None, message="p0", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / doc).write_text("pricing 100\n")
    git(other, "commit", "-am", "c")
    git(other, "push")
    (root / doc).write_text("pricing 200\n")
    r = run(svc.sync_run(bid, files=None, message="m", confirm=True, push=True))
    assert r["code"] == "conflict"
    stub = StubEngine("não deve ser chamado")
    svc.engines.register(stub)
    a = run(svc.conflicts_assist(bid))
    assert a["code"] == "needs_human" and doc in a["blocked"] and not stub.calls
    with pytest.raises(GitError):
        run(svc.conflicts_abort(bid, False))
    p = run(svc.conflicts_abort(bid, True))
    assert p["state"] != "conflict" and (root / doc).read_text().strip() == "pricing 200"   # seu commit local ficou


def test_motor_indisponivel_nao_tem_fallback(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    doc = "global/X.md"
    (root / doc).write_text("a\n")
    run(svc.sync_run(bid, files=None, message="a", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / doc).write_text("b\n")
    git(other, "commit", "-am", "b")
    git(other, "push")
    (root / doc).write_text("c\n")
    assert run(svc.sync_run(bid, files=None, message="c", confirm=True, push=True))["code"] == "conflict"
    svc.engines.register(StubEngine("", ok=False, code="usage_limit"))
    with pytest.raises(svcmod.ServiceError) as ex:
        run(svc.conflicts_assist(bid))
    assert ex.value.status == 503 and ex.value.code == "usage_limit"
    assert run(svc.conflicts_list(bid))["files"]                                    # resolução manual continua possível


def test_remoto_ausente_incorreto_e_sem_permissao(kbrepo, tmp_path):
    svc, bid, root, bare, tp = kbrepo
    git(root, "remote", "remove", "origin")
    p = run(svc.sync_plan(bid, fetch=False))
    assert p["state"] == "no_remote"
    r = run(svc.sync_run(bid, files=None, message="local", confirm=True, push=True))      # commit local; envio explica
    assert r["ok"] and not r["pushed"] and any(s["step"] == "enviar" and not s["ok"] for s in r["steps"])
    with pytest.raises(GitError):
        run(svc.git_set_remote(bid, "ftp://x/y", True))
    git(root, "remote", "add", "origin", str(tp / "nao-existe.git"))
    (root / "global" / "N.md").write_text("n\n")
    with pytest.raises(GitError) as ex:
        run(svc.sync_run(bid, files=None, message="n", confirm=True, push=True))
    assert ex.value.code in ("bad_remote", "network", "fetch_failed", "push_failed")


def test_classificacao_de_erros_git():
    c = osync.classify_code
    assert c("fatal: Authentication failed for 'https://x'") == "auth_failed"
    assert c("fatal: could not read Username for 'https://github.com': terminal prompts disabled") == "auth_failed"
    assert c("remote: Permission to a/b.git denied to u. 403") == "permission_denied"
    assert c("fatal: unable to access: Could not resolve host: github.com") == "network"
    assert c("! [rejected] main -> main (non-fast-forward)") == "rejected"
    assert c("*** Please tell me who you are.") == "no_identity"


def test_sync_concorrente_na_mesma_base_responde_busy_e_outra_base_segue_livre(kbrepo):
    svc, bid, root, bare, tp = kbrepo

    async def go():
        lk = svc.base_lock(bid)
        async with lk:
            with pytest.raises(svcmod.ServiceError) as ex:
                await svc.sync_run(bid, files=None, message=None, confirm=True, push=False)
            assert ex.value.status == 409
            assert not svc.base_lock("outra").locked()                               # outras bases não esperam
    run(go())


def test_repositorio_local_sem_remoto_e_url_validada(kbrepo, tmp_path):
    svc, bid, root, bare, tp = kbrepo
    git(root, "remote", "remove", "origin")
    p = run(svc.git_set_remote(bid, "https://github.com/exemplo/base.git", True))
    assert p["remote_url"] == "https://github.com/exemplo/base.git" and p["state"] == "no_upstream"
    with pytest.raises(GitError) as ex:                                              # nunca troca um remote existente
        run(svc.git_set_remote(bid, "https://github.com/outro/base.git", True))
    assert ex.value.code == "remote_exists"


def test_inicializar_repo_local_nao_sobrescreve(svc, tmp_path):
    root = tmp_path / "semgit"
    r = run(svc.setup_apply(project_path=None, mode="new", path=str(root), name="S", create=True))
    bid = r["base"]["id"]
    assert not run(svc.sync_plan(bid, fetch=False))["is_repo"]
    (root / ".gitignore").write_text("MEU\n")
    p = run(svc.git_init_local(bid, True))
    assert p["is_repo"] and (root / ".gitignore").read_text() == "MEU\n"


# ───────────────────────── agrupamento por projeto (migração única) ─────────────────────────
def test_agrupamento_por_projeto_padrao_e_migracao_unica(tmp_path):
    import shutil
    node = shutil.which("node")
    if not node:
        pytest.skip("node nao instalado")
    mod = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "src", "hooks", "groupByProjectPref.js")
    script = r"""
import { pathToFileURL } from 'node:url'
const m = await import(pathToFileURL(process.argv[1]).href)
const mk = (init = {}) => { const d = { ...init }; return { d, getItem: k => (k in d ? d[k] : null), setItem: (k, v) => { d[k] = String(v) } } }
const out = {}
let s = mk(); out.nova = m.readGroupByProject(s); out.nova_marker = s.d[m.MIGRATED_KEY]
s = mk({ 'group-by-project': '0' }); out.mig_off = m.readGroupByProject(s)            // instalação antiga desligada → liga UMA vez
s.setItem('group-by-project', '0'); out.depois_desliga = m.readGroupByProject(s)      // usuário desliga depois → respeitado
for (let i = 0; i < 3; i++) m.readGroupByProject(s)
out.nao_reativa = s.d['group-by-project']
s = mk({ 'group-by-project': '1' }); out.mig_on = m.readGroupByProject(s)
const bad = { getItem() { throw new Error('x') }, setItem() { throw new Error('x') } }; out.sem_storage = m.readGroupByProject(bad)
console.log(JSON.stringify(out))
"""
    r = subprocess.run([node, "--input-type=module", "-e", script, mod], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    import json
    o = json.loads(r.stdout.strip().splitlines()[-1])
    assert o == {"nova": True, "nova_marker": "1", "mig_off": True, "depois_desliga": False, "nao_reativa": "0", "mig_on": True,
                 "sem_storage": True}


def test_fonte_markdown_do_brain_reutiliza_renderizador_e_bloqueia_html_e_links():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend", "src", "components", "obrain", "BrainMarkdown.jsx"), encoding="utf-8").read()
    assert "makeMdComponents" in src and "remarkGfm" in src
    assert "from 'rehype" not in src and "dangerouslySetInnerHTML" not in src
    assert "SAFE_HREF" in src and "javascript" not in src.split("SAFE_HREF")[1].split("\n")[0].lower()


# ───────────────────────── HTTP (autorização e fluxo completo) ─────────────────────────
from test_p10_1_1_persistent import http  # noqa: E402,F401  (fixture com servidor real, CLI falso e dados descartáveis)

ORIGIN = "http://testserver"


def test_http_rotas_novas_exigem_login_e_origem_e_projeto_permitido(http, tmp_path):
    anon = http.client(cookie=False)
    for m, path in (("get", "/api/obrain/setup/defaults"), ("post", "/api/obrain/setup/apply"), ("get", "/api/obrain/sync/plan?base=x"),
                    ("post", "/api/obrain/sync/run"), ("post", "/api/obrain/conflicts/apply"), ("post", "/api/obrain/git/remote")):
        r = getattr(anon, m)(path)
        assert r.status_code in (401, 403), path
    c = http.client(origin="http://evil.example")
    assert c.post("/api/obrain/setup/apply", json={"mode": "new"}).status_code == 403          # origem inválida
    c = http.client(origin=ORIGIN)
    r = c.post("/api/obrain/setup/apply", json={"mode": "new", "project_path": str(tmp_path.parent / "fora"), "path": str(tmp_path / "b")})
    assert r.status_code == 403 and r.json()["code"] == "bad_project"                         # projeto desconhecido


def test_http_fluxo_completo_assistente_sync_e_primeira_publicacao(http, tmp_path):
    c = http.client(origin=ORIGIN)
    d = c.get("/api/obrain/setup/defaults", params={"project": http.pa}).json()
    assert d["ok"] and d["default_path"].replace("\\", "/").endswith("Orbita/Brain") and d["suggested_project_id"] == "charlote"
    assert not c.get("/api/obrain/conversation", params={"project": http.pa}).json()["linked"]
    dest = str(tmp_path / "Brain")
    r = c.post("/api/obrain/setup/apply", json={"mode": "new", "project_path": http.pa, "path": dest, "name": "B", "create": True})
    assert r.status_code == 200 and r.json()["link"]["project_id"] == "charlote"
    cv = c.get("/api/obrain/conversation", params={"project": http.pa}).json()
    assert cv["linked"] and cv["link"]["base"]["name"] == "B" and cv["suggestion"] is None
    bid = r.json()["base"]["id"]
    bare = tmp_path / "r.git"
    git(tmp_path, "init", "--bare", "-b", "develop", str(bare))
    p = c.get("/api/obrain/sync/plan", params={"base": bid, "fetch": 0}).json()
    assert p["state"] == "not_repo"
    assert c.post("/api/obrain/git/init", json={"base": bid, "confirm": True}).json()["state"] == "no_remote"
    assert c.post("/api/obrain/git/remote", json={"base": bid, "url": "ftp://x/y", "confirm": True}).status_code == 400
    git(dest, "remote", "add", "origin", str(bare))
    git(dest, "checkout", "-b", "develop", check=False)
    r = c.post("/api/obrain/sync/run", json={"base": bid, "confirm": False, "push": True})
    assert r.status_code == 400 and r.json()["code"] == "needs_confirmation"
    r = c.post("/api/obrain/sync/run", json={"base": bid, "confirm": True, "push": True}).json()
    assert r["ok"] and r["pushed"] and r["plan"]["upstream"] == "origin/develop"
    h = c.get("/api/obrain/git/history", params={"base": bid}).json()["history"]
    assert h and h[0]["subject"].startswith("docs(brain)")
    cf = c.get("/api/obrain/conflicts", params={"base": bid}).json()
    assert cf["ok"] and cf["files"] == []
    assert c.post("/api/obrain/conflicts/apply", json={"base": bid, "resolutions": {"x.md": "ok"}, "confirm": True}).status_code == 400


def test_associacao_persiste_e_sobrevive_a_reinicio_e_rekey(svc, tmp_path):
    p_old, p_new = str(tmp_path / "pc-a" / "meu"), str(tmp_path / "pc-b" / "meu")
    os.makedirs(p_old)
    run(svc.setup_apply(project_path=p_old, mode="new", path=str(tmp_path / "B"), name="B", create=True))
    svc2 = svcmod.BrainService(os.path.dirname(svc.dir), svc.engines, norm=svc.norm)           # "reabriu" o app
    assert svc2.open_conversation(svc2.norm(p_old))["linked"] is True
    cid = svc2.open_conversation(svc2.norm(p_old))["conversation"]["id"]
    svc2.rekey_project(p_old, p_new)                                                            # mudou de computador/caminho
    cv = svc2.open_conversation(svc2.norm(p_new))
    assert cv["linked"] is True and cv["conversation"]["id"] == cid and cv["link"]["project_id"] == "meu"


def test_motivos_de_exclusao_sem_gitignore(tmp_path):
    (tmp_path / ".env").write_text("A=1")
    (tmp_path / "dump.sqlite3").write_bytes(b"x")
    (tmp_path / "x.log").write_text("l")
    (tmp_path / "chave.pem").write_text("k")
    (tmp_path / "backups").mkdir()
    (tmp_path / "backups" / "a.md").write_text("b")
    (tmp_path / "ok.md").write_text("# ok")
    (tmp_path / "tok.md").write_text("token = ghp_abcdefghijklmnopqrstuvwxyz0123456789ABCD\n")
    for rel in (".env", "dump.sqlite3", "x.log", "chave.pem", "backups/a.md", "tok.md"):
        assert osync._reason(str(tmp_path), rel, "??"), rel
    assert osync._reason(str(tmp_path), "ok.md", "??") == ""
    assert osync._reason(str(tmp_path), "ok.md", "UU") == "em conflito"


def test_cancelar_sincronizacao_libera_a_trava_e_nao_corrompe_o_repositorio(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    (root / "global" / "N.md").write_text("n\n")

    async def go():
        t = asyncio.ensure_future(svc.sync_run(bid, files=None, message="n", confirm=True, push=True))
        await asyncio.sleep(0.05)
        t.cancel()
        try:
            await t
        except asyncio.CancelledError:
            pass
        assert not svc.base_lock(bid).locked()                    # trava liberada
        return await svc.sync_plan(bid, fetch=False)
    p = run(go())
    assert p["state"] != "conflict" and not p["merge_in_progress"]
    assert git(root, "fsck", "--no-progress", check=False) is not None
    r = run(svc.sync_run(bid, files=None, message="n", confirm=True, push=True))     # e a próxima tentativa termina normalmente
    assert r["ok"]
    assert git(bare, "ls-tree", "-r", "--name-only", "develop" if False else "trunk").split().count("global/N.md") == 1


# ───────────────────────── P10.1.5 — revisão de segurança da sincronização ─────────────────────────
def _conflito(svc, bid, root, bare, tp, doc="global/DOC.md"):
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    (root / doc).write_text("base\n")
    run(svc.sync_run(bid, files=None, message="d0", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / doc).write_text("remota\n")
    git(other, "commit", "-am", "colega")
    git(other, "push")
    (root / doc).write_text("local\n")
    assert run(svc.sync_run(bid, files=None, message="minha", confirm=True, push=True))["code"] == "conflict"
    return doc, other


def test_app_fechado_no_meio_da_integracao_recupera_e_cancelar_preserva_dados(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    doc, other = _conflito(svc, bid, root, bare, tp)
    (root / "global" / "RASCUNHO.md").write_text("trabalho nao commitado\n")             # arquivo local fora do merge
    svc2 = svcmod.BrainService(os.path.dirname(svc.dir), svc.engines, norm=svc.norm)     # "reabriu" o Órbita com o merge pendente
    p = run(svc2.sync_plan(bid, fetch=False))
    assert p["state"] == "conflict" and p["merge_in_progress"] and doc in p["conflicts"]
    assert run(svc2.conflicts_list(bid))["files"][0]["ours"].strip() == "local"
    p = run(svc2.conflicts_abort(bid, True))
    assert p["state"] != "conflict" and (root / doc).read_text().strip() == "local"       # commit local preservado
    assert (root / "global" / "RASCUNHO.md").read_text() == "trabalho nao commitado\n"   # nada local foi descartado
    assert git(root, "fsck", "--no-progress", check=False) is not None


def test_alteracao_externa_durante_a_sincronizacao_nao_e_descartada(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    (root / "global" / "A.md").write_text("a\n")
    plan = run(svc.sync_plan(bid, fetch=False))
    assert [e["path"] for e in plan["eligible"]] == ["global/A.md"]
    (root / "global" / "OBSIDIAN.md").write_text("criado no Obsidian depois do resumo\n")    # edição externa após o resumo
    run(svc.sync_run(bid, files=["global/A.md"], message="docs: a", confirm=True, push=True))
    assert git(bare, "show", "--name-only", "--format=", "trunk").split() == ["global/A.md"]   # só o que foi revisado
    assert (root / "global" / "OBSIDIAN.md").read_text().startswith("criado no Obsidian")       # e o novo arquivo continua lá
    assert [e["path"] for e in run(svc.sync_plan(bid, fetch=False))["eligible"]] == ["global/OBSIDIAN.md"]


def test_receber_nao_sobrescreve_arquivo_local_nao_enviavel(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / "global" / "X.md").write_text("do colega\n")
    git(other, "add", "-A")
    git(other, "commit", "-m", "x")
    git(other, "push")
    (root / "global" / "X.md").write_text("senha = hunter2hunter2\n")                  # local, com segredo → excluído do envio
    with pytest.raises(GitError) as ex:
        run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))
    assert ex.value.code == "pull_blocked"
    assert (root / "global" / "X.md").read_text() == "senha = hunter2hunter2\n"        # o arquivo local ficou intacto


def test_historico_divergente_do_remoto_nunca_e_sobrescrito(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    other = tp / "colega"
    git(tp, "clone", str(bare), str(other))
    (other / "global" / "C.md").write_text("c\n")
    git(other, "add", "-A")
    git(other, "commit", "-m", "do colega")
    git(other, "push")
    colega_sha = git(other, "rev-parse", "HEAD").strip()
    (root / "global" / "L.md").write_text("l\n")
    run(svc.sync_run(bid, files=None, message="local", confirm=True, push=True))
    assert git(bare, "merge-base", "--is-ancestor", colega_sha, "trunk", check=False) == ""        # commit do colega segue no histórico
    assert subprocess.run(["git", "merge-base", "--is-ancestor", colega_sha, "trunk"], cwd=str(bare)).returncode == 0
    src = open(osync.__file__, encoding="utf-8").read() + open(os.path.join(os.path.dirname(osync.__file__), "git.py"), encoding="utf-8").read()
    for bad in ('"--force"', '"-f"', '"--hard"', '"reset"', '"stash"', '"--force-with-lease"', '"rebase"'):
        assert bad not in src, bad                      # nenhum argumento destrutivo é passado ao git


def test_push_interrompido_mantem_commit_local_e_tenta_de_novo(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    run(svc.sync_run(bid, files=None, message="init", confirm=True, push=True))
    hook = bare / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'bloqueado' >&2\nexit 1\n")
    hook.chmod(0o755)          # P10.1.6: em Linux/macOS o hook só roda se for executável (o teste só era exercitado no Windows)
    (root / "global" / "P.md").write_text("p\n")
    with pytest.raises(GitError):
        run(svc.sync_run(bid, files=None, message="docs: p", confirm=True, push=True))
    p = run(svc.sync_plan(bid, fetch=False))
    assert p["ahead"] == 1 and p["n_changes"] == 0                                    # commit ficou salvo localmente
    hook.unlink()
    r = run(svc.sync_run(bid, files=None, message=None, confirm=True, push=True))
    assert r["ok"] and r["pushed"] and r["plan"]["ahead"] == 0


def test_resolucao_assistida_nao_recebe_ferramentas_nem_arquivos(kbrepo):
    svc, bid, root, bare, tp = kbrepo
    doc, other = _conflito(svc, bid, root, bare, tp)
    stub = StubEngine("<<<FILE global/DOC.md>>>\nlocal e remota\n<<<END>>>\n<<<FILE ../../fora.md>>>\nx\n<<<END>>>")
    svc.engines.register(stub)
    a = run(svc.conflicts_assist(bid))
    assert list(a["proposals"]) == [doc]                                              # arquivo fora do pedido é ignorado
    kw = stub.calls[0]
    assert kw["resume"] is False and kw["brain_id"].startswith("conflict-")           # sessão própria, nunca a do Brain
    assert "NÃO tem ferramentas" in kw["system"].replace("não", "NÃO") or "NÃO tem ferramentas" in kw["system"]
    assert (root / doc).read_text().count("<<<<<<<") == 1                             # nada aplicado automaticamente


def test_pasta_dentro_de_servico_de_sincronizacao_e_sinalizada_sem_mover_nada(tmp_path):
    assert paths.is_synced_folder(r"C:\Users\x\OneDrive\Documentos\Orbita\Brain")
    assert paths.is_synced_folder("/Users/x/Library/Mobile Documents/com~apple~CloudDocs/Brain")
    assert paths.is_synced_folder("/home/x/Dropbox/Brain")
    assert not paths.is_synced_folder(r"C:\Users\x\Documents\Orbita\Brain")
    d = tmp_path / "OneDrive" / "Docs" / "Brain"
    t = paths.check_target(str(d))
    assert t["synced_folder"] and not d.exists()                    # só avisa: nada é criado nem movido
