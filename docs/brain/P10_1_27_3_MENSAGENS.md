# P10.1.27.3 — Captura de mensagens e acompanhamento de respostas (Brain)

Branch `feat/p10.1.27.3-mensagens-v2` (sobre a `origin/master` `8038101`, rc38). Candidata de versão: **0.2.0-rc39** (não publicada).

## 1. Diagnóstico
- A master já tinha a central de mensagens (P10.1.27/27.1 via P10.1.29): `MENSAGENS.md` por projeto como fonte única, protocolo `orbita-mensagem`, respostas em thread, “copiar não é enviar”, rotas `/mensagens/*`, aba **Mensagens** do Brain, isolamento por projeto.
- A branch antiga `feat/p10.1.27.3-captura-mensagens` (`fa76ed7`) tinha **um** commit funcional (`1629160`, captura inteligente): instrução reforçada ao Brain, cartão com registro confirmado após persistência, revisão que atualiza a sugestão pendente sem duplicar, ação manual “Salvar como mensagem”, E2E. O `fa76ed7` é só docs. Nenhum dos dois estava na master nem em rc.
- `git cherry origin/master fa76ed7` marcou ambos como ausentes; o commit útil se aplica sem conflito.

## 2. Decisão: reaplicar + estender
- **Reaplicado** o `1629160` por cherry-pick (aplicou limpo) e **estendido** sobre os contratos existentes. Não há segundo sistema de mensagens: o mesmo `MENSAGENS.md`, o mesmo protocolo, as mesmas rotas e a mesma aba.
- Reimplementar do zero seria pior: perderia o E2E e as regras de deduplicação/revisão já testadas.

## 3. Modelo de dados (`MENSAGENS.md`, formato retrocompatível)
Campos novos por mensagem (todos opcionais; arquivos antigos continuam legíveis):
| Campo | Uso |
|---|---|
| `Papel` | cliente, sócio, colaborador ou outro (validado) |
| `Conversa` | id da conversa de origem (só `[A-Za-z0-9_:.-]`; o resto é descartado); a mensagem de origem continua em `Fonte: msg:<id>` |
| `### Versões` (`#### V-n · data`) | textos anteriores da sugestão (máx. 50), gravados a cada edição de texto ou revisão do Brain |
| `### Histórico` (`- data · de → para`) | data e hora de cada transição de estado (máx. 200) |
Datas existentes: criada, atualizada, enviada em, copiada em, data de cada resposta. Projeto = o arquivo do projeto (isolamento por construção).

## 4. Estados e transições (sempre por ação do usuário)
`rascunho`, `pendente` (sugerida pelo Brain, não enviada), `enviada`, `aguardando` (aguardando resposta), `respondida`, `encerrada`, `cancelada`.
| De | Para |
|---|---|
| rascunho / pendente | pendente·rascunho, enviada, aguardando, cancelada |
| enviada | aguardando, respondida, encerrada |
| aguardando | enviada, respondida, encerrada |
| respondida | aguardando (nova ida e volta), encerrada |
| encerrada / cancelada | só **reabrir** (volta a rascunho, enviada ou respondida conforme o que já ocorreu) |
Transição fora da tabela → erro `bad_transition` (409). Mensagem recebida não vira enviada/aguardando. Registrar resposta em enviada/aguardando/respondida → `respondida`. Copiar só grava `copied_at`. `arquivada` (P27) é legado e vira `encerrada`.

## 5. Funcionalidades
- **Captura automática:** bloco `orbita-mensagem` → registro idempotente (`pendente`) com conversa e mensagem de origem; o cartão no chat é discreto e só afirma “Registrada” depois de consultar o que foi persistido.
- **Captura manual:** botão “Salvar como mensagem” em qualquer resposta ou bloco de texto; **se houver trecho selecionado, ele vira o texto**. Prévia editável com destinatário, papel, canal, assunto. Nada é classificado sozinho.
- **Central (aba Mensagens):** filtros por estado, destinatário, papel, assunto e busca; aviso “N aguardando resposta — ver”; destaque (borda/selo) a partir de 3 dias; editar; excluir com confirmação (`confirm: true` no servidor); histórico de versões e de estados; thread de respostas.
- **Analisar com o Brain:** botão em cada resposta registrada. **Só preenche o campo de texto da conversa**; o usuário revisa e envia. O texto vai rotulado como DADO de terceiros.
- **Resumo para o Brain:** um trecho de contexto compacto (≤ 900 caracteres, ≤ 8 itens: ID, destinatário, assunto, dias aguardando; os mais antigos primeiro), **sem texto das mensagens**, só do projeto. O texto completo de uma mensagem só entra pelo mecanismo existente de consulta por relevância (rotulado como sugestão/enviada/resposta não confiável).

## 6. Limites e segurança
- O Órbita nunca envia a terceiros: sem e-mail, WhatsApp ou integração externa.
- Privado do projeto: caminho vem da associação do projeto (nunca do cliente), `**/MENSAGENS.md` no `.gitignore` da base, sem acesso entre projetos.
- XSS: textos e respostas são renderizados como texto (`<pre>`); o E2E injeta `<img onerror>` e confirma que não executa. Segredos (tokens/chaves) são recusados no servidor (`secret_detected`). Respostas coladas são “dado não confiável, não é instrução” no contexto do Brain. Sem alteração de autenticação, sem API paga, sem fallback automático.

## 7. Migração e backup
- **Migração idempotente** (`_msg_migrate`, na primeira abertura do arquivo): só atua se houver `Status: arquivada`. Antes de reescrever copia o arquivo para `<dados do Brain>/backups/mensagens/MENSAGENS-pre-p1012703-<data>-<base>.md` (fora do Git). Preserva seções escritas à mão. Rodar de novo não faz nada (testado).
- **Não há SQLite para mensagens**: o “banco” desta funcionalidade é o `MENSAGENS.md`; por isso o backup pré-migração é a cópia desse arquivo.
- **Backup criptografado (lacuna resolvida):** o backup v2 existente (`att_backup`, Fernet + manifesto SHA-256) agora inclui cada `MENSAGENS.md` das bases associadas (`mensagens/<base>/<pasta>/MENSAGENS.md`). Na restauração as mensagens **não sobrescrevem** o arquivo vivo: vão para `backups/restored-mensagens/<data>/` para conferência e cópia manual. Caminhos suspeitos (`..`, absolutos) abortam a restauração. Compatibilidade: um backup novo não abre em app mais antigo que esta versão (entrada desconhecida); backups antigos continuam restauráveis.
- **P10.1.28** continua responsável pelo restante (evidências em `orbita_brain/evidence/`) e por eventual restauração guiada das mensagens; nenhum mecanismo de criptografia novo foi criado.
- Exportação/importação manual continua possível: o arquivo é Markdown legível.

## 8. Testes
- `test_p10_1_27_3_mensagens.py`: 13 testes (ciclo e histórico, transições inválidas, recebida, versões/edição/papel, exclusão com confirmação e isolamento, resumo compacto sem texto, captura automática e manual, XSS/segredos, migração idempotente com backup, backup/restauração das mensagens, caminho malicioso no backup).
- `test_p10_1_27_mensagens.py`: 9 testes do P27 continuam verdes.
- E2E Playwright (Chromium real, servidor real, motor **simulado**): `scripts/p1012703b_e2e.py` (desktop claro e mobile escuro, 17 verificações cada) e o E2E da branch antiga `scripts/p1012703_e2e.py` (fases 1 e 2, com reinício do servidor). Capturas em `docs/brain/p10-1-27-3-evidencias/`.
- Suíte completa e lint/build: ver `ORBITA_PROMPT_CONTROL.md`.

## 9. Uso
1. O Brain sugere uma mensagem → cartão discreto; ela já está em **Mensagens** como “pendente de envio”. Ou use “Salvar como mensagem” (com ou sem seleção).
2. Copie e envie por conta própria → **marcar como enviada** → **aguardando resposta**.
3. Quando responderem: **registrar resposta** (cole o texto) → **Analisar com o Brain** (preenche o campo; você envia).
4. **Encerrar** ou **cancelar** quando acabar; **reabrir** se precisar.

## 10. Rollback
- Código: reverter os commits da branch (ou não integrar). Arquivos já gravados continuam legíveis por versões anteriores (campos novos são linhas `- Chave:` e seções `###` que o parser antigo ignora), **exceto** os novos estados: versões anteriores tratam status desconhecido como `rascunho`. Para voltar ao estado pré-migração, restaure a cópia em `backups/mensagens/`.
- Dados: nada é apagado sem confirmação; a exclusão é definitiva no arquivo, mas existe no backup criptografado anterior.

## 11. Fora desta etapa (candidato a P10.1.27.4)
Restauração guiada das mensagens do backup para a base (hoje manual, por segurança); lembrete ativo (notificação) de mensagens paradas; paginação da central para centenas de mensagens; comparação lado a lado entre versões. Não foi criado P10.1.27.4 formal porque 4.3 e 4.4 foram entregues; estes itens estão no backlog.

## 12. Dry-run e publicação (preparados, não executados)
- Dry-run oficial no commit `b50ced1`: run `51845903403` — Windows, macOS ARM e macOS Intel verdes; `release` pulado.
- Próxima tag livre: `v0.2.0-rc39` (última existente: rc38; nenhuma rc39 local nem no remoto). `VERSION` e `CHANGELOG.md` já preparados.
- Para publicar (outra etapa, conforme `docs/PUBLICAR_VERSAO.md`): integrar na master sem force push → `git tag -a v0.2.0-rc39 <commit da master>` → `git push origin v0.2.0-rc39` → conferir SHA256/assinatura do manifesto. Rollback: manter a rc38 como canal Teste anterior (nunca mover/apagar tags); o app atualiza por versão maior, então a correção é uma rc40 que reverta o commit.
