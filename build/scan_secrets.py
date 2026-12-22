# -*- coding: utf-8 -*-
"""Varredura de segredos no CONTEUDO do pacote final (nao so nos nomes).

Uso:  python build/scan_secrets.py dist/Orbita [mais_pastas_ou_arquivos...]

Verifica, byte a byte, todos os arquivos (inclusive dentro do PYZ do
PyInstaller, descomprimindo os modulos e lendo as constantes de string):
  1. VALORES reais de segredos desta maquina (.env, claude_web_token.txt e
     chaves/senhas do claude_web_config.json): se qualquer um aparecer, falha.
  2. Padroes genericos: chaves Anthropic/OpenAI/GitHub/AWS, chave privada PEM,
     URL de banco com senha, JWT.
  3. Nomes de arquivo de estado/segredo que nao podem ir no pacote.
Sai com codigo 1 se achar algo. Nao imprime o segredo, so onde estava.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATTERNS = {
    "anthropic-key": rb"sk-ant-[A-Za-z0-9_\-]{20,}",
    "openai-key": rb"sk-(?:proj-)?[A-Za-z0-9_\-]{32,}",
    "github-token": rb"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}",
    "aws-key-id": rb"AKIA[0-9A-Z]{16}",
    # Chave privada PEM de verdade: cabecalho, ao menos uma linha de corpo base64
    # (40+ caracteres) e o END correspondente. Bibliotecas (cryptography) trazem a
    # constante do cabecalho sozinha, que nao e' segredo. \\n literal cobre
    # strings dentro de codigo compilado.
    "private-key": (
        rb"-----BEGIN (?P<k>(?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?)PRIVATE KEY-----"
        rb"[ \t]*(?:\r?\n|\\n)[A-Za-z0-9+/=]{40,}"
        rb"(?:[ \t]*(?:\r?\n|\\n)[A-Za-z0-9+/=]*)*[ \t]*(?:\r?\n|\\n)?"
        rb"-----END (?P=k)PRIVATE KEY-----"),
    "db-url-com-senha": rb"postgres(?:ql)?://[^:/\s@]+:[^@\s/]{3,}@[^\s/]+",
    "jwt": rb"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "tailscale-authkey": rb"tskey-[A-Za-z0-9\-]{20,}",
}
# placeholders legitimos de documentacao/teste que casam com os padroes acima
ALLOW = (b"postgres:x@", b"user:password@", b"usuario:senha@", b"user:pass@",
         b"postgres:postgres@", b"USER:PASSWORD@", b"postgres:SENHA@",
         b"usuario:SENHA@", b"user:SENHA@", b"<user>:<pass>@")

FORBIDDEN_NAMES = re.compile(
    r"(^|[\\/])(\.env(\..*)?|claude_web_token\.txt|claude_web_config\.json(\.bak)?|"
    r"claude_web_[a-z_]+\.(json|tmp)|orbita\.db(-wal|-shm)?|.*\.pem|id_rsa.*|"
    r".*\.log(\.\d+)?|\.git(ignore)?)$", re.I)

# Bundle publico de CAs do certifi (dependencia do edge-tts/aiohttp): nao e' segredo; so este caminho exato e' liberado
# (o conteudo continua passando pela varredura de padroes).
PUBLIC_PEM = re.compile(r"(^|[\\/])certifi[\\/]cacert\.pem$", re.I)


def local_secret_values():
    vals = {}

    def add(label, v):
        v = (v or "").strip().strip("'\"")
        if len(v) >= 8:
            vals[v.encode("utf-8", "ignore")] = label

    for envp in (os.path.join(ROOT, ".env"),
                 os.path.join(os.environ.get("APPDATA", ""), "Orbita", ".env")):
        if os.path.isfile(envp):
            for ln in open(envp, encoding="utf-8", errors="ignore"):
                if "=" in ln and not ln.lstrip().startswith("#"):
                    k, _, v = ln.partition("=")
                    add(f".env:{k.strip()}", v)
    tok = os.path.join(ROOT, "claude_web_token.txt")
    if os.path.isfile(tok):
        add("claude_web_token.txt", open(tok, encoding="utf-8", errors="ignore").read())
    cfg = os.path.join(ROOT, "claude_web_config.json")
    if os.path.isfile(cfg):
        try:
            data = json.load(open(cfg, encoding="utf-8"))
        except Exception:
            data = {}

        def walk(o, path=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    walk(v, f"{path}.{k}")
            elif isinstance(o, list):
                for i, v in enumerate(o):
                    walk(v, f"{path}[{i}]")
            elif isinstance(o, str) and re.search(
                    r"key|token|secret|pass|senha|auth|url", path, re.I):
                add(f"config:{path}", o)
        walk(data)
    return vals


def code_strings(code):
    """Todas as constantes str/bytes de um code object, recursivamente."""
    out = []
    stack = [code]
    while stack:
        c = stack.pop()
        for k in c.co_consts:
            if isinstance(k, str):
                out.append(k.encode("utf-8", "ignore"))
            elif isinstance(k, bytes):
                out.append(k)
            elif hasattr(k, "co_consts"):
                stack.append(k)
    return out


def pyz_chunks(path):
    """Descomprime um PYZ do PyInstaller e devolve as strings dos modulos."""
    try:
        from PyInstaller.archive.readers import ZlibArchiveReader
        r = ZlibArchiveReader(path)
        chunks = []
        for name in r.toc:
            try:
                chunks.extend(code_strings(r.extract(name)))
            except Exception:
                pass
        return chunks
    except Exception:
        return None


def iter_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
        else:
            for d, _, fs in os.walk(p):
                for f in fs:
                    yield os.path.join(d, f)


def main(argv):
    paths = argv[1:] or [os.path.join(ROOT, "dist", "Orbita")]
    secrets = local_secret_values()
    print(f"valores secretos locais carregados: {len(secrets)} "
          f"(.env, token, config) - nao serao impressos")
    findings, nfiles, nbytes = [], 0, 0
    pyz_scanned = 0

    def check(blob, where):
        for val, label in secrets.items():
            if val in blob:
                findings.append((where, f"VALOR REAL de {label}"))
        for name, pat in PATTERNS.items():
            for m in re.finditer(pat, blob):
                if any(a in m.group(0) for a in ALLOW):
                    continue
                findings.append((where, f"padrao {name}"))
                break

    for f in iter_files(paths):
        nfiles += 1
        rel = os.path.relpath(f)
        if FORBIDDEN_NAMES.search(f) and not PUBLIC_PEM.search(f):
            findings.append((rel, "nome de arquivo proibido no pacote"))
        try:
            blob = open(f, "rb").read()
        except OSError:
            continue
        nbytes += len(blob)
        check(blob, rel)
        if f.lower().endswith(".pyz"):
            chunks = pyz_chunks(f)
            if chunks is None:
                findings.append((rel, "PYZ nao pode ser descomprimido para varredura"))
            else:
                pyz_scanned += 1
                check(b"\n".join(chunks), rel + " (modulos dentro do PYZ)")
    print(f"{nfiles} arquivos, {nbytes/1e6:.1f} MB varridos, {pyz_scanned} PYZ abertos")
    if findings:
        print("\nACHADOS:")
        for where, what in sorted(set(findings)):
            print(f"  - {where}: {what}")
        return 1
    print("OK - nenhum segredo encontrado no conteudo do pacote.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
