# ✅ Testes e verificação

Voltar ao [[painel]]. Relacionado: [[fix-backend]], [[fix-frontend]].

## Testes automatizados (sem gastar créditos)
Arquivo: `test_model_source_of_truth.py` (raiz do projeto). **Não** faz chamadas reais ao
Claude — simula os eventos `init`/`result` com o campo `model` em fixtures.

Cenários cobertos:
1. init divergente → captura o modelo real e emite `tab_actual_model`.
2. manual com modelo igual → sem divergência.
3. modo Auto → reporta o modelo real escolhido (fallback antes do init).
4. parsing estilo `_handle_msg` (init + result).
5. fonte única de modelos tem preço por MTok estruturado.

Rodar:
```
python test_model_source_of_truth.py
```

Frontend: `npm run build` (inclui `eslint`) passa limpo.

## Roteiro de verificação manual
1. Abrir uma aba Claude.
2. No menu "Modelo", escolher **Haiku 4.5** (mais barato).
3. Enviar uma mensagem curta.
4. Conferir que **batem** com o modelo reportado no `init`:
   - rótulo do header;
   - ✓ "em uso" no menu "Modelo";
   - custo da aba.
5. Se `selecionado ≠ real`, o aviso `⚠ … — Aplicar` aparece e o botão reaplica o selecionado.
