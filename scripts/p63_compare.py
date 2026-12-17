# -*- coding: utf-8 -*-
"""P63 - compara dois modelos com prompts parecidos com os do Mnemo, pelo mesmo caminho do gateway
(`claude --print --model X`, prompt por stdin). Uso: python scripts/p63_compare.py [modelo_a] [modelo_b]
Imprime tempo, tamanho e um trecho; salva tudo em compare_out.json (fora do git)."""
import json
import subprocess
import sys
import tempfile
import time

NOWIN = {"creationflags": 0x08000000} if sys.platform == "win32" else {}

A, B = (sys.argv[1:3] + ["claude-sonnet-4-6", "claude-sonnet-5-5"])[:2] if len(sys.argv) < 3 else sys.argv[1:3]

EMENTA = ("Disciplina: Direito Civil III - Contratos. Ementa: Teoria geral dos contratos. Princípios contratuais: autonomia "
          "privada, função social, boa-fé objetiva e equilíbrio econômico. Formação do contrato, vícios do consentimento e "
          "vícios redibitórios. Evicção. Extinção: resolução, resilição e revisão por onerosidade excessiva. Contratos em "
          "espécie: compra e venda, doação, locação, empréstimo, prestação de serviços e empreitada. Bibliografia: Gagliano; "
          "Tartuce; Venosa.")
TEXTO = ("A boa-fé objetiva é cláusula geral que impõe às partes deveres de lealdade, informação e cooperação em todas as "
         "fases do contrato: antes (tratativas), durante (execução) e depois (pós-eficácia). Dela decorrem a vedação ao "
         "comportamento contraditório (venire contra factum proprium), a supressio e a surrectio, e o dever de mitigar o "
         "próprio prejuízo (duty to mitigate the loss). Difere da boa-fé subjetiva, que é estado psicológico de ignorância "
         "de um vício.")
PROMPTS = [
    ("resumo de ementa (curto)", f"Resuma esta ementa em no máximo 3 frases, em português, para um estudante:\n\n{EMENTA}"),
    ("resumo de ementa (tópicos)", f"Transforme a ementa em uma lista de 6 a 8 tópicos de estudo, ordenados do mais básico ao mais avançado. Responda só com a lista.\n\n{EMENTA}"),
    ("extração de conceitos (JSON)", 'Extraia os conceitos-chave do texto. Responda APENAS com JSON válido no formato {"conceitos":[{"nome":"...","definicao":"uma frase"}]}, de 4 a 6 itens.\n\n' + TEXTO),
    ("extração de conceitos (relações)", 'Do texto, liste pares de conceitos relacionados no formato JSON [{"de":"...","para":"...","relacao":"..."}]. Apenas o JSON.\n\n' + TEXTO),
    ("chat de estudo", "[SYSTEM]\nVocê é um tutor paciente de Direito. Explique com exemplos do dia a dia e termine com uma pergunta para checar o entendimento.\n[/SYSTEM]\n\nNão entendi a diferença entre boa-fé objetiva e subjetiva. Pode explicar usando um exemplo de compra de carro usado?"),
]


def run(model, prompt):
    t0 = time.time()
    p = subprocess.run(["claude", "--print", "--model", model], input=prompt.encode("utf-8"), capture_output=True,
                       cwd=tempfile.gettempdir(), timeout=240, shell=sys.platform == "win32", **NOWIN)
    return round(time.time() - t0, 1), p.stdout.decode("utf-8", "replace").strip(), p.stderr.decode("utf-8", "replace").strip()[:200]


out = []
for name, prompt in PROMPTS:
    for model in (A, B):
        secs, text, err = run(model, prompt)
        out.append({"prompt": name, "model": model, "secs": secs, "chars": len(text), "text": text, "err": err})
        print(f"{name:34} {model:18} {secs:6.1f}s {len(text):5} chars | {text[:110]!r} {err}", flush=True)
json.dump(out, open("compare_out.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
