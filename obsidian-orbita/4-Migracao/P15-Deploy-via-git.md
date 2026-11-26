# P15 · Deploy do Órbita no kvm8 via git

Painel: [[0-Painel/README|🏠 Painel]] · Anterior: [[4-Migracao/P12-Migracao-codigo-local|P12]] · Auth: [[1-Autenticacao/Autenticacao|📝 Autenticação]]

## Status (2026-11-26)

- [x] Fase 1 · limpeza e commits em blocos
- [x] Fase 2 · remoto (GitHub privado) e push em `master`
- [x] Fase 3 · deploy key read-only no kvm8
- [x] Fase 4 · `/root/orbita/app` virou checkout git, dados intactos
- [x] Fase 5 · `deploy-orbita.ps1` testado de ponta a ponta
- [x] Reescrita do histórico (`git filter-repo`) + force-push + re-clone do kvm8
- [ ] **Rotacionar segredos vazados** (ver [[#Segredos vazados]]) e pedir limpeza ao suporte do GitHub

## Fluxo

`commit local → .\deploy-orbita.ps1 → push (master) → git pull --ff-only no kvm8 → docker compose build → up -d → ping`

- Remoto: `github.com/mlutegar/orbita` (**privado**), branch `master` (não renomear). Colaboradores: mlutegar, marinarufino.
- kvm8: `/root/orbita/app` é checkout git (deploy key **read-only** `~/.ssh/orbita_deploy`, alias `github-orbita`).
- Dados em `/root/orbita/{data,claude-home,workspace,pgdata}` (fora do checkout). Projeto compose fixo: `name: orbita`.
- `app-old` (tar+scp do P12) e `/root/orbita/backup/` (tar do app e `.env`, 600) ficam até a validação. `app-prev-prerewrite` é o checkout antigo (já sem `.git` e sem o tarball): apagar quando quiser.

## Usar o `deploy-orbita.ps1`

```powershell
.\deploy-orbita.ps1            # build --no-cache (lento: PyPI baixa ~350 MB)
.\deploy-orbita.ps1 -UseCache  # só o código mudou: rápido
```

Exige working tree limpo e branch `master`. Se pull, build/up ou ping falharem, imprime o comando para voltar:
`ssh kvm8 "cd /root/orbita/app && git reset --hard <sha> && docker compose build --no-cache && docker compose up -d"`.

## Segurança feita

- Token legado removido do código: só `CLAUDE_WEB_TOKEN`; sem ela, token aleatório em `<data>/claude_web_token.txt` (600), nunca no log (banner só em terminal interativo).
- `DB_PASSWORD` obrigatório no compose; `reset_password.py` sem senha padrão.
- `.dockerignore`: imagem sem `.env` nem `.git`. `*.tar.gz` ignorado.
- Scripts manuais (`check_users.py`, `test_login.py`, `test_register_*.py`) no `.gitignore` e no `collect_ignore`.
- `refs/original` e o stash antigo apagados.

## Segredos vazados (estavam em `..claude_web_deploy.tar.gz`, commit `8288380`)

| # | Tipo | Serviço | Expira | Ação |
|---|---|---|---|---|
| 1 | JWT HS256 (user_id, roles, email) | backend próprio de pipeline (sem `iss`/`aud`) | **expirado** 2026-08-10 | nenhuma |
| 2 | JWT HS256 (idem) | idem | **expirado** 2026-08-13 | nenhuma |
| 3 | JWT ES256 de **sessão de usuário** | Supabase `ioeqzahlbihvdceywkhp` (`iss=…supabase.co/auth/v1`, `aud=authenticated`) | **expirado** 2026-06-26 | nenhuma |
| 4 | JWT HS256 **`role: service_role`** | Supabase, **mesmo projeto** `ioeqzahlbihvdceywkhp` (`iss=supabase`) | **VÁLIDO até 2036** | **ROTACIONAR** (ignora RLS) |

Também no tarball/histórico: 1 trecho com formato de chave Google (Gemini), `ntfy_topic` e o token legado do Órbita (ainda em uso no kvm2 até o corte).

Rotacionar: (a) Supabase → Project Settings → API → regenerar o JWT secret (invalida anon e service_role do projeto; atualizar os apps que usam); (b) chave Gemini; (c) trocar `ntfy_topic`; (d) token do kvm2 no corte (P13).

## Reescrita do histórico

- Backup: `C:\Users\mlute\orbita-backups\orbita-pre-filter-repo-20261126-130900.bundle` (verificado).
- `git filter-repo --invert-paths` em `..claude_web_deploy.tar.gz`, `*.tar.gz`, `*.tgz` (único arquivo do tipo no histórico). 62 commits reescritos.
- Force-push (`--force-with-lease`) em `master`: `fa78e56` → `f43a8e0`; tag `v0.1.0` (afetada): `bfac553` → `27b87cc`. PR #1 (fechado) aponta para commit anterior ao tarball: sem vazamento.
- kvm8: re-clone de `/root/orbita/app` pela deploy key, `.env` preservado (cmp idêntico), `name: orbita`, mesmos mounts; users=0, 3 tabelas, 6 grupos, 2 abas, DB sem restart.
- Ainda no histórico (não pedido): token legado em 56 commits e `claude_web_config.json` (ntfy) em 4 commits.

## O GitHub ainda serve os commits antigos

Testado depois do force-push: `gh api repos/mlutegar/orbita/commits/8288380…` → **200**, e o tarball ainda baixável pelo commit antigo. Objetos órfãos continuam acessíveis por SHA (e por links em PRs/issues/cache) até o GC do GitHub. Só o suporte resolve: abrir pedido em support.github.com → "Remove sensitive data / cached views" (docs: *Removing sensitive data from a repository*), informando:

- repositório `mlutegar/orbita` (privado); histórico reescrito com filter-repo; segredos já rotacionados
- primeiro commit com o arquivo: `8288380bf719528b3cc2b11a354155169109d415`
- último master antigo: `fa78e56d76b69513a8e0eb4546fdd03185e91c93`
- tag antiga `v0.1.0`: `bfac5533552bf28d7c61cd19b6b82a3e7d1e834e`
- pedir: expurgar views em cache e rodar GC para remover os objetos inalcançáveis (incluindo refs de PR).

Enquanto isso, quem tiver clone antigo ainda tem o vazamento localmente.

## Mensagem para a Marina

> Oi Marina! Fiz uma limpeza no histórico do repositório `mlutegar/orbita` (removi arquivos que não deviam ter sido versionados) e por isso **reescrevi o histórico: todos os SHAs mudaram** (`master` agora termina em `f43a8e0`). Seu clone antigo não vai mais dar `pull`/`merge` normalmente.
> O que fazer: 1) se tiver trabalho local não enviado, gere patch/stash e guarde fora da pasta (`git diff > meu-trabalho.patch`); 2) **apague a pasta do clone antigo** e rode `git clone https://github.com/mlutegar/orbita.git`; 3) reaplique seu trabalho (`git apply meu-trabalho.patch`) em uma branch nova a partir do `master` novo. **Não** faça `push --force` nem dê push de branches antigas: isso traria o histórico removido de volta. Se tiver cópias do `.tar.gz` de deploy ou do `claude_web_config.json`, apague também. Qualquer dúvida me chama!

## Conferências (kvm8, depois do re-clone)

users=0 · tabelas `messages`, `user_sessions`, `users` · extensões `plpgsql`, `vector` · 6 grupos · abas `/app` e `/root/plataforma` · mesmos mounts, nenhum volume novo · DB sem recriação · ping 200 · TaskFlow 301 e mrender 200.

## Pendente (não mexer agora)

- Testes com poluição de estado: `test_model_source_of_truth`/`test_queue` quebram `test_sessions` em ordem alfabética (na ordem usada, 95 passam).
