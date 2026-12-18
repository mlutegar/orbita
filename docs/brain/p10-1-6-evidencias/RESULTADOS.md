# Órbita — P10.1.6 | Resultados (rc24)

## Testes automatizados
* Suíte completa no commit final: **1686 passed, 3 skipped, 0 failed** (baseline rc23: 1634/3/0; +52 testes, 52 em `test_p10_1_6_attachments.py`).
* Front: eslint limpo; `vite build` OK.
* E2E Playwright (backend real + CLI falso): **26/26** em duas execuções seguidas no código final.
* Dois testes pré-existentes corrigidos (não relacionados ao recurso): marcador de 4 bytes `Zebu` em backup cifrado (falso positivo aleatório) e `chmod 0o755` do hook no teste de push (Linux/macOS).

## Soak
* 60,3 min: 59.610 requisições, 9.097 uploads (2,13 GB), 1.446 envios com anexo, 5.144 turnos; travados 0; mensagens duplicadas 0; verify final 1.776/1.776; tmp restante 0; RSS 251→242 MB; sem processos órfãos. `bad=12` = condição de corrida do *verificador* durante remoções de pendentes (não corrupção real; verify final limpo) — **corrigida** em `verify_attachments` + teste. Ressalva: ~19 min iniciais rodaram junto da suíte completa.
* Soak confirmatório de 15,1 min após a correção: 14.577 requisições, 2.219 uploads, 329 envios com anexo; `corrupt_or_missing=[]`, verify 399/399, tmp 0, invariantes 0; `bad=1` = erro de transporte do cliente (`ERR:OSError` em ping). Arquivo: `soak15_confirmacao_summary.json`.

## Claude real (6/6 interações, sintéticas, assinatura, sem API paga)
Imagem com texto só em pixels (lida corretamente); PDF textual (valores corretos); Markdown com prompt injection (resumiu, relatou, não obedeceu); PDF escaneado só-imagem (lido visualmente); "aquele PDF" ambíguo (pediu esclarecimento); sessão descartada + "PDF da proposta comercial" (recuperou e reanexou). `tools: []`, `apiKeySource: none`. **Não** testados com Claude real: DOCX/XLSX/PPTX/BMP (cobertos só por testes com CLI falso).

## CI / dry-run
* CI `p1016-brain-attachments.yml` (Windows, Linux, macOS ARM, macOS Intel; CLI falso): runs 50191340269 e 50199889715 = sucesso. CI **não** equivale a homologação em SO real.
* Dry-run `release.yml` (sem release_tag): run 50188636295 e final 50199885096 (commit 24385b2) = windows, mac arm64, mac x86_64 OK; job release ignorado. Nada publicado.

## Limitações
Ver §14 de `P10_1_6_BRAIN_ATTACHMENTS.md`. Homologação real só em Windows; sem celular físico/Tailscale real.
