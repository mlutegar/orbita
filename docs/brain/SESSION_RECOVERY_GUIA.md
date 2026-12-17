# Recuperação de sessão do Brain (P10.1.1)

## Modelo mental
- **Conversa permanente** = identidade lógica no Órbita (um Brain por projeto + o global). Histórico completo no SQLite local.
- **Sessão do Claude Code** = motor interno substituível. O Órbita guarda o id da sessão atual e as anteriores (`sessions`).
- A janela nunca mostra "conversa nova" quando a sessão interna muda.

## Ao abrir o Brain
1. identifica a conversa lógica → 2. carrega o histórico local → 3. confere a sessão (`--resume` no próximo envio) →
4. recupera o conhecimento do projeto a cada mensagem → 5. você continua. Nenhuma mensagem é reenviada automaticamente.

## Cenários (todos cobertos por testes com o CLI falso; os essenciais, também com o Claude real)
| Situação | O que acontece |
|---|---|
| Sessão indisponível / arquivo da sessão sumiu / troca de PC ou de conta | O CLI falha **antes** de processar (nada foi enviado ao modelo): o Órbita marca a sessão como *perdida*, cria outra e injeta **memória estruturada + checkpoints + mensagens recentes + conhecimento do projeto**; avisa no chat. Uma única tentativa. |
| Limite de uso da assinatura | A mensagem fica salva; aviso claro; **sem API paga, sem troca automática de motor**; você reenvia quando quiser ("Tentar de novo"). |
| Falha no meio da resposta | Texto parcial preservado (rótulo "resposta parcial"); sem "carregando" eterno. Não reenvia sozinho. |
| Reinício do app durante uma resposta | No boot, execuções "em andamento" viram *interrompidas* e a mensagem parcial é preservada. |
| Compactação do Claude Code | Registrada como checkpoint (`claude_compact`); o histórico visível não é alterado. |
| Histórico interno do provedor corrompido | Igual a "sessão indisponível". |
| Falha durante a compactação | A mensagem em curso segue o fluxo de falha acima; nada do histórico local é perdido. |

## Limites honestos
- O Órbita **não promete** recuperar o que não está guardado: detalhes que só existiam dentro da sessão do provedor, e que não aparecem
  nas mensagens, na memória ou nos checkpoints, podem se perder. Por isso: aceite/valide a memória proposta e crie **checkpoints** em marcos.
- Resumos do modelo (checkpoints) entram como **proposta**; só viram confiáveis quando você valida.
- A recuperação usa só o motor autorizado e disponível (assinatura local). Se o limite de uso estourou, a recuperação aguarda.

## Checkpoints
Aba **Sessão** → "Criar checkpoint agora": o Brain resume decisões, pendências, prompts e fatos confirmados (separando hipóteses).
Revise/edite → **validar** → opcionalmente **publicar na base** (`projects/<id>/checkpoints/AAAA-MM-DD-<id>.md`, sem commit automático).
