# -*- coding: utf-8 -*-
"""P47 - mede o tamanho do prompt (system + mensagem formatada) enviado ao gateway pelo agente do Telegram.

Uso:  python scripts/p47_prompt_size.py            (conversa típica de 24 mensagens, 5 abas)
      python scripts/p47_prompt_size.py --memoria  (idem, com 8 itens de memória e histórico longo já guardado)
Só usa o modelo simulado dos testes; não chama rede.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cw import orbita_gateway as og            # noqa: E402
import test_p46 as t                           # noqa: E402

PHRASES = ["quais abas estão abertas?", "o que a maia 128 esta fazendo", "mas quero fechar a janela",
           "tira a aba blog", "fecha o lowtax", "quais abas estão abertas?", "fecha a maia 126",
           "fecha a janela da maia 127", "quais projetos tenho?", "o que a maia 129 esta fazendo",
           "ok", "tira a aba blog", "quais abas estão abertas?", "pode fechar todas", "sim"] * 2


def main(with_memory=False):
    sizes = []

    class Spy(t.MockModel):
        async def chat(self, history, new_message, system):
            if not system.startswith("Você mantém o resumo"):     # pedidos de resumo ficam de fora (são curtos)
                sizes.append(len(system) + len(og.format_chat(history, new_message, limit=10 ** 9)))
            return await super().chat(history, new_message, system)

    tmp = tempfile.mkdtemp(prefix="p47-size-")
    s = t.Setup(Spy(), tmp)
    if with_memory:
        mem = s.agent.mem
        cid = t.ME
        for f in ["maia é a PLATAFORMA-MAIA", "o 126 é a aba PLATAFORMA-MAIA - 126", "sempre crie abas novas com Opus",
                  "não me avise de tarefas em segundo plano", "estou trabalhando no P46 do Órbita",
                  "lowtax é o projeto lowtax", "prefiro respostas curtas", "blog é o projeto blog"]:
            mem.add_fact(cid, f, "manual")
        for i in range(40):
            mem.add_exchange(cid, f"mensagem antiga {i} sobre as abas da maia e do lowtax", f"resposta antiga {i} do bot com detalhes das abas")
        mem.set_summary(cid, "Resumo: " + "usuário gerencia abas da maia e lowtax; " * 30)
    for p in PHRASES:
        s.say(p)
    print(f"mensagens: {len(sizes)}  média: {sum(sizes) // len(sizes)}  máx: {max(sizes)}  mín: {min(sizes)}  (limite do gateway {og.MESSAGE_LIMIT})")


if __name__ == "__main__":
    main("--memoria" in sys.argv)
