# RC32 — Integração das cinco trilhas (versão 0.2.0-rc32)

Base: master `35efd1d` (rc31). Branch `integration/rc32`. Cada trilha integrada uma única vez (merge --no-ff). Único conflito: lista de rotas em `claude_web.py` (mantidas `/api/voice/config` e `/api/tts/*`).

| Trilha | Branch / commit | Conteúdo |
|---|---|---|
| A P10.1.17/18 | `p10.1.17-18-interrupt-single-instance` `cbaa260` | cancelamento por `msg_id`, conferência de saúde em falha de rede, mutex Windows por perfil |
| B P10.1.19 | `p10.1.19-brain-preservacao` `26e045f` | preserva texto público entre consultas do Brain |
| C P10.1.22 | `p10.1.22-modais-mobile` `a4f8223` | CSS dos modais (dvh, safe area, ações fixas) |
| D P10.1.13.2 | `feat/rc32-groq-voice` `919f86c` (impl. `bfd168e`) | ditado pela Groq whisper-large-v3 (consentimento, sem fallback) |
| E P10.1.23.3 | `feat/p10.1.23.3-edge-tts` `c07328e` | resposta falada com edge-tts (Ouvir/Parar, consentimento) |

## Ajustes do integrador
- `ExecRunPanel`: o botão "Cancelar execução" agora passa `run.id` (= `msg_id`) a `interrupt()`. Sem isso a proteção de clique atrasado (A) ficava inativa na interface. O botão genérico da aba/menu **não** passa `msg_id` de propósito (execuções vindas da fila/outros caminhos podem ter outro id e o servidor responderia "já terminou" sem cancelar).
- `THIRD_PARTY_NOTICES.txt` (edge-tts LGPL-3.0 e dependências), incluído no instalador (`installer.iss`) e no pacote (`orbita.spec`).
- `VERSION`/`CHANGELOG` 0.2.0-rc32. `static/index.html` é artefato de build regenerado.
- Sem migração de banco (v10), compatível com rc31; rollback = reinstalar rc31 (dados em `%APPDATA%\Orbita` não são tocados).

## Testes e resultados
- Python: suíte por arquivo (cada arquivo isolado, timeout 150 s): todos passam, exceto 5 falhas **idênticas na master 35efd1d** (sem regressão): `test_appwindow::activate_existing_com_app_rodando`, `test_p1_2_1::force_kill_so_orfaos`, `test_p34::no_subprocess_call_without_no_window` (scripts/p101131b_pkg_test.py), `test_p10_1_1_persistent::http_cancelar_e_politicas_de_acesso`; `test_p10_1_4_onboarding` fica sem terminar (também na master; 11 pontos passam antes do travamento). `test_p10_1_13_voice` passa 32/32 com numpy instalado (numpy não está em requirements; 1 teste de reamostragem depende dele).
- Lint + build do frontend OK (avisos de CSS `:is()` já existentes). Node: `tts_controller.test.mjs` 1/1.
- A (mutex, código-fonte, perfil/porta isolados, PIDs próprios): 2 lançamentos simultâneos → 1 servidor, o outro "já aberto, janela trazida para frente"; outro perfil adquire normalmente; após kill forçado do dono o relançamento assume. Foco real da janela e nova janela interna: não testados (sem janela WebView2). Executável empacotado: só no dry-run do CI.
- B (Playwright + mock, backend real): duas consultas com 3 trechos na ordem, uma vez cada; sem protocolo; recarga e recarga no meio do stream sem duplicar; falha após consulta preserva o texto; cancelamento sem protocolo. Reconexão SSE só via recarga.
- C (Chromium emulado, ExecuteDialog React real, prompt de ~25 mil caracteres): 320/390/430, 390x420 (teclado simulado), 844x390, 1280; claro/escuro. Executar/Cancelar/cabeçalho dentro da viewport mesmo após rolar o textarea, alvos ≥44 px, sem overflow, sem erro JS; duplo clique = 1 execução. Modais de anexos: só herdam max-height/safe-area; **não** testados visualmente.
- D (Playwright com `urlopen` simulado + chave falsa): consentimento pedido uma vez, rascunho preservado, requisição com whisper-large-v3/pt/temperatura 0/Bearer correto, 401 → mensagem acionável sem a chave, rascunho preservado; chave ausente de log e dados. **Groq real NÃO chamada (sem chave/autorização de custo): NÃO HOMOLOGADO.**
- E: síntese real de texto sintético (MP3 18 KB), 403 sem consentimento, cancelamento, filtro remove código/comando/URL/token. Reprodução no navegador/WebView2/Safari e `edge_tts`/`aiohttp` no executável: validar no dry-run/instalado.
- Mock ≠ emulação ≠ executável ≠ dispositivo: nada aqui foi feito em iPhone, macOS, Tailscale ou WebView2 reais.

## Riscos / pendências
- `GROQ_API_KEY` carregada no `os.environ` é herdada por terminais/sessões filhas (como `OPENAI_API_KEY`); não é exposta pela API/UI/log.
- `window.confirm` do consentimento Groq: depende de o WebView2 exibir o diálogo (a validar no app instalado).
- edge-tts: serviço não oficial, pode falhar/mudar a qualquer momento; sem promessa de gratuidade; LGPL-3.0 (aviso incluído; biblioteca substituível no pacote onedir). Revisão jurídica não feita.
- iPhone/Safari: autoplay do áudio pode exigir gesto.

## Publicação (canal Teste)
- Commit `76a03dc` na master (fast-forward, sem force push); tag `v0.2.0-rc32` (pré-lançamento). Dry-run oficial no mesmo commit: Windows, Mac arm64 e Mac Intel verdes (o 1º dry-run, em `57194cf`, falhou na varredura de segredos por `certifi/cacert.pem`; corrigido liberando só esse caminho público).
- SHA256: `Orbita-Setup-0.2.0-rc32.exe` e343c8c7dca7a093678854be76c908fea18793aa06e9248694a413041b9398f6 (28 576 008 B); arm64.dmg f0668155ff0a57641243fa27b7bc4a173a1a2343babfc6cdc978a8c4d2deb62f (32 024 272 B); intel.dmg 1213134bedb0b1bcb8fc6ed421c981b1d564b162db5651774db5ad8ec893365f (33 159 782 B). Tamanhos e hashes conferem com `latest.json`; assinatura Ed25519 válida (`load_manifest`; manifesto adulterado é rejeitado); `is_newer(rc32, rc31)` = verdadeiro. Atualização rc31→rc32 real no app instalado: **não** executada (não se reinicia a instância em uso).
- Rollback: o canal Teste aceita só versão maior; para voltar, reinstalar manualmente o instalador da rc31 (tag `v0.2.0-rc31`) ou publicar rc33 com o revert. Dados em `%APPDATA%\Orbita` intactos (sem migração).
