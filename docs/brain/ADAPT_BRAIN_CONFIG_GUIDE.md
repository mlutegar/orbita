# Adapt Brain — como configurar a pasta da base de conhecimento (P10.1.1)

O Órbita Brain guarda o **conhecimento permanente** numa pasta sua (a "base"). Ela pode ser um repositório Git privado, um cofre do
Obsidian, as duas coisas ou só uma pasta comum. O Órbita não cria repositório remoto nem envia nada sem você confirmar.

## Passo a passo (Configurações → Órbita Brain → Adicionar base)

1. **"Qual é a pasta da sua base de conhecimento?"** — digite o caminho (ex.: `C:\Projetos\adapt-brain`) ou clique em
   **Escolher pasta…** (seletor nativo do sistema no desktop; no celular/acesso remoto, o navegador de pastas do próprio Órbita,
   restrito às pastas já permitidas — as mesmas proteções do "Abrir pasta").
2. Clique em **Verificar**. Nada é criado nesta etapa. O Órbita mostra:
   - se a pasta já é uma base (`registry.json` válido) ou está vazia/sem estrutura;
   - se é repositório Git: **ramo**, **remoto** (credenciais mascaradas), **alterações pendentes**;
   - se é um cofre do Obsidian (`.obsidian/`) — a configuração dele **nunca** é tocada;
   - quais arquivos do formato atual **faltam** (sem sobrescrever nada).
3. Se a pasta não for uma base: escolha **Inicializar** e confirme. Arquivos existentes (README, notas…) são **preservados**.
   Se for uma base antiga (P10.1): **Completar estrutura** cria só o que falta (`MEMORY.md`, `checkpoints/`, `global/integrations/`).
4. Em **Projetos do Órbita ↔ bases**, associe cada projeto a um identificador estável (ex.: `charlote`). O Brain de um projeto só
   enxerga a pasta dele e, se você deixar marcado, o conhecimento global.

## Sincronização (Git) — separada da memória local

- Atualizar a memória local do Brain **não** envia nada ao GitHub. Só **Publicar** (prompt/checkpoint/promoção) grava Markdown na pasta;
  `commit` e `push` são ações separadas, com revisão do diff e confirmação.
- `fetch`/`pull` só fazem fast-forward; alterações locais pendentes bloqueiam o pull. Divergência é mostrada, nunca resolvida sozinha.
- O Órbita nunca cria o repositório remoto. Para versionar: `git init`, crie o repo privado no GitHub e `git remote add origin …`.
- O `.gitignore` do modelo já exclui segredos, bancos, logs, anexos e estado volátil do Obsidian.

## Exemplo mínimo

```
C:\Projetos\adapt-brain\
  README.md  BRAIN.md  registry.json
  global\  (CONTEXT, INFRASTRUCTURE, INTEGRATIONS, DEVELOPMENT_RULES, SECURITY, COMMUNICATION, integrations\)
  projects\<id>\  (CONTEXT, ARCHITECTURE, MEMORY, PROMPTS, STATUS, DECISIONS, BACKLOG, prompts\, reports\, checkpoints\)
  playbooks\
```
Formato completo: [ADAPT_BRAIN_FORMAT.md](ADAPT_BRAIN_FORMAT.md). Modelo pronto: `docs/brain/adapt-brain-template/`.

## Isolamento entre clientes

Leitura no GitHub vale para o **repositório inteiro**. Para clientes diferentes, use **repositórios/bases diferentes**
(escopo "Corporativo"/"Específico de projeto"). Dentro de uma base, o Brain de um projeto não recupera trechos de outro projeto.
