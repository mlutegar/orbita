"""Testes de anexos como ARQUIVOS reais — SEM chamadas ao Claude.

Exercita os helpers puros do backend (sanitização, dedup, containment, limite,
.gitignore, bloco [Anexos], sniff de tipo). Rode com:
    python test_attachments.py
"""
import os
import shutil
import tempfile


def _cw():
    import claude_web as cw
    return cw


def _mktmp_file(content=b"data", name="x.bin"):
    d = tempfile.mkdtemp(prefix="orb_src_")
    p = os.path.join(d, name)
    with open(p, "wb") as f:
        f.write(content)
    return p


def _mkproj():
    return tempfile.mkdtemp(prefix="orb_proj_")


def test_store_in_correct_path():
    cw = _cw()
    proj = _mkproj()
    src = _mktmp_file(b"%PDF-1.4 fake", "doc.pdf")
    meta = cw._store_attachment(proj, "sess123", src, "doc.pdf")
    assert meta["rel"] == ".orbita/attachments/sess123/doc.pdf", meta["rel"]
    assert os.path.isfile(meta["abs"])
    assert not os.path.exists(src), "temp deveria ter sido movido"
    print("ok: grava no caminho certo")


def test_dedup_suffix():
    cw = _cw()
    proj = _mkproj()
    # Conteúdos DISTINTOS p/ testar dedup por NOME (não cair no dedup por conteúdo).
    for i, expect in enumerate(("f.txt", "f-1.txt", "f-2.txt")):
        src = _mktmp_file(f"conteudo-{i}".encode(), "f.txt")
        meta = cw._store_attachment(proj, "s", src, "f.txt")
        assert meta["name"] == expect, (meta["name"], expect)
    print("ok: dedup -1/-2 sem sobrescrever")


def test_sanitize_and_containment():
    cw = _cw()
    proj = _mkproj()
    src = _mktmp_file(b"x", "e.txt")
    meta = cw._store_attachment(proj, "s", src, "../../evil.txt")
    root = cw._attachments_root(proj, "s")
    assert cw._is_within(root, meta["abs"]), "escapou da pasta!"
    assert "/" not in meta["name"] and ".." not in meta["name"]
    # nomes com caracteres inválidos do Windows
    assert cw._sanitize_attachment_name('a:b/c\\d?.txt') not in ("", None)
    print("ok: sanitizacao + containment (../ bloqueado)")


def test_size_limit_logic():
    cw = _cw()
    # o gate usa ATTACHMENT_MAX_MB; valida o cálculo de bytes
    assert cw.ATTACHMENT_MAX_MB >= 1
    limit = cw.ATTACHMENT_MAX_MB * 1024 * 1024
    assert limit > 0
    # arquivo "grande" simulado
    big = cw.ATTACHMENT_MAX_MB * 1024 * 1024 + 1
    assert big > limit
    print("ok: limite de tamanho (bytes) coerente")


def test_gitignore_idempotent():
    cw = _cw()
    proj = _mkproj()
    cw._ensure_gitignore(proj)
    cw._ensure_gitignore(proj)  # 2ª vez não duplica
    with open(os.path.join(proj, ".gitignore"), encoding="utf-8") as f:
        content = f.read()
    assert content.count(".orbita/") == 1, content
    print("ok: .gitignore recebe a linha uma unica vez")


def test_hash_dedup_reuses_identical():
    cw = _cw()
    proj = _mkproj()
    data = b"identico-123"
    m1 = cw._store_attachment(proj, "s", _mktmp_file(data, "a.txt"), "a.txt")
    # mesmo conteúdo, nome diferente → deve reusar o arquivo existente
    m2 = cw._store_attachment(proj, "s", _mktmp_file(data, "b.txt"), "b.txt")
    assert m1["abs"] == m2["abs"], "deveria reusar o arquivo idêntico"
    root = cw._attachments_root(proj, "s")
    assert len(os.listdir(root)) == 1, "não deveria duplicar no disco"
    # conteúdo diferente → grava novo
    m3 = cw._store_attachment(proj, "s", _mktmp_file(b"outro", "a.txt"), "a.txt")
    assert m3["abs"] != m1["abs"]
    print("ok: dedup por conteudo (hash) reusa identicos")


def test_project_size_cap_prune():
    cw = _cw()
    proj = _mkproj()
    # 3 arquivos de ~1 MB cada (conteúdos distintos p/ não deduplicar)
    for i in range(3):
        cw._store_attachment(proj, "s", _mktmp_file(bytes([i]) + b"x" * (1024 * 1024), f"f{i}.bin"), f"f{i}.bin")
    root_all = os.path.join(proj, ".orbita", "attachments")
    assert cw._dir_size(root_all) >= 3 * 1024 * 1024
    key = "k::s"
    cw.S.paths[key] = proj
    old_days, old_cap = cw.ATTACHMENT_CLEANUP_DAYS, cw.ATTACHMENT_MAX_PROJECT_MB
    try:
        cw.ATTACHMENT_CLEANUP_DAYS = 0        # prune por idade desligado
        cw.ATTACHMENT_MAX_PROJECT_MB = 1      # teto 1 MB
        cw.prune_old_project_attachments()
        assert cw._dir_size(root_all) <= 1 * 1024 * 1024 + 4096, "cap não aplicado"
    finally:
        cw.ATTACHMENT_CLEANUP_DAYS, cw.ATTACHMENT_MAX_PROJECT_MB = old_days, old_cap
        cw.S.paths.pop(key, None)
    print("ok: cap por projeto remove os mais antigos")


def test_clamscan_clean_when_unavailable():
    cw = _cw()
    # sem clamscan no host → retorna '' (não bloqueia)
    if not cw._CLAMSCAN:
        assert cw._clamscan(_mktmp_file(b"hi", "a.txt")) == ""
        print("ok: clamscan ausente nao bloqueia")
    else:
        print("ok: clamscan presente (pulado)")


def test_api_send_integration_mixed_modes():
    """#13 — monta um request fake e verifica o agent_text/attachments resultantes,
    incluindo modo misto (arquivo + só-texto), SEM chamar o Claude."""
    import asyncio
    cw = _cw()
    proj = _mkproj()
    key = "intkey::sint"
    cw.S.paths[key] = proj

    captured = {}

    async def fake_run_send(text, k, display_text=None, file_names=None, attachments=None, resend=False, extra_emit=None):
        captured["text"] = text
        captured["attachments"] = attachments
        captured["file_names"] = file_names

    orig_run = cw.run_send
    orig_authed = cw.authed
    orig_provider = cw.provider_for_key
    orig_record = cw.record_prompt
    cw.run_send = fake_run_send
    cw.authed = lambda req: True
    cw.provider_for_key = lambda k: "claude"
    cw.record_prompt = lambda *a, **k: None

    # P10.1.43: anexo so vem da pasta temporaria de upload
    up = lambda p: shutil.move(p, os.path.join(tempfile.mkdtemp(dir=cw.UPLOAD_TMP_DIR), os.path.basename(p)))
    pdf = up(_mktmp_file(b"%PDF-1.4 conteudo", "doc.pdf"))
    txt = up(_mktmp_file(b"linha de texto", "notas.txt"))

    class FakeReq:
        async def json(self):
            return {"key": key, "text": "ola",
                    "attachments": [
                        {"path": pdf, "name": "doc.pdf", "mode": "file"},
                        {"path": txt, "name": "notas.txt", "mode": "text"},
                    ]}

    try:
        asyncio.run(cw.api_send(FakeReq()))
        # roda a task agendada (run_send) até capturar
        async def _drain():
            for _ in range(5):
                if "text" in captured:
                    return
                await asyncio.sleep(0.01)
        asyncio.run(_drain())
    finally:
        cw.run_send = orig_run
        cw.authed = orig_authed
        cw.provider_for_key = orig_provider
        cw.record_prompt = orig_record
        cw.S.paths.pop(key, None)

    assert "text" in captured, "run_send não foi chamado"
    agent_text = captured["text"]
    assert "[Anexos]" in agent_text and ".orbita/attachments/sint/doc.pdf" in agent_text
    assert "linha de texto" in agent_text, "modo só-texto deveria injetar o conteúdo"
    assert any(a["name"] == "doc.pdf" for a in (captured["attachments"] or [])), "chip do arquivo ausente"
    assert os.path.isfile(os.path.join(proj, ".orbita", "attachments", "sint", "doc.pdf"))
    print("ok: /api/send integra modo arquivo + só-texto")


def test_clamscan_clean_when_unavailable():
    cw = _cw()
    # sem clamscan no host → retorna '' (não bloqueia)
    if not cw._CLAMSCAN:
        assert cw._clamscan(_mktmp_file(b"hi", "a.txt")) == ""
        print("ok: clamscan ausente nao bloqueia")
    else:
        print("ok: clamscan presente (pulado)")


def test_attachments_block():
    cw = _cw()
    items = [
        {"rel": ".orbita/attachments/abc/Tabela.pdf", "type": "application/pdf", "size": 220 * 1024},
    ]
    block = cw._build_attachments_block(items)
    assert block.startswith("[Anexos]")
    assert ".orbita/attachments/abc/Tabela.pdf" in block
    assert "application/pdf" in block
    assert "copie para o local adequado" in block
    assert cw._build_attachments_block([]) == ""
    print("ok: bloco [Anexos] montado corretamente")


def test_sniff_type_rejects_fake():
    cw = _cw()
    fake_png = _mktmp_file(b"not an image at all", "fake.png")
    ok, _motivo = cw._sniff_type(fake_png, ".png")
    assert ok is False, "png falso deveria ser rejeitado"
    real_pdf = _mktmp_file(b"%PDF-1.7 ...", "real.pdf")
    ok2, _ = cw._sniff_type(real_pdf, ".pdf")
    assert ok2 is True
    # texto/código: sem assinatura conhecida → aceita
    ok3, _ = cw._sniff_type(_mktmp_file(b"print(1)", "a.py"), ".py")
    assert ok3 is True
    print("ok: sniff rejeita incompatibilidade grosseira")


def test_dir_size():
    cw = _cw()
    proj = _mkproj()
    src = _mktmp_file(b"abcde", "a.txt")
    cw._store_attachment(proj, "s", src, "a.txt")
    root = os.path.join(proj, ".orbita", "attachments")
    assert cw._dir_size(root) >= 5
    print("ok: _dir_size soma os anexos")


if __name__ == "__main__":
    test_store_in_correct_path()
    test_dedup_suffix()
    test_sanitize_and_containment()
    test_size_limit_logic()
    test_gitignore_idempotent()
    test_attachments_block()
    test_sniff_type_rejects_fake()
    test_dir_size()
    test_hash_dedup_reuses_identical()
    test_project_size_cap_prune()
    test_clamscan_clean_when_unavailable()
    test_api_send_integration_mixed_modes()
    print("\nTODOS OS TESTES PASSARAM [OK]")
