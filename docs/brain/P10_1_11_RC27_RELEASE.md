# P10.1.11 — Publicação da rc27 (canal Teste)

Entrega: Brain com acesso inteligente a arquivos e conhecimento entre projetos (`P10_1_11_BRAIN_FILE_ACCESS.md`). Publicada ao abrigo da política permanente de publicação no canal Teste (autorizada pelo proprietário no P10.1.11; ver `CLAUDE.md` e `PUBLICAR_VERSAO.md`). A rc26 já estava publicada, logo a versão é a rc27.

## Git
* Branch `p10.1.11-brain-file-access` (de `p10.1.10`/rc26). Commits: `7b47adc` (teste do atualizador), `41d7747` (implementação), `49de309` (8.3/raiz ampla), `654e669` (merge da `master`/rc26 — só CHANGELOG).
* **Hash integrado e publicado: `654e6691122de61f5f082ae847e1b0c151bdd844`** (fast-forward da master `6cabb4a`, sem force push). Tag anotada **`v0.2.0-rc27`** → `654e669`. Tags anteriores (inclusive `v0.2.0-rc26` → `6cabb4a`) intocadas.
* Dry-run oficial no commit exato: run `50391386119` — windows, mac arm64, mac Intel **success**; `release` **skipped**. (Dois dry-runs anteriores, `50386286119` cancelado e `50386656113` em `49de309`, eram de commits anteriores ao merge e não foram usados como evidência final.)
* Pipeline da tag: run `50395488076` — windows, mac arm64, mac Intel e `release` **success**.

## Release
https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc27 — **pré-lançamento**, não rascunho.

| Arquivo | Bytes | SHA256 |
|---|---|---|
| `Orbita-Setup-0.2.0-rc27.exe` | 27.465.322 | `4919cf62639bcc744e0e6460a232482d50bfbe2bc6175b8233561ee91decc6b5` |
| `Orbita-0.2.0-rc27-arm64.dmg` | 30.688.030 | `96a0e4fe273bb5bb5cad0f5aa3ba861843728b7f8f0c72525516a36844951fa8` |
| `Orbita-0.2.0-rc27-intel.dmg` | 31.813.874 | `2d1e5ffd726d695d4be5e359cc7dfc0ca0434fdf40b28931261d039f103078b1` |

`latest.json` (schema 1, `0.2.0-rc27`, canal `rc`, 3 arquivos) + `latest.json.sig` (88 bytes). Conferido (`rc27_verificacao_release.txt`): tamanho e SHA256 dos arquivos baixados do Release batem com o manifesto; assinatura **Ed25519 válida** com a chave pública embutida no atualizador; manifesto adulterado recusado; `is_newer(rc27, rc26)` verdadeiro (disponível no atualizador do canal Teste para quem está na rc26/rc24); notas incluem o acesso a arquivos. Também publicados `install-windows.ps1` e `install-mac.sh`.
Nada foi instalado nem atualizado automaticamente; sem deploy na VPS, sem infraestrutura externa tocada, sem reinício do app instalado.

## Procedimento de atualização
Configurações → Atualizações → canal **Teste** → "Buscar atualizações" (rc24/rc26 → rc27). O instalador fecha o Órbita, instala em silêncio e reabre; `%APPDATA%\Orbita` não é tocado. O banco do Brain permanece **v7** (sem migração nova); `config.json` ganha a chave opcional `access` (ausente = padrões: acesso à pasta do projeto e à base, nenhuma consulta entre projetos). Depois de atualizar: Configurações → Órbita Brain → "Acesso a arquivos e entre projetos" para autorizar pastas extras ou consultas entre projetos.

## Rollback
* Código: reinstalar a rc26 (`Orbita-Setup-0.2.0-rc26.exe`). O banco v7 é aberto igualmente pela rc26 (mesmo esquema); a rc26 simplesmente ignora a chave `access` do `config.json` e não lê arquivos pelo Brain. Nada a restaurar.
* Para voltar à rc24 ou anterior aplica-se o procedimento do banco v5/v7 descrito em `P10_1_11_RC26_RELEASE.md` §6 (restaurar `brain-v5-…`).
* Desligar só a funcionalidade, sem reinstalar: Configurações → "Permitir que o Brain leia arquivos autorizados" (chave geral).
* Tags publicadas nunca são movidas ou apagadas.

## Limitações
Homologação do instalador em máquina real e em macOS não feita (só CI). Homologação do Claude real: 6 interações sintéticas, n = 1 por cenário.
