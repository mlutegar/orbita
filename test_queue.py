"""BUG 2 — fila sincronizada no servidor. SEM chamadas ao Claude.

Rode com:  python test_queue.py
"""
import asyncio
import tempfile

import pytest


@pytest.fixture(autouse=True)
def _restaura_claude_web():
    """Estes testes trocam authed/run_send/provider_for_key… por atribuição direta em claude_web. Sem restaurar, o resto da suíte
    herdava `authed = lambda: True` e afins (falsos resultados em testes de segurança e em test_sessions)."""
    import claude_web as cw
    snap = dict(vars(cw))
    queues = dict(cw.S.queues)
    qfile = cw.QUEUES_FILE
    yield
    for k, v in snap.items():
        if vars(cw).get(k) is not v:
            setattr(cw, k, v)
    cw.QUEUES_FILE = qfile
    cw.S.queues.clear()
    cw.S.queues.update(queues)


def _cw():
    import claude_web as cw
    cw.QUEUES_FILE = tempfile.mktemp(prefix="orb_queues_", suffix=".json")
    cw.S.queues.clear()
    return cw


class FakeReq:
    def __init__(self, body):
        self._body = body
    async def json(self):
        return self._body


def test_add_remove_reorder_sync_between_devices():
    cw = _cw()
    cw.authed = lambda r: True
    key = "proj::sq1"
    # dois "dispositivos" = dois subscribers SSE
    q1, q2 = asyncio.Queue(), asyncio.Queue()
    cw.S.subscribers = {q1, q2}

    async def run():
        await cw.api_queue_add(FakeReq({"key": key, "text": "um", "device": "pc"}))
        await cw.api_queue_add(FakeReq({"key": key, "text": "dois", "device": "pc"}))
        # ambos os dispositivos receberam eventos "queue"
        assert not q1.empty() and not q2.empty(), "broadcast não chegou aos 2 dispositivos"
        q = cw.S.queues[key]
        assert [x["text"] for x in q] == ["um", "dois"]
        # reordena
        await cw.api_queue_reorder(FakeReq({"key": key, "order": [q[1]["id"], q[0]["id"]]}))
        assert [x["text"] for x in cw.S.queues[key]] == ["dois", "um"]
        # remove
        rid = cw.S.queues[key][0]["id"]
        await cw.api_queue_remove(FakeReq({"key": key, "id": rid}))
        assert [x["text"] for x in cw.S.queues[key]] == ["um"]
    asyncio.run(run())
    print("ok: add/remove/reorder refletem (broadcast p/ 2 dispositivos)")


def test_atomic_send_no_duplicate():
    cw = _cw()
    cw.authed = lambda r: True
    cw.provider_for_key = lambda k: "claude"
    sends = []
    async def fake_run_send(text, key, display_text=None, file_names=None, attachments=None, extra_emit=None):
        sends.append(text)
    cw.run_send = fake_run_send
    key = "proj::sq2"
    cw.S.paths[key] = tempfile.mkdtemp()
    cw.S.subscribers = set()

    async def run():
        r = await cw.api_queue_add(FakeReq({"key": key, "text": "unico"}))
        item_id = r.body and None  # not used
        item_id = cw.S.queues[key][0]["id"]
        # dois dispositivos tentam enviar o MESMO item ao mesmo tempo
        res = await asyncio.gather(
            cw.api_queue_send(FakeReq({"key": key, "id": item_id})),
            cw.api_queue_send(FakeReq({"key": key, "id": item_id})),
        )
        import json as _j
        sent_flags = [_j.loads(x.body.decode())["sent"] for x in res]
        # exatamente um envio efetivo
        assert sum(1 for s in sent_flags if s) == 1, sent_flags
        assert cw.S.queues.get(key, []) == []
        # dá um tick pras tasks de run_send rodarem
        await asyncio.sleep(0.02)
        assert sends == ["unico"], sends
    asyncio.run(run())
    print("ok: envio concorrente do mesmo item -> so 1 envio")


def test_localstorage_migration_no_dup():
    cw = _cw()
    cw.authed = lambda r: True
    cw.S.subscribers = set()
    key = "proj::sq3"

    async def run():
        await cw.api_queue_add(FakeReq({"key": key, "text": "ja-no-servidor"}))
        # migração sobe itens do localStorage; "ja-no-servidor" não duplica
        r = await cw.api_queue_migrate(FakeReq({
            "key": key, "device": "cel",
            "items": ["ja-no-servidor", "novo-do-cel", "outro"],
        }))
        import json as _j
        body = _j.loads(r.body.decode())
        assert body["added"] == 2, body
        texts = [x["text"] for x in cw.S.queues[key]]
        assert texts == ["ja-no-servidor", "novo-do-cel", "outro"], texts
    asyncio.run(run())
    print("ok: migração do localStorage sobe sem duplicar")


def test_add_dedupe_window():
    cw = _cw()
    cw.authed = lambda r: True
    cw.S.subscribers = set()
    key = "proj::sqd"
    async def run():
        await cw.api_queue_add(FakeReq({"key": key, "text": "igual"}))
        r2 = await cw.api_queue_add(FakeReq({"key": key, "text": "igual"}))
        import json as _j
        body = _j.loads(r2.body.decode())
        assert body.get("deduped") is True, body
        assert len(cw.S.queues[key]) == 1
    asyncio.run(run())
    print("ok: dedupe de adição acidental (mesmo texto em <3s)")


def test_reorder_stale_rejected():
    cw = _cw()
    cw.authed = lambda r: True
    cw.S.subscribers = set()
    key = "proj::sqr"
    async def run():
        await cw.api_queue_add(FakeReq({"key": key, "text": "a"}))
        await cw.api_queue_add(FakeReq({"key": key, "text": "b"}))
        ids = [x["id"] for x in cw.S.queues[key]]
        cur = cw.S.queue_versions.get(key, 0)
        # base_version obsoleta → 409 stale
        r = await cw.api_queue_reorder(FakeReq({"key": key, "order": ids[::-1], "base_version": cur - 1}))
        assert r.status_code == 409
        # base_version correta → aplica
        r2 = await cw.api_queue_reorder(FakeReq({"key": key, "order": ids[::-1], "base_version": cur}))
        assert [x["text"] for x in cw.S.queues[key]] == ["b", "a"]
    asyncio.run(run())
    print("ok: reorder obsoleto é rejeitado (409), atual aplica")


def test_send_restores_on_failure():
    cw = _cw()
    cw.authed = lambda r: True
    cw.provider_for_key = lambda k: "claude"
    async def boom(text, key, display_text=None, file_names=None, attachments=None):
        raise RuntimeError("falha simulada")
    cw.run_send = boom
    key = "proj::sqf"
    cw.S.paths[key] = tempfile.mkdtemp()
    cw.S.subscribers = set()
    async def run():
        await cw.api_queue_add(FakeReq({"key": key, "text": "nao-pode-sumir"}))
        iid = cw.S.queues[key][0]["id"]
        await cw.api_queue_send(FakeReq({"key": key, "id": iid}))
        await asyncio.sleep(0.03)  # deixa o wrapper restaurar
        texts = [x["text"] for x in cw.S.queues.get(key, [])]
        assert "nao-pode-sumir" in texts, "item sumiu após falha de envio!"
    asyncio.run(run())
    print("ok: item volta à fila se o envio falhar")


def test_migration_keeps_intentional_dups():
    cw = _cw()
    cw.authed = lambda r: True
    cw.S.subscribers = set()
    key = "proj::sqm2"
    async def run():
        r = await cw.api_queue_migrate(FakeReq({"key": key, "items": ["x", "x", "y"]}))
        import json as _j
        body = _j.loads(r.body.decode())
        assert body["added"] == 3, body  # 2x "x" + "y"
    asyncio.run(run())
    print("ok: migração preserva duplicatas intencionais")


if __name__ == "__main__":
    test_add_remove_reorder_sync_between_devices()
    test_atomic_send_no_duplicate()
    test_localstorage_migration_no_dup()
    test_add_dedupe_window()
    test_reorder_stale_rejected()
    test_send_restores_on_failure()
    test_migration_keeps_intentional_dups()
    print("\nTODOS OS TESTES DE FILA PASSARAM [OK]")
