# Órbita — P10.1.5 · Publicação da rc23 e homologação do Brain

Candidata: `p10.1.4-brain-onboarding` → `master` por fast-forward → tag `v0.2.0-rc23` (pré-lançamento, canal Teste/rc).
Os hashes, o run do release, os artefatos, SHA256 e a assinatura estão em `P10_1_5_RC23_RELEASE_REGISTRO.md` (escrito depois da
publicação, em commit separado; a tag não é movida).

## Revisão de segurança da sincronização (reexecutada com repositórios descartáveis)
| Verificação | Evidência (teste) |
|---|---|
| Arquivos sensíveis não são enviados | `test_arquivos_sensiveis_nunca_sao_enviados`, `test_motivos_de_exclusao_sem_gitignore` |
| Staged de terceiros preservado | `test_alteracoes_staged_de_terceiros_nao_entram` |
| Sem force push / reset / stash / rebase | `test_historico_divergente_do_remoto_nunca_e_sobrescrito` (também confere que nenhum argumento destrutivo existe em `sync.py`/`git.py`) |
| Histórico divergente nunca sobrescrito | idem + `test_receber_atualizacoes_remotas_e_divergencia_sem_conflito` |
| Exige confirmação | `needs_confirmation` em sync, commit, remote, apply, abort |
| Resolução assistida sem ferramentas e sem arquivos; proposta nunca aplicada sozinha | `test_resolucao_assistida_nao_recebe_ferramentas_nem_arquivos`, `test_conflito_preserva_as_duas_versoes…` |
| Cancelar integração preserva dados locais | `test_app_fechado_no_meio_da_integracao_recupera_e_cancelar_preserva_dados` |
| Interrupções (app fechado no meio do merge, push recusado, tarefa cancelada) | mesmo teste; `test_push_interrompido_mantem_commit_local_e_tenta_de_novo`; `test_cancelar_sincronizacao_libera_a_trava…` |
| Edição externa (Obsidian) durante a sincronização | `test_alteracao_externa_durante_a_sincronizacao_nao_e_descartada` |
| Não sobrescreve arquivo local não enviável ao receber | `test_receber_nao_sobrescreve_arquivo_local_nao_enviavel` |

## Experiência e desempenho
- A sincronização roda em subprocessos `git` fora do event loop; a UI mostra "Sincronizando…" e os outros projetos seguem livres; a 2ª sincronização da mesma base recebe 409 `busy`. Soak (rc23, consultado): 227 sincronizações, 0 erros, p50 3,4 s / p95 10,4 s / máx 68,6 s sob 8 agentes e ~50 % de CPU; timeouts não foram alterados.
- **Limitação:** a interface não tem botão "cancelar sincronização" (o cancelamento existe no serviço e é testado; fechar a janela não interrompe uma sincronização já iniciada no servidor).
- **Pasta em OneDrive/Dropbox/iCloud/Google Drive:** a pasta padrão do Windows costuma ficar no OneDrive. Funciona, e o assistente agora avisa (sem mover nada). Cuidados: não abrir a mesma base em dois computadores ao mesmo tempo; não deixar o serviço de nuvem e o Git "brigarem" pela mesma pasta (cópias "conflitantes" aparecem como arquivos extras); pausar a sincronização do OneDrive durante um merge com conflito. Bases já existentes **não** são movidas.
- **Git + Obsidian simultâneos:** o Obsidian grava o tempo todo (`.obsidian/workspace*.json` já é ignorado). Prefira fechar edições grandes antes de sincronizar; o resumo mostra exatamente o que será enviado e o que for criado depois dele não entra no commit.

## Verificações desta etapa
Reexecutadas sobre o candidato: suíte completa, build do frontend, testes direcionados de segurança, E2E do Brain e dry-run. Consultados (não reexecutados): soak de 61 min, P1.4 com janelas reais (código de janelas inalterado). **Não** houve homologação real de GitHub, macOS ou da resolução assistida com o Claude real.

## Guia de homologação pessoal (cenário: Órbita instalado, IazanBrain já configurado, Clube da Fala sem associação)
Faça esses passos você mesmo; nada foi executado no `iazan0307/IazanBrain`.
1. Configurações → Atualização → canal Teste → atualizar para a **rc23** (não feche tarefas em andamento; o app reinicia sozinho).
2. Abra o **Brain do Clube da Fala**: em vez do aviso vermelho aparece "Associar uma base" (ou a base padrão sugerida).
3. Escolha **Usar uma base já cadastrada → IazanBrain** (ou "Pasta existente" apontando para o clone local). Confirme o identificador sugerido (`clube-da-fala`).
4. A conversa anterior continua lá (é a mesma conversa e a mesma sessão); confira o histórico.
5. O aviso some na hora (e em qualquer outra janela aberta).
6. Peça ao Brain uma resposta com negrito/lista/tabela e veja formatada (também durante a resposta).
7. Aba **Conhecimento**: navegue pela estrutura da base.
8. Em "Sincronização desta base" veja o resumo de alterações locais (e o que fica de fora, com motivo).
9. Clique **Sincronizar conhecimento**, revise a lista e a mensagem sugerida e confirme.
10. Se a branch não tiver upstream, o painel mostra "ainda não publicada": a sincronização faz o primeiro envio e configura o acompanhamento.
11. Confira no GitHub que só os arquivos revisados chegaram (nada de conversas, bancos, `.env`).
12. Abra o Brain de **outro projeto**: deve sugerir a base padrão — confirme com um clique.
13. Abra a mesma pasta da base no **Obsidian**; edite uma nota e sincronize de novo.
14. Configurações → Órbita Brain → **Backup criptografado** (senha de 8+ caracteres; guarde o arquivo e a senha).
Se algo falhar, não force nada: o Órbita não sobrescreve o remoto; me envie a mensagem exibida.

## Rollback (rc23 → rc22)
- **Compatível:** a rc23 não migra o SQLite nem muda o esquema da base. `config.json` ganha `default_base_id` e `last_sync` (a rc22 ignora). A preferência de agrupamento vive no `localStorage`.
- Para voltar: faça **backup criptografado** e uma cópia da pasta de dados; reinstale a rc22 (Release `v0.2.0-rc22`). Preservados: histórico/SQLite, bases, associações, Markdown, repositórios e configurações.
- **Voltar de versão não desfaz commits/pushes** já feitos nas bases de conhecimento; para desfazer conteúdo, use o histórico do Git da base (revert), nunca reset/force.
- Correção posterior = nova versão (rc24) e nova tag; tags existentes não são alteradas.

## Planejamento futuro (preservado, não iniciado)
P10.2 colaboração corporativa · P10.3 orquestração automática · P10.4 múltiplos motores · P11 remoção do NTFY e notificações só de conclusão da execução · P12 organização visual dos projetos, indicadores discretos e menu contextual de nova aba (**o agrupamento por projeto já foi antecipado no P10.1.4**) · P13 visualizador integrado de arquivos e pastas clicáveis nas conversas, com acesso autorizado pelo celular/Tailscale.
