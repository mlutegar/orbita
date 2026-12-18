# Publicar uma versão do Órbita (e como a atualização automática funciona)

Código, Releases e atualizações ficam no repositório público `mlutegar/orbita`.

## Como o app se atualiza

1. O Release carrega, além dos instaladores, `latest.json` (versão, canal `stable`/`rc`, data,
   notas e, por arquivo: plataforma, arquitetura, URL, tamanho, SHA256) e `latest.json.sig`
   (assinatura ed25519 em base64, gerada pelo CI).
2. O app lê a lista pública de Releases (sem token), escolhe o mais novo do canal escolhido
   (Estável ignora `-rc`), valida a assinatura com a chave pública embutida em
   `cw/updater.py` e só então aceita: versão maior que a atual **e** SHA256/tamanho do
   instalador iguais aos do manifesto. As URLs só valem se forem do próprio repositório.
3. Windows: `Orbita-Setup-X.exe` roda com `/VERYSILENT` (por usuário, sem UAC) depois que o
   Órbita fecha, e o Órbita é reaberto. Mac: o `.dmg` da arquitetura (arm64/intel) é montado e
   o `Orbita.app` é trocado onde estiver instalado. `%APPDATA%\Orbita` nunca é tocado.
4. Etapas (cada uma com timeout): Baixando, Verificando, Preparando instalação (o auxiliar tem de
   gravar `updates\helper.ready` — sem isso o app NÃO fecha) e Fechando o Órbita. Tudo vai para
   `%APPDATA%\Orbita\updater.log` (app e auxiliar). Se o instalador falhar, o auxiliar reabre a
   versão anterior e grava `orbita_update_result.json`; o app mostra o motivo na abertura seguinte.
5. Um app com o atualizador antigo (até a rc4) não se atualiza pelo botão: a primeira instalação
   de uma versão com o auxiliar corrigido (rc5 em diante) tem de ser manual.

## Segredo de assinatura (uma vez só)

O secret `UPDATE_SIGNING_KEY` (Settings > Secrets and variables > Actions do repositório)
guarda a chave PRIVADA em PEM (conteúdo inteiro do arquivo, com as linhas BEGIN/END).
Guarde também uma cópia no gerenciador de senhas. **Se perder a chave**, nenhum app já
instalado aceita atualizações novas: seria preciso gerar outro par, trocar a chave pública em
`cw/updater.py` e pedir que todos reinstalem manualmente. Sem o secret o workflow falha de
propósito (nunca publica Release sem manifesto assinado).

## Publicar

1. Escreva a seção `## X.Y.Z` (ou `## X.Y.Z-rcN`) no `CHANGELOG.md` — vira as notas do Release
   e do aviso de atualização. O arquivo `VERSION` acompanha (informativo; o CI usa a tag).
2. Commit e push na `master`.
3. `git tag vX.Y.Z-rcN && git push origin vX.Y.Z-rcN`.
   - Tag com `-rc`: só Windows; vira *pré-lançamento*; só o canal "Teste (rc)" recebe.
   - Tag sem sufixo: Windows + Mac (arm64 e Intel); todo mundo recebe.
4. O workflow `release` constrói, gera e assina o `latest.json` e cria o Release.
5. Confira no Release: instaladores + `latest.json` + `latest.json.sig`.

Correção de um Release já existente: Actions > release > Run workflow com `release_tag`.

## Política permanente de publicação no canal Teste (P10.1.11)

O proprietário autorizou, de forma permanente, a publicação de novas versões `-rcN` no **canal Teste** após cada implementação concluída e validada (sem pedir autorização por release). Fluxo padrão:

1. `VERSION` e seção `## X.Y.Z-rcN` do `CHANGELOG.md` (vira as notas) → commit e push da branch.
2. **Dry-run oficial** no commit exato: `gh workflow run release.yml --ref <branch>` (sem `release_tag`; só gera artefatos, job `release` não executa). Todos os jobs devem passar.
3. Integrar na `master` (fast-forward/merge, **sem force push**), `git tag -a vX.Y.Z-rcN <commit-da-master>` e `git push origin vX.Y.Z-rcN`. Tags publicadas **nunca** são movidas ou apagadas.
4. Acompanhar o pipeline; baixar o Release e conferir tamanho e SHA256 de cada instalador contra o `latest.json`, verificar a assinatura Ed25519 do manifesto com a chave pública embutida (`cw.updater.verify_signature`/`load_manifest`) e que `is_newer(nova, anterior)` é verdadeiro.
5. Registrar links, SHA256 e plano de rollback em `docs/brain/`.

**Fora da autorização:** deploy na VPS, infraestrutura externa, reinício forçado do app instalado, interrupção de sessões ativas, projetos de clientes, operações destrutivas e **canal estável** (tag sem `-rc`). Não publique se houver regressão relevante, falha de segurança ou problema de empacotamento.
