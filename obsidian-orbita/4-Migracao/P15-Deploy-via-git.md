# P15 · Deploy do Órbita no kvm8 via git

Painel: [[0-Painel/README|🏠 Painel]] · Anterior: [[4-Migracao/P12-Migracao-codigo-local|P12]] · Auth: [[1-Autenticacao/Autenticacao|📝 Autenticação]]

## Fluxo

`commit local → .\deploy-orbita.ps1 → push (master) → git pull --ff-only no kvm8 → docker compose build → up -d → ping`

- Remoto: `github.com/mlutegar/orbita` (**privado**), branch `master` (não renomear).
- kvm8: `/root/orbita/app` é checkout git (clone por deploy key **read-only** `~/.ssh/orbita_deploy`, alias `github-orbita`).
- Dados continuam em `/root/orbita/{data,claude-home,workspace,pgdata}` (fora do checkout). Projeto compose fixo: `name: orbita`.
- `app-old` (tar+scp do P12) e `/root/orbita/backup/` (tar do app e `.env`, 600) ficam até a validação.

## Usar o `deploy-orbita.ps1`

```powershell
.\deploy-orbita.ps1            # build --no-cache (lento: PyPI baixa ~350 MB)
.\deploy-orbita.ps1 -UseCache  # só o código mudou: rápido
```

Exige working tree limpo e branch `master`. Se o pull, o build/up ou o ping falharem, imprime o comando para voltar ao commit anterior:
`ssh kvm8 "cd /root/orbita/app && git reset --hard <sha> && docker compose build --no-cache && docker compose up -d"`.

## Segurança feita neste prompt

- Token legado removido do código: só `CLAUDE_WEB_TOKEN`; sem ela, token aleatório em `<data>/claude_web_token.txt` (600), nunca no log (banner só em terminal interativo).
- `DB_PASSWORD` obrigatório no compose; `reset_password.py` sem senha padrão.
- `.dockerignore`: imagem sem `.env` nem `.git`.
- Scripts manuais (`check_users.py`, `test_login.py`, `test_register_*.py`) no `.gitignore` e no `collect_ignore`.
- `refs/original` apagado. **Stash `stash@{0}` (16/ago) mantido** à espera de decisão.

## Pendências de segurança (decisão sua)

1. `..claude_web_deploy.tar.gz` ficou no **histórico** (commit `8288380`, já no GitHub privado): logs, `claude_web_config.json` (ntfy_topic), token legado, 1 trecho tipo chave Google e 5 JWTs. Saiu do índice; remover do histórico exige reescrita + force-push. Rotacionar chave Gemini, tokens e `ntfy_topic`.
2. Falhas de ordem na suíte completa: `test_model_source_of_truth`/`test_queue` poluem estado global e quebram `test_sessions` (pré-existente; na ordem usada, 95 passam).

## Conferências (kvm8, depois do deploy)

users=0 · tabelas `messages`, `user_sessions`, `users` · extensões `plpgsql`, `vector` · 6 grupos · abas `/app` e `/root/plataforma` · mesmos mounts, nenhum volume novo · DB sem recriação · ping 200 · TaskFlow 301 e mrender 200.
