"""Gera o latest.json do Release (manifesto de atualizacao do app).

Uso: build_manifest.py <tag> <repo> <pasta_dos_instaladores> <saida.json>
Lista cada instalador encontrado (Windows .exe; Mac .dmg arm64/intel) com
plataforma, arquitetura, URL, tamanho e SHA256. Notas = secao da versao no
CHANGELOG.md. Quem assina e' o passo seguinte do workflow (latest.json.sig).
"""
import datetime
import glob
import hashlib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

VER = re.compile(r"^\d+\.\d+\.\d+(?:-rc\d+)?$")


def classify(name):
    """(plataforma, arquitetura) a partir do nome do instalador, ou None."""
    if re.fullmatch(r"Orbita-Setup-.+\.exe", name):
        return "windows", "x86_64"
    m = re.fullmatch(r"Orbita-.+-(arm64|intel)\.dmg", name)
    if m:
        return "macos", "arm64" if m.group(1) == "arm64" else "x86_64"
    return None


def notes_for(version, changelog_path="CHANGELOG.md"):
    text = open(changelog_path, encoding="utf-8").read()
    m = re.search(rf"^## {re.escape(version)}[ \t]*$\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m or not m.group(1).strip():
        sys.exit(f"CHANGELOG.md sem a secao '## {version}'.")
    return m.group(1).strip()


def build(tag, repo, folder, changelog_path="CHANGELOG.md"):
    version = tag.removeprefix("v")
    if not VER.match(version):
        sys.exit(f"versao fora do padrao X.Y.Z[-rcN]: {version}")
    files = []
    for path in sorted(glob.glob(os.path.join(folder, "*"))):
        name = os.path.basename(path)
        cls = classify(name)
        if not cls:
            continue
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        files.append({"platform": cls[0], "arch": cls[1], "name": name,
                      "url": f"https://github.com/{repo}/releases/download/{tag}/{name}",
                      "size": os.path.getsize(path), "sha256": h.hexdigest()})
    if not files:
        sys.exit("nenhum instalador encontrado para o manifesto")
    return {"schema": 1, "version": version,
            "channel": "rc" if "-rc" in version else "stable",
            "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "notes": notes_for(version, changelog_path), "files": files}


if __name__ == "__main__":
    tag, repo, folder, out = sys.argv[1:5]
    manifest = build(tag, repo, folder)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2, sort_keys=True)
    print(f"manifesto: {manifest['version']} ({manifest['channel']}), {len(manifest['files'])} arquivo(s)")
