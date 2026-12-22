# P10.1.17 + P10.1.18 — Interrupção e instância única (RC32)

Base: 35efd1d (rc31). Branch: `p10.1.17-18-interrupt-single-instance`.

## P10.1.17
- Causa: o `catch` do `interrupt()` (useTabActions.js) disparava em falha de rede/15 s e deixava `cancelRequested` preso, sem checar o estado real. Também ficava preso quando a execução já tinha terminado ("Nada em execução").
- Contrato: o botão é **cancelar execução ativa** (`/api/exec/cancel`, por aba, cooperativo, só confirma no fim real); não é "bloquear novos envios".
- Correção: sem resposta, confere `/api/exec/health` antes de declarar erro; desfaz "cancelando" quando nada roda; `msg_id` opcional no servidor ignora clique atrasado de execução antiga (não cancela a mais nova). Cancelamento é por `key` da aba (nunca outras abas).
## P10.1.18
- `cw/lifecycle.py`: mutex nomeado `Local\OrbitaInstance-<hash da pasta de dados>` (atômico, por usuário/perfil, liberado pelo SO se o processo morrer). `main()` espera até 12 s (inicialização simultânea/atualização), foca a janela existente e sai sem subir backend; dono travado segue o fluxo antigo de takeover. Perfil/porta de teste isolados não colidem. Novas janelas internas (`/api/app/windows/new`) inalteradas.
## Testes
`test_p10_1_17_18.py` (3 ok) + `test_appwindow.py`/`test_p38.py` (69 ok).
## Não testado
Frontend (lint/build/e2e: sem node_modules na worktree), app instalado real, atualização real, Claude real.
