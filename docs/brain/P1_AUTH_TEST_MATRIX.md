# Órbita P1 — Matriz de testes da autenticação Anthropic

Arquivo: `test_p1_anthropic_auth.py` (96 testes: 95 passam, 1 pulado — modo `0600` só existe em POSIX). E2E de interface: `frontend/e2e/brain-p1/check.py` (35 conferências). Todos usam CLI, rede e processo **falsos**; nenhum toca a conta real. Legenda: [C] executado e passou.

| Requisito do prompt (§14) | Teste(s) | Resultado |
|---|---|---|
| Ausência de autenticação | `test_ausencia_de_autenticacao` | [C] |
| Autenticação válida | `test_autenticacao_valida_mascara_o_email_e_identifica_a_origem` | [C] |
| Sessão inválida / expirada | `test_sessao_invalida_e_sessao_expirada` | [C] |
| Troca de conta | `test_trocar_conta_exige_confirmacao_e_nao_faz_logout`, `test_fluxo_completo_define_o_metodo_e_atualiza_o_status` | [C] |
| Cancelamento | `test_cancelar_mata_o_processo_e_libera_nova_tentativa`, `test_cancelar_pela_rota` (+ e2e "cancelar") | [C] |
| Timeout | `test_timeout_encerra_o_processo` | [C] |
| Erro do CLI / processo morre | `test_palavra_de_sucesso_na_saida_nao_basta`, `test_processo_morre_inesperadamente`, `test_exit_zero_sem_confirmacao_do_status_e_falha[3]` | [C] |
| Saída JSON inválida | `test_auth_status_saida_json_invalida_e_inconclusiva`, `test_saida_do_cli_ilegivel_e_inconclusivo_nunca_deslogado` | [C] |
| CLI do SDK ≠ CLI externo | `test_estado_do_cli_externo_x_embutido` | [C] |
| API key presente junto com login Claude | `test_assinatura_com_api_key_no_ambiente_nao_fatura_calado`, `test_apply_sem_metodo_salvo_com_chave_e_cli_logado_fica_na_assinatura`, `test_decide_method[6]` | [C] |
| Sem fallback silencioso para API faturada | `test_build_env_*`, `test_env_overrides_do_sdk_*`, `test_sdk_e_subprocessos_usam_o_mesmo_ambiente_decidido`, `test_todo_subprocesso_claude_do_servidor_recebe_o_ambiente_central`, `test_telegram_nao_cai_na_api_faturada_quando_o_metodo_e_assinatura`, `test_apply_nao_mexe_em_os_environ_do_processo` | [C] |
| API key inválida | `test_validate_api_key_classifica[9]`, `test_set_key_invalida_nao_falha_em_aberto` (6 estados → HTTP 400/429/502/503) | [C] |
| Falha de rede na validação | `test_validate_api_key_classifica` (network_error), `test_falha_de_validacao_preserva_a_chave_e_o_metodo_anteriores[4]` | [C] |
| Preservação da credencial anterior | idem + `test_store_windows_falha_de_roundtrip_preserva_a_anterior` | [C] |
| Autenticações concorrentes | `test_autenticacoes_concorrentes_so_uma_por_vez_e_sem_vazar_a_url`, `test_segunda_autenticacao_de_outro_usuario_recebe_409_e_nao_ve_a_url` | [C] |
| Persistência após reinicialização | `test_chave_valida_e_salva_ativa_o_metodo_e_persiste_apos_reinicio`, `test_shutdown_cancela_login_pendente_reinicio_do_backend`, `test_docker_legado_em_outra_pasta_...` | [C] |
| Acesso administrativo autorizado | `test_admin_ve_conta_mascarada_e_origem`, `test_iniciar_login_usa_claudeai_e_ambiente_sem_api_key` | [C] |
| Bloqueio de usuários comuns | `test_usuario_comum_nao_altera_a_autenticacao_global[8 rotas]`, `test_usuario_comum_ve_o_estado_mas_nao_a_conta` (+ e2e "usuário comum") | [C] |
| Sem autenticação do Órbita | `test_sem_autenticacao_do_orbita_nenhuma_rota_responde` | [C] |
| CSRF / origem | `test_csrf_origem_diferente_e_bloqueada_nas_rotas_mutaveis[8 rotas]` | [C] |
| Command injection / entrada | `test_codigo_validacao_e_uso_unico` (6 entradas maliciosas), `test_so_aceita_url_de_host_oficial` | [C] |
| Proteção de credenciais | `test_set_key_valida_salva_sem_vazar_a_chave`, `test_login_nao_registra_url_nem_codigo_em_log`, `test_store_windows_nao_grava_texto_puro...`, `test_visao_publica_esconde_conta_caminho_e_origem` | [C] |
| Compatibilidade Windows | `test_store_windows_*` (DPAPI simulada), `test_dpapi_real_roundtrip` (DPAPI **real**, rodou nesta máquina Windows) | [C] |
| Compatibilidade Linux/macOS | `test_store_posix_roundtrip_e_remocao`; `test_store_posix_arquivo_0600` (**pulado no Windows**, não executado aqui) | [C] / **não executado** |
| Fluxo remoto | `test_fluxo_remoto_ip_de_celular_recebe_a_url_...` (IP 100.64.0.9), e2e "fluxo remoto: link oficial" | [C] |
| Docker (volume × `/app`) | `test_docker_legado_em_outra_pasta_e_lido_e_a_nova_chave_vai_para_o_volume`, `test_perfil_dedicado_do_docker_nao_e_compartilhado` | [C] |
| Chamada real autorizada | `test_chamada_real_so_com_autorizacao_explicita_de_custo`, `test_probe_classifica_limite_auth_rede[4]` | [C] |
| Regressão gateway/sessões | `test_gateway_ask_continua_403_sem_token`, `test_auth_status_com_env_e_detail_mantem_o_formato_padrao`; suíte completa (abaixo) | [C] |

## Testes antigos alterados (intencional)
`test_claude_locator.py`: `test_painel_de_login_usa_a_mesma_checagem_do_diagnostico` e `test_painel_de_login_sem_claude_code_instalado` ganharam 1 linha cada (`monkeypatch` de `cw._session_cli`). O painel passou a consultar o CLI **das sessões** (corrige a inconsistência do P0), e o teste antigo fixava o CLI do PATH. Nada removido.

## Suíte completa × baseline do P0
| | Baseline P0 | P1 |
|---|---|---|
| passed | 883 | **978** (883 + 95 novos) |
| skipped | 2 | 3 (+1: modo 0600 só em POSIX) |
| failed | 5 | **5 (idênticos)** |
| tempo | 117 s | 116 s |

Falhas **preexistentes** (não atribuíveis ao P1; não corrigidas, fora do escopo): `test_p34::test_no_subprocess_call_without_no_window` (`scripts/p63_compare.py:34`), `test_p35::test_duplicar_nunca_fecha_a_aba_original`, `test_queue::test_add_remove_reorder_sync_between_devices`, `test_sessions::test_set_claude_session_id_grava_novo`, `test_sessions::test_provider_for_key_e_independente_por_aba`. O lint do p34 continua verde para todo o código novo do P1 (nenhum `subprocess` sem `NOWIN`/`creationflags`).

Nota de execução: usei o Python 3.12 explícito (`.../Python312/python -m pytest`); o `python` do PATH do Git Bash resolvia o 3.13 da Store dentro do pytest, sem `claude_agent_sdk`. A baseline do P0 não registrou o interpretador **[?]**.

## Build e interface
- `npm run build` (inclui `eslint`): **OK**; `static/index.html` regenerado (única mudança versionada de `static/`; `static/assets/` é ignorado pelo git — convenção existente).
- E2E: `frontend/e2e/brain-p1/check.py` → **todas as conferências OK**; prints em `docs/brain/p1-prints/` (14).
