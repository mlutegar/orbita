"""Monta as notas do Release: template + secao da versao no CHANGELOG.md.

Uso: build_release_notes.py <tag> <repo> <com_mac: true|false> <saida.md>
Imprime o titulo em stdout. Falha se a versao nao existir no CHANGELOG.
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
tag, repo, com_mac, saida = sys.argv[1:5]
version = tag.removeprefix("v")
com_mac = com_mac.lower() == "true"

changelog = open("CHANGELOG.md", encoding="utf-8").read()
m = re.search(rf"^## {re.escape(version)}[ \t]*$\n(.*?)(?=^## |\Z)", changelog, re.M | re.S)
if not m or not m.group(1).strip():
    sys.exit(f"CHANGELOG.md sem a secao '## {version}'. Adicione antes de criar a tag.")

text = open(".github/release-template.md", encoding="utf-8").read()
blocos = re.compile(r"<!--MAC-->\n?(.*?)<!--/MAC-->\n?", re.S)
text = blocos.sub((lambda b: b.group(1)) if com_mac else "", text)
text = (text.replace("{{CHANGELOG}}", m.group(1).strip())
            .replace("{{VERSION}}", version).replace("{{TAG}}", tag).replace("{{REPO}}", repo))
text = re.sub(r"\n{3,}", "\n\n", text)
open(saida, "w", encoding="utf-8").write(text)
print(f"Órbita {version} · " + ("Windows e Mac" if com_mac else "Windows"))
