# P09 · Migração Órbita kvm2 → kvm8

Painel: [[0-Painel/README|🏠 Painel]] · Banco: [[2-Banco-de-Dados/Banco-de-Dados|🗄️ Banco]] · Auth: [[1-Autenticacao/Autenticacao|📝 Autenticação]]

## Status (2026-11-26)

- [ ] Fase 1 · Inventário do kvm2 — **BLOQUEADA**: endereço/usuário SSH do kvm2 desconhecido (sem alias no `~/.ssh/config`, sem peer no Tailscale local).
- [~] Fase 2 · Inventário do kvm8 — feito (somente leitura). Nada instalado ainda.
- [ ] Fase 3 · Cópia
- [ ] Fase 4 · Teste paralelo

## Inventário kvm8 (srv1753241, alias `kvm8`, root)

| Item | Valor |
|---|---|
| SO | Ubuntu 22.04.5, kernel 5.15 |
| CPU / RAM | 8 vCPU / 31 GiB (≈22 GiB disponíveis) |
| Disco | 388 GB, 62 GB usados, 327 GB livres |
| Docker | 29.5.3, 23 containers ativos (imagens 28 GB, volumes 4 GB) |
| Proxy | Traefik em :80/:443 (container) + nginx com 1 site (mrender, inativo) |
| Python / Node / Claude CLI | 3.10.12 / 22.23.3 / 2.1.319 |
| Tailscale | **não instalado** |
| psql | 14.24 (cliente) |
| Usuários não-root | nenhum |

TaskFlow: `taskflow` (127.0.0.1:3026), `taskflow-api` (127.0.0.1:3033), `taskflow-litestream`. **Não tocar.**

Portas em uso relevantes: 3000-3004, 3010, 3026, 3033, 3041, 3042, 3050, 3060, 5435 (iazan-pg18), 5678, 6379, 7861, 7871, 7880, 8000, 8080. **8765 e 5432 do host livres** (conferir de novo antes de subir).

## Decisões/riscos

- Postgres do Órbita: container próprio `pgvector/pgvector:pg16` em porta livre (ex.: 127.0.0.1:5436), sem mexer em `luma-postgres`/`iazan-pg18`.
- Python 3.12 e Node 20 precisam ser instalados lado a lado (sem trocar o python3/node do sistema, que outros serviços usam). Node atual é 22; "mesma versão do kvm2" decide.
- Sem Tailscale no kvm8: opção A instalar (altera a rede do host), opção B túnel SSH `-L 8765`. Preferir B no teste.
- Usuário dono do Órbita deve ser criado igual ao do kvm2 (uid/gid iguais, mesmos caminhos).
- Credenciais do Claude NÃO copiar; login via `claude-login` no Órbita.
