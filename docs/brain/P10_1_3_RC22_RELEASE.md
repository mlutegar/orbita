# Órbita — P10.1.3 · Publicação da rc22 (canal Teste, pré-lançamento)

Candidato validado: `p10.1.2-rc22-validation` (cadeia linear master `0827806` → p1.4 `866224c` → p10.1 `0b2941d` → p10.1.1 `d56058a` → `d25927f` → `64d612e` → `8ff91ac` → commit de documentação P10.1.3).
Entre `64d612e` (dry-run run `50094046041`) e `8ff91ac` só mudou `docs/brain/p10-1-2-evidencias/RESULTADOS.md`; o commit de documentação P10.1.3 só toca `docs/` e `CHANGELOG`/controle — nenhum código, dependência, workflow ou atualizador.

Os registros de execução (hash integrado na master, tag, run do release, artefatos, SHA256, assinatura) estão em `docs/brain/P10_1_3_RC22_RELEASE_REGISTRO.md`, escrito depois da publicação em commit separado (a tag não é movida).

## Verificações antes da publicação (reexecutadas no commit final)
Ver registro. Resultados herdados da P10.1.2 (soak 61 min, E2E de janelas reais 49/49, E2E do Brain, dry-run) são **consulta**, não reexecução.

## Segurança e privacidade
- Brain sem ferramentas: `--tools ""`, `--permission-mode dontAsk`, `--strict-mcp-config`, `--setting-sources ""`, checagem do evento `init`; sem `--bare`.
- Autenticação Claude Code intacta; sem API paga nem fallback automático (testes).
- Sem credenciais no diff (só placeholders `sk-ant-...` em `.env.example`/README e o regex do scanner); nenhum SQLite/transcrição versionado.
- Brain Connect removido; configuração antiga preservada em `orbita_brain/legacy/` (cópia, nunca apagada).
- O Adapt Brain real não é tocado pela publicação.

## Guia de primeira utilização (homologação pessoal)
1. Configurações → Atualização → canal **Teste** → atualizar para a rc22 (você mesmo, pelo mecanismo normal).
2. Confirmar a versão `0.2.0-rc22` (Configurações/Sobre).
3. Abrir uma segunda janela nativa (menu de janelas).
4. Configurações → **Órbita Brain**.
5. *Selecionar pasta* → a pasta existente do Adapt Brain (já clonada).
6. Conferir o painel Git (branch, remoto, estado).
7. Aceitar "completar estrutura": só cria o que falta, nada é sobrescrito.
8. Associar um projeto (identificador na base).
9. Abrir o Brain permanente do projeto (barra lateral).
10. Importar contexto: editar/colocar Markdown em `projects/<id>/` (ou pelo Obsidian); o Brain lê na hora.
11. Conversar (Claude Code, assinatura; sem ferramentas).
12. Fechar e reabrir o app.
13. Confirmar que o histórico continua e a conversa segue (se a sessão interna sumir, o Brain avisa e reconstrói pelo histórico).
14. Abrir o mesmo Brain em outra janela; mensagens aparecem nas duas.
15. Editar um documento no Obsidian na mesma pasta; perguntar sobre ele.
16. Criar um checkpoint, revisar, *validar* (nada vira fato sozinho) e *publicar*.
17. Aba Git: revisar o diff, commit só dos arquivos autorizados, push (com confirmação).
18. Backup criptografado (senha ≥ 8) e guardar o `.enc` fora do computador.

**Outro computador:** instalar a rc22, copiar o `.enc` para a pasta de backups do Brain, restaurar (histórico, ids, checkpoints voltam), clonar o Adapt Brain, em Órbita Brain apontar a pasta clonada e reassociar cada projeto; se o caminho do projeto mudou, `POST /api/obrain/rekey-project {old_path,new_path}` leva conversas/memória/prompts junto. Bases e associações (`config.json`) são por máquina e não entram no backup.

## Homologação pendente (não realizada — não há resultados)
Publicação bem-sucedida ≠ homologação pessoal. Marcar manualmente: [ ] Windows instalado · [ ] macOS real (Apple Silicon e Intel) · [ ] vários monitores · [ ] celular físico · [ ] Tailscale · [ ] Telegram real · [ ] atualização com sessões ativas · [ ] Adapt Brain corporativo · [ ] compactação real em uso normal · [ ] recuperação em outro computador.

## Rollback para a rc21
1. Backup criptografado do Brain e cópia da pasta de dados antes de qualquer coisa.
2. Os dados do Brain (SQLite v3 + `config.json`) são criados pela rc22; a rc21 **não** os conhece e não os altera. Reinstalar a rc21 (Release `v0.2.0-rc21`) preserva a pasta de dados; o Brain simplesmente não existe nela.
3. O Brain Connect antigo não volta a funcionar com os dados atuais; sua configuração está em `orbita_brain/legacy/`.
4. Defeito na rc22 → nova versão (rc23) e nova tag; tags existentes nunca são movidas. Pode-se marcar a rc22 como retirada no GitHub.
