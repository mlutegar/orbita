# P10.1.23.3 — Resposta falada com edge-tts (relatório próprio)

Branch `feat/p10.1.23.3-edge-tts` (base rc31 `35efd1d`). Status: implementado e validado; **publicação deixada ao integrador** (RC32 em andamento; VERSION/CHANGELOG intocados).

## Avaliação do edge-tts
- Origem: `rany2/edge-tts` (PyPI `edge-tts` 7.4.2). Cliente **não oficial** do endpoint "Ler em voz alta" do Microsoft Edge; edge-tts.com/ não é API oficial. Sem contrato: o serviço pode mudar, limitar ou bloquear, e **não há garantia de gratuidade/ilimitado**.
- Licença: LGPL-3.0-only (srt.py MIT). Empacotado em onedir (PyInstaller) permanece substituível; **pendência: integrador/jurídico confirmar atribuição/aviso LGPL no instalador**.
- Dependências novas: aiohttp (+ aiohappyeyeballs, aiosignal, frozenlist, multidict, propcache, yarl), certifi, tabulate. `requirements.lock` regenerado só com adições (+hashes).

## O que mudou
- `cw/tts.py` + rotas `/api/tts/{status,speak,cancel}`: exige `consent:true`, higieniza texto (sem código, comandos, links, caminhos, segredos; máx. 3000 caracteres), voz restrita a 3 pt-BR, áudio só em memória (sem arquivo temporário), cancelamento da síntese pendente. Sem fallback pago.
- `frontend/src/utils/tts.js` (controlador único: nada sobrepõe entre Brain/abas; Esc para e não repassa ao interromper execução) e `TtsButton.jsx` (Ouvir/Parar, ⚙ voz/leitura automática desligada por padrão/revogar, modal de consentimento). Integrado em `Message.jsx` (abas) e `ObrainChat.jsx` (Brain). Só texto final de assistente; auto só para resposta que terminou de chegar na sessão e 1x por id (sem histórico/reconexão).
- `build/orbita.spec`: hiddenimports `edge_tts`, `aiohttp`.

## Verificações
1. Síntese real pt-BR (texto sintético, uso externo autorizado): OK, MP3 ~19 KB via rota `/api/tts/speak` isolada.
2. `frontend/e2e/p10-1-23-3/tts_controller.test.mjs`: parar, Esc, alternar respostas/abas sem duplicidade, auto 1x, revogação do blob: OK.
3. Build do frontend + lint OK; rota isolada (dados sintéticos): 403 sem consentimento, 502 `network` em erro de rede; `test_p10_1_23_3_tts.py` 6 passed.

## Não testado / limitações
- Executável PyInstaller (instalado) não foi gerado/executado: validar no dry-run oficial (incluir `edge_tts`/`aiohttp` no pacote).
- Reprodução de áudio em navegador/janela real (pywebview/WebView2) e iPhone/Safari (autoplay exige gesto: a leitura automática pode ser bloqueada) não testadas; sem prints.
- Dependência de rede e de serviço de terceiros; pode falhar a qualquer momento.

## Pendências
Publicação no canal Teste (integrador, após RC32); conferência LGPL; teste manual do botão Ouvir no app.
