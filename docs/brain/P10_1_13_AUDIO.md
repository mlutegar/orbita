# P10.1.13 — Áudio, microfone e transcrição no Brain (Trilha B)

Base: `v0.2.0-rc30` (a4aa6b3). Branch `p10.1.13-brain-audio`. Sem VERSION/CHANGELOG/controle central, sem merge/tag/release/deploy.

## Resultado em uma frase

O composer do Brain ganhou o botão de microfone (gravar → transcrever → **rascunho editável**, nunca envia), mais envio de arquivo de áudio, com backend autenticado e limitado. **Atualização P10.1.13.1:** Michel autorizou o download do modelo; o **Whisper local (modelo `base`) foi homologado de ponta a ponta no Brain e nas abas normais** (seção 9). Nenhuma API paga e nenhum áudio enviado a serviço externo.

## 1. Pipeline de áudio do IAZAN Assistente (eng-iazan) — somente leitura

Fonte: `eng-iazan/app/src/agente/transcricao.ts` e `docs/agente-telegram.md`.

| Item | Encontrado |
|---|---|
| Motor | API de transcrição da **OpenAI** (`POST https://api.openai.com/v1/audio/transcriptions`, modelo `whisper-1`, configurável por `TRANSCRICAO_MODELO`) |
| Autenticação | `OPENAI_API_KEY` no ambiente da VPS. Sem ela o bot funciona só por texto |
| Formatos | extensão decide: flac, mp3, mp4, mpeg, mpga, m4a, ogg, wav, webm; voz do Telegram (`.oga`/`.opus`) vira `audio.ogg`; sem conversão local |
| Idioma | `language=pt` fixo, `response_format=json` |
| Limites | 25 MB (limite da API), timeout 120 s |
| Pós-processamento | **nenhum** no código de transcrição; o agente responde primeiro "🎙 Entendi: …" para o usuário pegar nome trocado |
| Privacidade | o áudio **sai da VPS para a OpenAI**; log sem áudio, sem transcrição |
| Custo | cobrança por minuto da OpenAI (valor não medido aqui — **desconhecido**) |

O Órbita local (bot Telegram do próprio Órbita) já tinha `backend.transcribe` → `POST /api/transcribe` (`claude_web.py`, legado do InputBar das abas) que usa **openai-whisper local** (`load_model("base")`, `language="pt"`), exige ffmpeg e **baixa o modelo na primeira vez**.

Reaproveitado: contrato (idioma pt, limite de upload, timeout, erros sem detalhe, log sem conteúdo) e o motor local já previsto no Órbita. Nada de credencial foi copiado; VPS não acessada.

## 2. Motor escolhido e estado real

Interface de adaptadores (`cw/obrain/voice.py`):

| Motor | Custo | Áudio sai do PC? | Estado nesta máquina |
|---|---|---|---|
| `local_whisper` (padrão no `auto`) | zero | não | **indisponível**: pacote `openai-whisper` + torch CPU presentes, mas modelo `base` não está em disco e ffmpeg não está instalado. O Órbita **não baixa modelo sozinho** |
| `openai` | pago por minuto (desconhecido) | **sim** (api.openai.com) | desligado: exige `OPENAI_API_KEY` **e** consentimento gravado na configuração; nunca é fallback automático |
| `fake` | — | — | só em testes |

Decisão (menor atrito + custo zero): **Whisper local** como padrão. Para não depender de ffmpeg, o **navegador decodifica a gravação e envia WAV 16 kHz mono** (WebAudio `decodeAudioData`), e o servidor lê WAV com stdlib + numpy e entrega o vetor direto ao Whisper. Formatos não-WAV só são aceitos no servidor se houver ffmpeg no PATH.

**Para homologar o motor real** (depende de Michel): autorizar o download do modelo (`base` ≈ 140 MB, ou `tiny` ≈ 75 MB, licença MIT do openai-whisper e dos pesos) para `~/.cache/whisper/base.pt`, e então medir precisão em termos técnicos (P10, caminhos, siglas). Não feito: não baixei modelos nem usei API paga.

Dependências/licenças: openai-whisper (MIT), torch (BSD-3), numpy (BSD-3). Nenhuma nova no `requirements.txt` (a linha comentada já existia). Empacotamento: o instalador atual não inclui whisper/torch — por isso o ditado local só funciona onde o usuário instalar; senão o Brain mostra "nenhum motor disponível" com o motivo e continua funcionando por texto.

## 3. Arquitetura

```
ObrainChat ── useVoiceInput (ObrainVoice.jsx) ── voiceUtil.js (puro, testado em node)
   mic click ► getUserMedia (só no clique) ► MediaRecorder (webm/opus | mp4/aac | ogg)
   parar     ► decodeAudioData ► WAV 16 kHz mono ► POST /api/obrain/voice/transcribe?conv&uid&normalize
servidor: guard(admin + mesma origem) ► _conv_ok (projeto permitido) ► VoiceService
   corpo em fluxo (limite 16 MB) ► voice_tmp privado ► sniff por conteúdo ► WAV→PCM ► motor em thread (1 worker)
   ► {text, original, adjusted, engine, external, duration} ► temporário apagado ► rascunho no cliente
```

Rotas novas (`cw/obrain/routes.py`, 4 rotas): `GET voice/status`, `POST voice/config`, `POST voice/transcribe`, `POST voice/cancel`.

Arquivos novos: `cw/obrain/voice.py`, `frontend/src/utils/voiceUtil.js(+.test.mjs)`, `frontend/src/components/obrain/ObrainVoice.jsx`, `test_p10_1_13_voice.py`, `scripts/p101113_{server,e2e,bench}.py`.
**Arquivos compartilhados alterados (mudanças pequenas e aditivas)**: `cw/obrain/routes.py` (import + 4 handlers + 4 rotas), `frontend/src/components/obrain/ObrainChat.jsx` (3 linhas: hook, faixa, botão), `frontend/src/components/obrain/obrain.css` (bloco no fim). Não toca store/SQLite/listas/paginação, ZIP, memória, execução integrada, anexos, VERSION, CHANGELOG. **Sem migration.**

## 4. Comportamento e segurança

- **Rascunho, nunca envio**: o texto entra na posição do cursor (ou no fim, se o texto mudou durante a transcrição), preservando texto e anexos; o botão Enviar continua manual. Testado (E2E + HTTP: nº de mensagens e anexos pendentes inalterados).
- **Ajuste natural da fala** (determinístico, local, **sem Claude, sem custo**): remove só hesitações inequívocas ("hum", "ahn", "ééé", "é..."), limpa espaços e capitaliza o início. Preserva caminhos, siglas, identificadores com dígitos/underscore/ponto (P10.1.13, `C:\dev\app_x`, ERP). Nunca remove "é"/"e" comuns. Interface oferece **Usar texto original** e a chave **Ajustar fala** (lembrada em `localStorage`; também vai como `normalize=0`).
- **Idioma**: `pt` por padrão; parâmetro `lang` validado.
- **Permissão**: só no clique. Negada/ausente/em uso → mensagem própria + Tentar novamente/Descartar.
- **HTTP (Tailscale sem HTTPS)**: `isSecureContext=false` → explica que o navegador bloqueia o microfone, **não pede permissão**, e oferece "Transcrever um arquivo de áudio". Nenhuma porta aberta, nada muda no Tailscale/segurança.
- **Liberação de recursos**: tracks, timers, MediaRecorder e requisições liberados em parar, cancelar, erro, troca de projeto/conversa, `pagehide`, ocultar a página (para de gravar em segundo plano), microfone desconectado e desmontagem.
- **Backend**: admin + mesma origem + projeto permitido; isolamento por `(conversa, uid)`; limites **16 MB, 300 s, 1 transcrição por vez (429 se ocupado), timeout 120 s**; conteúdo validado por assinatura (RIFF/EBML/Ogg/ftyp/fLaC/MP3), não por nome; WAV com cabeçalho/PCM16 validado; temporário em pasta privada `voice_tmp` apagado em sucesso/erro/cancelamento/desconexão e **no reinício**; idempotência por `uid` (duplo clique/retry devolve o mesmo resultado em 3 min); cancelamento por cliente ou desconexão; motor em thread única (não bloqueia o loop; a thread do motor não é interrompível, por isso `busy` só libera quando ela termina). Sem shell com entrada do usuário (ffmpeg, se usado, por argv fixo). **Sem log de áudio/transcrição/segredos.** Áudio bruto **não é guardado** (sem retenção opcional).
- **Config** (`<DATA_DIR>/orbita_brain/voice.json`): `engine` = `auto` (só local) | `local_whisper` | `openai` | `off`; `openai_consent`. `auto` **nunca** cai para serviço pago, mesmo com consentimento e chave.

## 5. Formatos

| Origem | Situação |
|---|---|
| Gravação no navegador (webm/opus no Chrome/Edge/WebView2; mp4/aac no Safari/WKWebView; ogg) | convertida no navegador para WAV 16 kHz; **testado com microfone simulado do Chromium** (webm/opus). mp4/aac **não testado** (sem Safari/iPhone) |
| Arquivo `.wav` PCM16 8–48 kHz mono/estéreo | aceito e **testado** (sintético) |
| Arquivo mp3/m4a/ogg/webm/flac | decodificado no navegador quando o runtime suporta; **não prometido** — não testado além de webm |
| Servidor sem navegador-decode | só com ffmpeg no PATH; senão 415 "format_unsupported" |

## 6. Testes e métricas

- `test_p10_1_13_voice.py`: **20 testes** — ajuste (termos técnicos), WAV sintético, formato inválido/vazio/corrompido, limites de tamanho/duração, motor falho/vazio/indisponível, política "auto nunca usa pago", adaptador OpenAI com HTTP falso, duplo clique/idempotência, isolamento por conversa, desconexão, concorrência/timeout, limpeza no reinício, ausência de log de conteúdo, reamostragem 44,1 kHz estéreo, HTTP (auth, origem, projeto, config, sem envio).
- `voiceUtil.test.mjs`: **8 testes** (node) — detecção de formato/contexto, WAV, resample, inserção sem perda, original.
- **E2E Playwright** (`scripts/p101113_e2e.py`; Chromium com microfone simulado; backend real, motor falso; porta 8841, DATA_DIR isolado): **118 verificações, 0 falhas** — 1280/430/390/320 × claro/escuro (gravar, indicador, transcrever, cancelar, inserção com rascunho prévio, sem envio, tracks liberadas, original, composer fixo sem rolagem horizontal, altura ociosa idêntica), cancelar gravação, duplo clique, cancelar transcrição, erro de motor + retry, troca de projeto durante a gravação, upload de áudio e de não-áudio, permissão negada, HTTP inseguro, duas janelas, rede interrompida + retry.
- Lint e build do frontend: ok.
- Suíte Python completa: ver seção 8 (resultado final).
- **Benchmark sintético** (motor falso, `scripts/p101113_bench.py`): áudio 5 s/60 s/300 s (9,6 MB) → pipeline ≈ 0,2–0,5 s sobre o motor; **lag máx. do event loop 14–17 ms**; pico de memória 6/10/48 MB; 0 temporários restantes. **Tempo e precisão do Whisper real: NÃO medidos** (modelo ausente).
- Não testados por falta de aparelho/conexão: iPhone/Safari, macOS/WKWebView, Windows/WebView2 empacotado, Tailscale real, teclado virtual real (E2E só com viewport móvel), fone Bluetooth.

## 7. Riscos, limitações e rollback

- **Sem motor real configurado, o ditado não transcreve** (mostra o motivo). Falta decisão de Michel: baixar modelo local (custo zero) ou habilitar OpenAI (pago, áudio sai do PC; custo **desconhecido**).
- Whisper local em CPU: latência real desconhecida; thread do motor não cancela (ocupa 1 worker até terminar; novas requisições recebem 429).
- Decodificação no navegador depende do runtime; áudio longo (até 5 min) usa memória do aparelho.
- A faixa de estado aumenta o composer **só enquanto** grava/transcreve/erro/aviso.
- `test_p3_4_remote_update.py::test_falha_local_descongela` falha ("tamanho do instalador 351 ≠ 350") na minha árvore; não toca em áudio. Não confirmado na master por restrição de não escrever nela — recomendo conferir lá.
- **Rollback**: reverter o commit P10.1.13 (aditivo, sem migration). Alternativa sem reverter: `POST voice/config {"engine":"off"}`. `voice.json` e `voice_tmp` podem ser apagados.
- `static/index.html` aparece modificado no worktree por build local (artefato, já estava assim antes); **não foi commitado**.

## 8. Resultado da suíte completa

- Suíte Python completa (Python 3.12; após P10.1.13.1: **1897 passed**, antes 1895): **1895 passed, 4 skipped**, 1 deselecionado (`test_falha_local_descongela`, ver seção 7). Inclui os 20 testes novos, anexos (P10.1.6), execução integrada (P10.1.12) e recuperação.
- E2E de regressão do composer/anexos (`scripts/p101111_e2e.py`, P10.1.11.1): **82 verificações, 0 falhas** com o microfone presente.
- Testes pesados rodados em sequência na minha máquina; **não** combinei janela exclusiva com a Trilha A (a coordenar pelo integrador antes da homologação conjunta).
- Não executado: E2E de anexos P10.1.6 (`scripts/p1016_e2e.py`) — cobertos apenas pela suíte Python.

## 9. P10.1.13.1 — Ditado universal (Whisper local real + abas normais)

Autorizado por Michel: baixar `base` (avaliar `tiny` se ruim); **sem API paga, sem serviço externo**; microfone também nas abas normais; prints reais sintéticos em `Desktop/ORBITA/P10.1.13.1-DITADO-UNIVERSAL` (a Área de Trabalho do usuário é `C:\Users\mlute\OneDrive\Área de Trabalho`; a pasta foi criada lá).

**Modelo**: `base.pt` (138,5 MB) e `tiny.pt` (72 MB) baixados para `~/.cache/whisper` (download do próprio pacote openai-whisper, uma vez; nenhum áudio saiu do PC). Escolhido **`base`**.

**Benchmark real** (fala sintética pt-BR do SAPI "Maria", 3 frases com termos técnicos; CPU, sem GPU; `scripts/p101131_stt_bench.py`, saída em `benchmark-whisper-local.txt` na pasta de evidências):

| Modelo | Velocidade (x tempo real, sem carga) | Termos técnicos |
|---|---|---|
| base + vocabulário do domínio | ≈ 0,5–0,9x (≈ 4–8 s para 9 s de fala; 1ª chamada inclui carga do modelo, 5–15 s) | "Brain", "SQLite", "ERP", "P10.1.13", "0.2" corretos; falha em "Tailscale" e em caminhos falados ("barra dev barra app") |
| tiny + vocabulário | ≈ 0,3–0,6x | pior: "Squelite", "P10.1.3", "RRP", troca palavras |

Sem o vocabulário do domínio o `base` errava "Brain" (→ "brêmio"), "SQLite" (→ "Sql") e "ERP" (→ "ERRP"). Por isso o `LocalWhisperEngine` passa um `initial_prompt` com os termos do Órbita (`ORBITA_WHISPER_PROMPT` troca/zera). Limite da medição: uma única voz sintética; fala humana real e outros sotaques **não** foram medidos (números de produção podem diferir). Tempos do benchmark final foram coletados com a suíte Python rodando em paralelo (valores inflados); os da tabela são os medidos antes, sem concorrência.

**Abas normais**: o `InputBar` do Claude Code perdeu o código legado (MediaRecorder + `/api/transcribe`, que exigia ffmpeg e baixava modelo) e usa o **mesmo hook `useVoiceInput` e o mesmo `VoiceService`** do Brain (rotas `GET /api/voice/status`, `POST /api/voice/transcribe`, `POST /api/voice/cancel` em `claude_web.py`; escopo `tab:<chave>`, autenticado + mesma origem, mesma instância/limites/limpeza via `voice.get_service`). Texto entra no rascunho da aba, preservando o anterior; **não envia**. `POST /api/transcribe` (legado) foi mantido só para o bot Telegram. O botão agora aparece também sem MediaRecorder/HTTPS, com a explicação e o upload de arquivo. O botão "Melhorar prompt" existente (usa o Claude CLI) não foi alterado nem é chamado pelo ditado.

**Evidência real** (`scripts/p101131_server.py` + `p101131_evidence.py`; Chromium com microfone simulado alimentado pelo WAV sintético → conversão no navegador → Whisper `base` real): em Brain e aba normal, desktop 1280 e mobile 390, fluxo gravar → transcrever → rascunho com **"Rascunho que deve ser preservado. Preciso que o Brain resuma a decisão sobre o banco SQLite e a migração para a versão 0.2."**, 0 mensagens enviadas, sem erros de página; 16 prints + `resultado-e2e-real.json`. Transcrição levou ≈ 1,5–2,8 s no E2E.

**Testes após a mudança**: `test_p10_1_13_voice.py` 22 testes (2 novos: aba normal e instância compartilhada); E2E do Brain com motor falso 118/118 (seletores ajustados: há dois compositores montados, um oculto); lint ok.
Limitação mantida: iPhone/Safari, macOS/WKWebView, Tailscale real e app empacotado **não** homologados (microfone simulado do Chromium; fala humana não testada). O instalador atual não inclui whisper/torch/modelo — o ditado local só funciona onde esses estiverem instalados (cabe ao integrador decidir empacotamento/instalação guiada).
Rollback: reverter os commits P10.1.13/P10.1.13.1; `engine: off` em `voice/config` desliga sem reverter; modelos podem ser apagados de `~/.cache/whisper`.

## 10. Integração e app empacotado (rc31)

* **Problema:** o instalador (PyInstaller) não inclui `openai-whisper`, `torch`, `numpy` nem o modelo; `import whisper` dentro do `Orbita.exe` falha mesmo onde o ambiente de desenvolvimento funciona.
* **Adaptação mínima (`cw/obrain/voice.py`):** no app empacotado (ou quando há `whisper_python` configurado) o motor `local_whisper` roda num **subprocesso** do Python que o usuário informou, `POST /api/obrain/voice/config {"whisper_python": "<caminho>\\python.exe"}` (só administrador, mesma origem). O caminho é validado (absoluto, arquivo existente, nome `python*`); a disponibilidade é checada **sem executar nada** (procura `whisper/` e `torch/` no `site-packages`); o worker é um código **fixo** passado por `-c` (argv fixo, sem shell, sem entrada do usuário no código), ambiente mínimo (sem chaves/tokens), `timeout` abaixo do limite do serviço, WAV 16 kHz já validado pelo servidor, e **não baixa modelo** (falta de `~/.cache/whisper/base.pt` vira erro claro). Nenhum caminho pessoal fixo no código. Sem o Python configurado: mensagem acionável, sem fallback pago. Limites, autenticação, concorrência (1), idempotência e limpeza dos temporários são os mesmos.
* **Custo conhecido:** o modelo é carregado a cada transcrição (subprocesso por chamada): ≈ 8 s para 8,7 s de fala (a 1ª chamada a frio levou 21 s). Worker persistente = melhoria futura.
* **Validação no executável empacotado** (build oficial `build_win.ps1`/PyInstaller/Inno, porta 8851, dados isolados, `--no-window`, processo = `dist\Orbita\Orbita.exe`): sem Python configurado → 503 com mensagem clara; caminho relativo e `cmd.exe` recusados; com o Python configurado, Whisper `base` real: texto *"Preciso que o Brain resuma a decisão sobre o banco SQLite e a migração para a versão 0.2."* (Brain 8,3 s; aba normal 7,8 s); 0 mensagens enviadas; idempotência; áudio inválido 415; 0 temporários. Interface no executável (Chromium com microfone simulado, desktop 1280 e mobile 390; Brain e aba): rascunho prévio preservado, transcrição inserida, nada enviado, 0 erros de página. Evidências: `…\P10.1.13.1-DITADO-UNIVERSAL\executavel-empacotado\`.
* **Exigido em outro computador:** Python 3.12 (ou compatível) com `openai-whisper` + `torch` + `numpy` e o modelo `base` em `~/.cache/whisper`, e a configuração do caminho acima. **P10.1.13.2 (instalador/gerenciador automático do Whisper) é futuro e NÃO foi implementado.**
* **Não homologado:** fala humana real, iPhone/Safari, macOS/WKWebView, Tailscale físico, instalador rodando de fato instalado (o teste usou a pasta `dist` empacotada, não a instalação em uso).
