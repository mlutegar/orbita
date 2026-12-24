# P10.1.15.2 — Central de Evidências e autorização de prints

Status: **implementado e testado localmente; não integrado, não publicado.** Branch `feat/p10.1.15.2-evidencias` (sobre a master `ea535aa`, rc34).

## O que existe
- **Aba "Evidências"** em cada Brain de projeto (não existe no Brain global): miniatura, visualização ampliada, download, descrição editável, origem (importada/agente), data, prompt/execução, estado da autorização, dados sintéticos sim/não, e a opção "Brain consulta metadados".
- **Autorização de prints por agentes**: **desligada por padrão**; criada pelo botão "Permitir prints por agentes" com escopo **projeto**, **prompt** ou **execução** (validados no projeto); revogável. **Autorizar não captura nada**: o agente só registra quando envia uma imagem com o token da autorização.
- **Importação manual** pelo usuário (PNG, JPEG, WebP, GIF; até 10 MB; 500 itens e 500 MB por projeto).
- **Decisão sobre prints em entregas para cliente** (perguntar / quero com dados sintéticos / não quero): o Brain recebe a regra e o estado e pergunta **uma única vez** (modo COMPLETO); a decisão é do usuário, tomada na aba.
- **Consulta pelo Brain**: só **metadados** das evidências liberadas, rotulados "a imagem NÃO foi enviada ao modelo"; ele não pode alegar ter visto a imagem. (Enviar a imagem ao modelo continua pelo fluxo de anexos existente, por ação do usuário.)

## Segurança e privacidade
- Imagens em **armazenamento privado**: `DATA_DIR/orbita_brain/evidence/p_<hash do projeto>/{index.json,files/,thumbs/}`. Nunca na base de conhecimento nem no Git. IDs gerados no servidor (`ev_<16 hex>`), caminhos confinados por `attachments.abs_path` (sem `..`, links, junções ou ADS); nome do arquivo do cliente nunca vira caminho.
- Validação por **assinatura real**; SVG, BMP, HTML etc. recusados; imagem **reencodada** com Pillow (descarta EXIF e dados extras/polyglot); limite de pixels; escrita atômica (`.part` + `os.replace`), índice também atômico.
- **Segredos**: descrição e finalidade com padrão de senha/token/chave são **recusadas** (422), não gravadas. O token da autorização aparece **uma vez** e só o hash é guardado; nunca vai ao Brain nem ao `EVIDENCIAS.md`.
- **Agente**: `POST /api/obrain/evidence/agent` com `Authorization: Bearer orb_evd_…`; só aceito do **próprio computador** (loopback, sem `X-Forwarded-For`); escopo fixo da autorização (o agente não escolhe outro prompt/execução); no máximo 200 registros por autorização; o token não lista nem lê nada. Rota única liberada no middleware de autenticação (como a API de agentes).
- **Isolamento**: todas as rotas de usuário exigem admin + mesma origem nas mutações + projeto permitido; evidência de um projeto não é acessível por outro; o Brain global recusa evidências. Imagens servidas com `nosniff`, `Content-Security-Policy: sandbox`, `no-store`, same-origin; conteúdo de imagem é dado não confiável.
- Sem captura contínua, sem captura da tela pessoal (esta exigiria autorização específica, **não implementada**).

## `EVIDENCIAS.md`
Gerado em `projects/<id>/EVIDENCIAS.md` quando o projeto tem base associada: tabela com ID, caminho **relativo ao armazenamento privado**, descrição, origem, data, prompt, execução e autorização. Descrições de itens **não liberados ao Brain** aparecem como "(restrita)", porque o arquivo fica na base e o Brain pode lê-la. Nunca sobrescreve um `EVIDENCIAS.md` que não tenha o marcador do Órbita. O índice privado (`index.json`) é a fonte de verdade; o `.md` é derivado.

## Revogação
Revogar: (1) invalida o token na hora; (2) impede novos registros; (3) **preserva** as imagens já registradas, mostra "autorização revogada" e **corta o acesso do Brain** a elas. "Revogar e apagar imagens" remove também os arquivos dessa autorização. Excluir uma evidência apaga imagem e miniatura.

## Backup e restauração
- **Importante:** o backup criptografado v2 do Brain (banco + anexos) **não inclui** `orbita_brain/evidence/` nesta versão. Para guardar as evidências, copie a pasta `orbita_brain/evidence/` inteira (com o Órbita fechado ou sem importações em curso) para o seu backup; para restaurar, devolva a pasta ao mesmo lugar. Não há migração de banco; apagar a pasta zera as evidências (e o `EVIDENCIAS.md` é regenerado na próxima alteração).
- Fica como pendência avaliar incluir a pasta no formato de backup (mexe em `att_backup.py`).

## Verificação
- `test_p10_1_15_2_evidencias.py` (16 testes): padrão desligado, escopo, autorização ≠ captura, revogação/purge, isolamento, caminhos maliciosos, arquivos inválidos, limites, segredos, reencode, persistência após reinício, consulta do Brain (só metadados liberados; `EVIDENCIAS.md` fora da recuperação), política no contexto, `EVIDENCIAS.md`, HTTP (anônimo/origem forjada/remoto/proxy/token).
- `scripts/p101152_e2e.py`: 26 checagens no navegador (desktop 1280 e mobile 390) com imagens sintéticas e motor falso; capturas em `docs/brain/p10-1-15-2-evidencias/`.
- Lint e build do front: ok.

## Limitações / pendências
Imagem não chega ao modelo automaticamente (só metadados); backup não inclui evidências; sem captura de tela pessoal; sem UI para o agente (instrução é copiada pelo usuário); sem paginação (limite de 500 itens). Conflitos de merge esperados com P10.1.27 e P10.1.15.1/P10.1.20.1 em `service.py`, `routes.py`, `ObrainScreen.jsx` e `obrain.css` (trechos aditivos).

## Homologação
1. Brain de um projeto → aba **Evidências**: confirmar "Desligado". 2. Importar um PNG sintético, abrir, editar a descrição, baixar. 3. "Permitir prints por agentes" (escopo projeto), copiar a instrução e registrar um print de teste com ela (`curl` local); conferir origem "agente". 4. Revogar e repetir o `curl`: deve dar 401. 5. Marcar "Brain consulta metadados" e perguntar no chat sobre a tela; a resposta não deve afirmar que viu a imagem.
