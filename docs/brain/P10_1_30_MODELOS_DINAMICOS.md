# P10.1.30 — Catálogo dinâmico de modelos Claude

> Branch `feat/p10.1.30-modelos-dinamicos` (worktree `orbita-wt-p10130`, sobre a master `8038101` = rc38). Candidata **0.2.0-rc41**, não publicada. Prompt integral: `prompts/P10.1.30.prompt.md`.
> Legenda: **[V]** verificado nesta máquina/fonte oficial · **[I]** inferência.

## 1. Diagnóstico

**Causa de o 5.6 não aparecer [V]:** o seletor lê uma lista **fixa no código** (`_CLAUDE_MODELS_FALLBACK` em `claude_web.py`, servida por `GET /api/models`). Ela não tinha nenhum 5.6 (nem o Fable 5.2, que o CLI já conhece). A consulta "dinâmica" existente só roda com **chave de API** (`api.anthropic.com/v1/models`); o Órbita usa **assinatura**, então sempre caía na lista fixa. Resultado: modelo novo só aparecia com nova release.

**Fontes de modelos (todas localizadas):**

| Onde | O quê |
|---|---|
| `claude_web.py` `_CLAUDE_MODELS_FALLBACK` | lista embutida (id, nome, descrição, preço, contexto) |
| `claude_web.py` `CLAUDE_MODEL` (l.18) / `DEFAULT_TAB_MODEL_ID` | fallback de abas antigas / padrão de abas novas (`claude-sonnet-5-5`) — **inalterados** |
| `GET /api/models`, `GET/POST /api/default_model`, `POST /api/tab_model` | rotas consumidas pelo front |
| `cw/claude_runtime.py` `MODEL_REQUIREMENTS` | mapa de versão mínima do CLI por modelo |
| `model_status.py` | aposentados (`RETIRED`) e recusas aprendidas por 24 h |
| Front: `ChatScreen.jsx` (menu Modelo da aba), `ModelsPanel.jsx` (Configurações), `TabNameHost/TabNameModal`, `PickerScreen`, `utils/model.js` | todos leem `/api/models` via `useDefaultModel` |
| **Brain** | não tem seletor próprio: usa o "padrão do Órbita" (`PromptCard`: "o mesmo das abas normais"); portanto o catálogo único o atende via `default_model` |

## 2. Fontes de descoberta (catálogo anunciado × aceito pelo CLI × acesso da conta)

Claude Code instalado: **2.1.358** [V] (`claude --version`).

| Mecanismo investigado | Resultado |
|---|---|
| Subcomando/flag para listar modelos (`claude models`, `--help`) | **não existe** [V] |
| Pacote npm do CLI | binário nativo (`claude.exe`); sem JSON de metadados [V] |
| **Pedido de controle `initialize` (o que o SDK faz ao abrir sessão): campo `models`** | **existe e é suportado** [V]: 15 itens (value, resolvedModel, displayName, description, flags), em 0,8 s, **sem enviar prompt** |
| Strings do binário 2.1.358 | contêm `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-fable-5-2`, "Opus 5.6", "Sonnet 5.6" [V] (evidência estática) |
| Documentação oficial do Claude Code (`code.claude.com/docs/en/model-config`) | "Use Claude Code v2.1.354 or later with Opus 5.6 and Sonnet 5.6"; aliases `opus`/`sonnet` → 5.6 [V] |
| Anúncio oficial (`anthropic.com/claude-opus-5-6-and-sonnet-5-6`, 21/12/2026) | IDs `claude-opus-5-6` e `claude-sonnet-5-6` na Claude Platform [V, via resumo da página; o texto literal do ID não foi extraído] |

**IDs e fonte de cada um:**
- `claude-opus-5-6` — `resolvedModel` dos aliases `opus`/`default` no `initialize` do CLI 2.1.358 [V]; string no binário [V]; anúncio oficial.
- `claude-sonnet-5-6` — `resolvedModel` do alias `sonnet` [V]; binário [V]; anúncio oficial.
- `claude-fable-5-2` (descoberto de brinde) — alias `fable` [V]; binário [V].
- `claude-haiku-5-5` — alias `haiku` (já existia na lista).

**Os três níveis:**
1. *Anunciado:* anúncio e documentação oficiais (acima).
2. *Aceito pelo CLI instalado:* o `initialize` do 2.1.358 lista os modelos — é o que o próprio CLI oferece para esta conta [V].
3. *Acesso confirmado pela conta:* **só se prova com inferência — não verificado, fora do escopo.** [I] O CLI oferecer o modelo é indício forte, não prova (ex.: plano Enterprise precisa de liberação do administrador, segundo a doc).

**Versão mínima do 5.6:** 2.1.354 (doc oficial) [V]. O instalado (2.1.358) a atende. Registrada como "reportado" (**avisa, não bloqueia**; quem recusa de verdade é o CLI, e o Órbita já aprende o mínimo real de qualquer 400).

## 3. Por que esta fonte

O `initialize` é a única fonte que é **suportada** (é o protocolo do próprio SDK), **desacoplada do binário do Órbita**, **ciente da conta** (lista o que o CLI oferece para quem está logado) e **gratuita** (nenhuma inferência, sem API paga, sem endpoint privado). Um manifesto do projeto (junto ao `latest.json`) seria alternativa, mas exigiria publicação e assinatura a cada modelo novo e não saberia o que o CLI de cada usuário aceita — fica como evolução, não foi necessário.

## 4. Mecanismo implementado

- `cw/model_catalog.py` (puro, testável): validação de ID, `parse_cli_models`, `merge_models`, `ModelCatalog` (cache em `claude_web_model_catalog.json`, backoff 5 min → 6 h, intervalo manual mínimo 15 s, 1 consulta por vez, timeout 25 s).
- `claude_web.py`: `_probe_cli_models()` abre um `ClaudeSDKClient` **só com `connect()` + `get_server_info()` + `disconnect()`** (nunca `query`), com o mesmo CLI/ambiente das sessões, `setting_sources=[]`, pasta própria. A conta que vem na resposta é descartada.
- Segundo plano: tarefa no `lifespan` (espera 20 s após subir; consulta a cada 6 h quando deu certo; falha → backoff). **Não bloqueia** a inicialização nem o envio.
- `GET /api/models` devolve a lista **única mesclada**: base (API real ou embutida) + descobertos (novos no topo) + IDs personalizados, com `source`, `verified`, `is_new` (14 dias), `min_cli`, `cli_warning` e `catalog{last_ok,error,installed_cli,...}`. `POST /api/models/refresh` = botão "Atualizar modelos".
- Embutida: acrescentados 5.6 e Fable 5.2 (sem preço/contexto: não divulgados no que foi verificado → **nada inventado**); aparecem como **"não verificado"** até o CLI listá-los.
- ID personalizado: `POST /api/tab_model` e `/api/default_model` validam `^[A-Za-z0-9][A-Za-z0-9._:@\[\]-]{0,99}$` (não começa com `-`, sem espaço/aspas/`;&|$\`<>()`/barras); o ID vai ao SDK como **um argumento**; só é lembrado com `custom:true`.
- Erro de modelo: se o ID é personalizado, não consta no CLI ou a versão está abaixo do mínimo, o evento `model_unavailable` traz `action: claude_runtime` e o texto "não é suportado por esta versão do Claude Code — atualize em Diagnóstico → Motor Claude" + botão que abre o painel existente. **Nenhuma atualização automática.**
- Preservado: aliases (`opus`, `sonnet`… continuam conhecidos), IDs gravados em abas antigas (inclusive `claude-haiku-4-5` ≠ `…-20251001`), `CLAUDE_MODEL`/`DEFAULT_TAB_MODEL_ID` (**não mudados**: um modelo novo nunca vira padrão sozinho).

## 5. Limitações

- Acesso real da conta ao 5.6 não foi provado (exigiria inferência) — por isso "não verificado" para o que o CLI não lista.
- O catálogo reflete a versão do CLI **instalada**: CLI antigo não lista o 5.6; o aviso aponta atualizar o Claude Code (manual).
- O `initialize` abre um processo do CLI curto (≈1 s) a cada consulta; fora do horário de uso ou com CLI ausente, falha com backoff e a última lista é mantida.
- Descrições dos modelos descobertos vêm em inglês do CLI; preços/contexto só existem para os que já estavam na lista embutida.
- Se a Anthropic mudar o formato do `initialize`, a consulta falha (contada como falha) e o Órbita segue com a lista embutida + cache.
- Seletor do Brain: não há seletor próprio hoje (usa o padrão); o ID personalizado para o padrão está em Configurações → Modelos.

## 6. Rollback

Reverter os commits da P10.1.30 (backend e front são aditivos). Dados: o arquivo `claude_web_model_catalog.json` pode ser apagado sem efeito colateral (a lista volta à embutida). Nenhuma migração, nenhum dado de usuário alterado.

## 7. Roteiro de teste manual (3 passos, depois de instalar a candidata)

1. Abra uma aba → **⋯ → Modelo**. Confira se **Opus 5.6** e **Sonnet 5.6** aparecem (com "novo" e sem "não verificado" se o CLI os listou) e o horário em "Atualizado hoje às…". Toque em **Atualizar modelos**.
2. Escolha **Sonnet 5.6** na aba (ou digite `claude-sonnet-5-6` em "ID de modelo personalizado") e envie uma mensagem curta ("diga oi"). O cabeçalho deve passar a mostrar o modelo real; se vier erro, deve dizer "não suportado por esta versão… Diagnóstico → Motor Claude".
3. Em **Configurações → Modelos**, defina o 5.6 como padrão, abra uma aba nova e confirme que ela nasce com ele; abas antigas devem manter o modelo que tinham.

## 8. Validação (2026-12-25)

**Executado:**
- `pytest` completo: **2099 passed, 5 skipped** (9 min 35 s); inclui 62 testes novos (`test_p10_1_30_modelos_dinamicos.py`: descoberta, falha, timeout, cache, backoff, dedup, injeção, abas antigas, preferência, aviso de versão, erro de modelo não suportado com CLI simulado, sondador sem `query`).
- `node --test`: 57 passed (3 novos, `modelId.test.mjs`). `npm run lint` + `vite build`: ok.
- E2E Chromium (`frontend/e2e/p10-1-30/check.py`, backend simulado): **48 verificações ok** em desktop 1280/mobile 390 × escuro/claro; prints em `p10-1-30-evidencias/`.
- Sondagem real do `initialize` do CLI 2.1.358 (sem prompt): 15 modelos em 0,8 s.
- Regressão achada e corrigida: `test_p1_1_runtime` assumia CLI embutido 2.1.337 compatível com todos os modelos; com o mínimo 2.1.354 do 5.6, 2.1.337 agora reprova (teste atualizado). `test_turno_automatico_com_disco_lento` falhou uma vez sob carga concorrente e passa isolado e na suíte completa (flaky de tempo, também passa na master).
- **Dry-run oficial** `release.yml` (sem tag), run 51866061552 no commit `ceb1a07`: Windows, macOS ARM e macOS Intel **success**; job `release` pulado (esperado).

**Só validado estaticamente / não feito:** instalação dos instaladores gerados, o seletor com Brain real, e qualquer envio real ao Claude (proibido: sem inferência). Acesso da conta ao 5.6: não verificado.
