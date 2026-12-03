"""P57 — grupos de abas: nada é criado sozinho, apagado não volta, servidor vence.

Rodar:  python -m pytest test_p57.py -q      (sem servidor nem Postgres)
"""
import asyncio
import json

import pytest

import claude_web as cw

OLD = {"grp_a": {"id": "grp_a", "name": "Iazan", "color": "#111"},
       "grp_b": {"id": "grp_b", "name": "Okka", "color": "#222"}}


class _Req:
    def __init__(self, body):
        self._b = body

    async def json(self):
        return self._b


@pytest.fixture
def srv(tmp_path, monkeypatch):
    """Servidor com arquivo de grupos próprio; devolve post(body) e restart()."""
    monkeypatch.setattr(cw, "GROUPS_FILE", str(tmp_path / "claude_web_groups.json"))
    monkeypatch.setattr(cw, "authed", lambda r: True)
    sent = []
    monkeypatch.setattr(cw, "broadcast", lambda m: sent.append(m))
    monkeypatch.setattr(cw.S, "groups", cw.load_groups(), raising=False)

    class H:
        broadcasts = sent

        @staticmethod
        def post(body):
            r = asyncio.run(cw.api_groups_set(_Req(body)))
            assert r.status_code == 200
            return cw.S.groups

        @staticmethod
        def restart():
            cw.S.groups = cw.load_groups()      # o que o startup faz
            return cw.S.groups
    return H


def test_instalacao_nova_comeca_sem_grupos(srv):
    g = cw.load_groups()
    assert g["groups"] == {} and g["order"] == [] and g["assign"] == {}
    assert srv.restart()["groups"] == {}


def test_apagar_grupo_persiste_e_nao_volta_apos_reinicio(srv):
    srv.post({"groups": OLD, "order": ["grp_a", "grp_b"]})
    srv.restart()
    assert set(cw.S.groups["groups"]) == {"grp_a", "grp_b"}
    # o aparelho apaga o grupo vazio grp_a
    srv.post({"groups": {"grp_b": OLD["grp_b"]}, "order": ["grp_b"], "removed": ["grp_a"]})
    assert set(srv.restart()["groups"]) == {"grp_b"}
    with open(cw.GROUPS_FILE, encoding="utf-8") as f:
        assert "grp_a" in json.load(f)["deleted"]


def test_aparelho_com_estado_antigo_nao_ressuscita(srv):
    srv.post({"groups": OLD, "order": ["grp_a", "grp_b"]})
    srv.post({"groups": {}, "order": [], "removed": ["grp_a", "grp_b"]})
    assert srv.restart()["groups"] == {}
    # aparelho 2 (localStorage antigo) reenvia tudo, sem "removed"
    g = srv.post({"groups": OLD, "order": ["grp_a", "grp_b"], "assign": {"t1": "grp_a"}})
    assert g["groups"] == {} and g["order"] == [] and g["assign"] == {}
    assert srv.broadcasts[-1]["groups"]["groups"] == {}        # o aparelho antigo é corrigido


def test_aparelho_desatualizado_nao_apaga_grupo_novo(srv):
    srv.post({"groups": {"grp_a": OLD["grp_a"]}, "order": ["grp_a"]})
    srv.post({"groups": {"grp_b": OLD["grp_b"]}, "order": ["grp_b"]})   # nao conhecia grp_a
    assert set(cw.S.groups["groups"]) == {"grp_a", "grp_b"}


def test_grupo_com_abas_fica_intacto(srv):
    srv.post({"groups": OLD, "order": ["grp_a", "grp_b"], "assign": {"t1": "grp_a"}})
    # remoção pedida, mas o aparelho ainda tem aba no grupo: não apaga
    g = srv.post({"groups": OLD, "order": ["grp_a", "grp_b"], "assign": {"t1": "grp_a"},
                  "removed": ["grp_a"]})
    assert "grp_a" in g["groups"] and g["assign"] == {"t1": "grp_a"}
    assert "grp_a" not in g["deleted"]
    # aparelho antigo que só conhece grp_b não mexe em grp_a nem na aba
    g = srv.post({"groups": {"grp_b": OLD["grp_b"]}, "order": ["grp_b"], "assign": {"t1": "grp_a"}})
    assert g["assign"] == {"t1": "grp_a"} and "grp_a" in g["groups"]
    assert srv.restart()["assign"] == {"t1": "grp_a"}


def test_vinculo_para_grupo_apagado_ou_inexistente_e_descartado(srv):
    g = srv.post({"groups": {"grp_b": OLD["grp_b"]}, "order": ["grp_b"],
                  "assign": {"t1": "grp_b", "t2": "grp_zzz"}})
    assert g["assign"] == {"t1": "grp_b"}


def test_registro_de_apagados_expira(srv):
    base = {"groups": {}, "deleted": {"grp_a": 1000.0}}
    ttl = cw.GROUPS_TOMBSTONE_TTL
    body = {"groups": {"grp_a": OLD["grp_a"]}, "order": ["grp_a"]}
    assert cw.merge_groups(base, body, now=1000.0 + ttl - 5)["groups"] == {}
    out = cw.merge_groups(base, body, now=1000.0 + ttl + 5)
    assert "grp_a" in out["groups"] and out["deleted"] == {}


def test_renomear_vale(srv):
    srv.post({"groups": OLD, "order": ["grp_a", "grp_b"]})
    new = dict(OLD["grp_a"], name="Novo")
    g = srv.post({"groups": {"grp_a": new, "grp_b": OLD["grp_b"]}, "order": ["grp_a", "grp_b"]})
    assert g["groups"]["grp_a"]["name"] == "Novo"


def test_payload_invalido_e_grande(srv):
    r = asyncio.run(cw.api_groups_set(_Req([1, 2])))
    assert r.status_code == 400
    r = asyncio.run(cw.api_groups_set(_Req({"assign": {str(i): "g" for i in range(2001)}})))
    assert r.status_code == 413
