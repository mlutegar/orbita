"""Monta as notas do Release: template + secao da versao no CHANGELOG.md.

Uso: build_release_notes.py <tag> <repo> <com_mac: true|false> <saida.md> [com_scripts: true|false]
com_scripts (padrao true): o Release traz install-mac.sh / install-windows.ps1; sem eles
as secoes "Instalar com o Claude Code" e "Comando de uma linha" saem das notas.
Imprime o titulo em stdout. Falha se a versao nao existir no CHANGELOG.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
tag, repo, com_mac, saida = sys.argv[1:5]
com_scripts = (sys.argv[5] if len(sys.argv) > 5 else "true").lower() == "true"
version = tag.removeprefix("v")
com_mac = com_mac.lower() == "true"
is_rc = "-rc" in version

changelog = open("CHANGELOG.md", encoding="utf-8").read()
m = re.search(rf"^## {re.escape(version)}[ \t]*$\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
if not m or not m.group(1).strip():
    sys.exit(f"CHANGELOG.md sem a secao '## {version}'. Adicione antes de criar a tag.")

text = open(".github/release-template.md", encoding="utf-8").read()
# Estavel: endereco fixo "latest" (sempre a versao estavel mais nova). Pre-versao: o "latest"
# do GitHub ignora pre-releases, entao o script anexado a ESTE Release (que instala esta tag).
script_base = (f"https://github.com/{repo}/releases/download/{tag}" if is_rc
               else f"https://github.com/{repo}/releases/latest/download")
if is_rc:
    nota = (f"Este Release é uma **pré-versão** ({tag}): o script acima instala exatamente esta versão. "
            "O endereço `releases/latest/download/...` só passa a existir quando houver uma versão estável; "
            "para pegar sempre a pré-versão mais nova use `--channel rc` (Mac) ou "
            "`$env:ORBITA_CHANNEL='rc'` antes do `irm` (Windows).")
else:
    nota = ("Quer a pré-versão (rc) mais nova? Mac: acrescente `-s -- --channel rc` depois de `bash`; "
            "Windows: rode `$env:ORBITA_CHANNEL='rc'` antes do `irm`. Para só conferir, sem instalar: "
            "`--dry-run` (Mac) ou `$env:ORBITA_DRYRUN='1'` (Windows).")
scripts_re = re.compile(r"<!--SCRIPTS-->\n?(.*?)<!--/SCRIPTS-->\n?", re.S)
blocos = re.compile(r"<!--MAC-->\n?(.*?)<!--/MAC-->\n?", re.S)
text = blocos.sub((lambda b: b.group(1)) if com_mac else "", text)
text = scripts_re.sub((lambda b: b.group(1)) if com_scripts else "", text)
text = text.replace("{{SCRIPT_NOTA}}", nota).replace("{{SCRIPT_BASE}}", script_base)
text = (text.replace("{{CHANGELOG}}", m.group(1).strip())
            .replace("{{VERSION}}", version).replace("{{TAG}}", tag).replace("{{REPO}}", repo))
text = re.sub(r"\n{3,}", "\n\n", text)
open(saida, "w", encoding="utf-8").write(text)
print(f"Órbita {version} · " + ("Windows e Mac" if com_mac else "Windows"))
