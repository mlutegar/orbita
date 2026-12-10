#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Órbita P1.1 - confere o PACOTE DISTRIBUIDO (nao a maquina de build).

Uso:  python scripts/check_runtime_package.py <pasta-do-pacote> [--require-bundled] [--allow-unverified-modules]
  <pasta-do-pacote>: dist/Orbita (Windows) ou dist/Orbita.app (Mac).
  Rode com o python do venv de build (build/.venv): ele tem o PyInstaller, que le o PYZ do pacote.

Duas verificacoes, ambas obrigatorias:
 1. MODULOS: o PYZ do executavel compilado contem os modulos de que a verificacao de compatibilidade e a
    recuperacao de sessao dependem (cw.claude_runtime, cw.run_tracker, cw.claude_locator, claude_agent_sdk).
    A leitura e' do arquivo compilado (nao so a presenca dos .py no repositorio).
 2. RUNTIME (CLI do Claude Code):
      - pacote SEM claude embutido  -> arquitetura oficial (usa o CLI instalado no computador e o valida em
        tempo de execucao): PASSA, desde que (1) passe. NAO exige CLI embutido (a menos que --require-bundled).
      - pacote COM claude embutido  -> a versao dele precisa atender a TODOS os modelos oferecidos (requisitos
        confirmados e reportados) ou o build falha; versao ilegivel tambem falha (nao da para provar).
Saida: codigo 0 = ok; 1 = falha; 2 = uso/ambiente.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from cw import claude_runtime as rt  # noqa: E402
from cw.nowindow import NOWIN  # noqa: E402

REQUIRED_MODULES = ("cw.claude_runtime", "cw.run_tracker", "cw.claude_locator", "claude_agent_sdk")


def run_version(path):
    try:
        r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30, **NOWIN)
        return (r.stdout or r.stderr or "").strip()
    except Exception as e:  # nao executavel nesta maquina
        print("aviso: nao foi possivel executar %s (%s)" % (path, e))
        return ""


def models_offered():
    import re
    src = open(os.path.join(ROOT, "claude_web.py"), encoding="utf-8").read()
    blk = src.split("_CLAUDE_MODELS_FALLBACK = [", 1)[1].split("\n]\n", 1)[0].split("\n]\r\n", 1)[0]
    return re.findall(r'"id":\s*"(claude-[a-z0-9-]+)"', blk)


def _candidate_binaries(root):
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            low = f.lower()
            p = os.path.join(dp, f)
            if low in ("orbita.exe", "orbita") or low.endswith(".pyz"):
                yield p


def compiled_modules(root):
    """Conjunto de modulos dentro do(s) PYZ do pacote compilado, ou None se nao foi possivel ler
    (PyInstaller indisponivel / formato inesperado)."""
    try:
        from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
    except Exception:
        return None
    names, ok = set(), False
    for p in _candidate_binaries(root):
        try:
            if p.lower().endswith(".pyz"):
                names |= set(ZlibArchiveReader(p).toc)
                ok = True
                continue
            r = CArchiveReader(p)
            for k in r.toc:
                if k.lower().endswith(".pyz"):
                    names |= set(r.open_embedded_archive(k).toc)
                    ok = True
        except Exception:
            continue
    return names if ok else None


def check_modules(root, required=REQUIRED_MODULES, allow_unverified=False):
    """(ok, mensagens)."""
    mods = compiled_modules(root)
    if mods is None:
        if allow_unverified:
            return True, ["AVISO: nao foi possivel ler o PYZ do pacote (PyInstaller ausente?); modulos nao verificados"]
        return False, ["ERRO: nao foi possivel ler o PYZ do pacote compilado (rode com o python do build/.venv, que tem o PyInstaller)"]
    miss = [m for m in required if m not in mods and not any(x.startswith(m + ".") for x in mods)]
    if miss:
        return False, ["ERRO: modulos ausentes no pacote compilado: " + ", ".join(miss)]
    return True, ["modulos no pacote compilado: ok (%s)" % ", ".join(required)]


def main(argv):
    pos = [a for a in argv if not a.startswith("--")]
    if not pos or not os.path.isdir(pos[0]):
        print("uso: check_runtime_package.py <pasta-do-pacote> [--require-bundled] [--allow-unverified-modules]")
        return 2
    root, require = pos[0], "--require-bundled" in argv
    models = models_offered()
    if "claude-opus-5-5" not in models:
        print("ERRO: nao consegui ler os modelos oferecidos em claude_web.py")
        return 2
    print("modelos oferecidos:", ", ".join(models))
    bad = False
    ok, msgs = check_modules(root, allow_unverified="--allow-unverified-modules" in argv)
    print("\n".join(msgs))
    bad |= not ok
    res = rt.inspect_package(root, run_version, models)
    print("claude embutido no pacote:", res["bundled"] or "nenhum", "| status:", res["status"])
    for p in res["problems"]:
        print("PROBLEMA:", p)
    if res["status"] == "incompativel":
        print("ERRO: o pacote leva um Claude Code incompativel com modelos oferecidos pelo proprio Orbita.")
        bad = True
    elif res["status"] == "sem-runtime":
        if require:
            print("ERRO: --require-bundled e o pacote nao leva Claude Code.")
            bad = True
        else:
            print("OK: arquitetura com CLI externo (o do computador do usuario, validado antes de cada sessao).")
    elif res["status"] == "ok":
        print("OK: CLI embutido compativel com todos os modelos oferecidos.")
    print("RESULTADO:", "FALHA" if bad else "OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
