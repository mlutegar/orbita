# Guia de integração · gateway Orbita

Como o Mnemo consome o gateway Orbita, para integrar em outro projeto.
Fontes: `backend/disciplines/utils.py`, `backend/mnemo_backend/settings.py`, `backend/disciplines/tasks.py`,
`backend/disciplines/pricing.py`, `backend/disciplines/tests.py` (`OrbitaAPITests`) e a nota
`obsidian-mnemo/1-Chat-Orbita-400`. Exemplos de curl, Python e fetch validados contra o gateway real (seção 7).

> Nunca coloque o token real neste arquivo. Use sempre `<ORBITA_TOKEN>` / variável de ambiente.

## 1. Visão geral

- Orbita é um gateway HTTP próprio (`orbita.mlutegar.com`) na frente do Claude. O endpoint de texto
  repassa para um modelo Claude; o de imagem roda pelo "Claude Web"/CLI do servidor (docstring do código:
  "não gasta créditos de API Anthropic").
- URL base: `https://orbita.mlutegar.com` (hardcoded em `utils.py`: `ORBITA_BASE_URL`; `/api/ask` está
  literal em `_call_orbita_ai`). **Não é configurável por env no Mnemo.**
- Ambientes: só existe um no código (produção). Não há URL de staging/dev; o Mnemo local também bate nesse host.
- Todas as respostas são JSON, sempre com `ok`; sucesso traz `response` (texto) e `elapsed_ms`.

## 2. Autenticação

- **Não é header.** O token vai na **query string**: `?t=<ORBITA_TOKEN>`.
  Não há `Authorization: Bearer`.
- Origem do token no Mnemo: variável de ambiente `ORBITA_TOKEN` (`settings.ORBITA_TOKEN`, sem default, vem do `.env`).
  Se vazio, o Mnemo levanta `ValueError('ORBITA_TOKEN não configurado...')` antes de chamar.
- Token ausente ou inválido: **HTTP 403** `{"error":"forbidden"}` (verificado).
- Consequência de segurança: o token aparece na URL. Logs de proxy/exceções do `requests`
  (`HTTPError` inclui a URL) podem vazá-lo. Ver seções 5 e 8.

## 3. Endpoints usados

### 3.1 Texto · `POST /api/ask`

- Headers: `Content-Type: application/json`. Query: `t=<ORBITA_TOKEN>`.
- Corpo:

```json
{
  "message": "Resuma em 3 linhas o conceito de derivada.",
  "model": "claude-sonnet-4-6",
  "system": "Você é um tutor de cálculo. Responda em português."
}
```

- `message` obrigatório (sem ele: 400 `{"error":"message obrigatório"}`, verificado). `model` e `system` opcionais
  (o Mnemo sempre manda `model`; `system` só se informado). **P63:** sem `model`, vale `GATEWAY_DEFAULT_MODEL` (padrão `claude-sonnet-5-5`); aceita os apelidos `sonnet`, `opus` e `haiku` (versão atual de cada um) e, para modelo desconhecido ou aposentado, responde `400 {"ok":false,"error":"modelo indisponível: <nome>"}`.
- Sucesso (200):

```json
{ "ok": true, "response": "A derivada mede a taxa de variação instantânea de uma função...", "elapsed_ms": 2401 }
```

- Texto gerado: campo `response`. Se `ok` for falso, o Mnemo levanta `ValueError('Orbita API erro: ...')`
  (o formato exato do corpo de erro com `ok:false` não foi observado; o teste mockado usa `{"ok": false, "error": "token inválido"}`).

### 3.2 Visão/imagem · `POST /api/ask-image`

- `multipart/form-data`; query `t=<ORBITA_TOKEN>`. Sem `Content-Type` manual (o cliente gera o boundary).
- Campos de formulário: `message` (prompt), `timeout` (segundos de processamento no servidor), `model` (opcional),
  e um ou mais arquivos no campo repetido `files`.
- O Mnemo normaliza antes de enviar (`_prep_image_jpeg`): corrige rotação EXIF, autocontraste, lado maior ≤ 2000 px,
  JPEG qualidade 85, e envia sempre com `image/jpeg`.
- `timeout` enviado = `max(30, min(http_timeout - 10, 300))`; com o padrão de 180 s resulta em `170`.
- Exemplo (campos): `message="Transcreva o texto da imagem."`, `timeout=170`, `files=@quadro.jpg`.
- Sucesso (200), verificado:

```json
{ "ok": true, "response": "O texto na imagem é:\n\n**OLÁ 42**", "elapsed_ms": 8262, "images": 1 }
```

- Texto gerado: `response`. Não há campo `system` nem histórico nesse endpoint no uso do Mnemo.

### 3.3 Outros

O Mnemo usa **somente** `/api/ask` e `/api/ask-image`. Outros endpoints do gateway são desconhecidos (seção 9).
(Observação: `ANTHROPIC_API_KEY`/`ANTHROPIC_VISION_MODEL` existem em settings, mas são para a API Anthropic direta, não Orbita.)

## 4. Parâmetros

| Item | Valor no Mnemo |
|---|---|
| Modelo texto | `settings.ANTHROPIC_MODEL`, env `ANTHROPIC_MODEL`, default `claude-sonnet-4-6` |
| Modelo visão | env `ORBITA_VISION_MODEL`; vazio = não envia `model` (servidor usa o padrão dele) |
| `max_tokens` | **não existe** no contrato; o Mnemo não envia |
| Temperatura | **não existe**; o Mnemo não envia |
| System prompt | campo `system` em `/api/ask` (opcional); não existe em `/api/ask-image` |
| Histórico de mensagens | **não aceita array de mensagens**. O Mnemo concatena o histórico como texto dentro de `message` (`prompts.chat_prompt`: "Aluno: … / Assistente: …") |

Orçamento do chat (`tasks.py`): contexto ≤ 7000 chars, documentos ≤ 6000, histórico ≤ 5000 chars (e N mensagens), para caber no limite.

## 5. Limites e erros

- **Tamanho de `message`:** o gateway devolve 400 acima de ~20.000 chars (medido: 20.000 dá 200; 20.480 dá 400).
  O Mnemo usa `ORBITA_MESSAGE_LIMIT = 19000` e `_truncate_for_orbita`: mantém 70% do início + marcador
  `[…conteúdo cortado por limite de tamanho…]` + final (onde costuma estar a pergunta).
  Não observado se o limite conta caracteres ou bytes.
- **Imagem:** upload do usuário ≤ 10 MB por imagem (`MAX_UPLOAD_IMAGE_SIZE`, validado no Mnemo, não no gateway);
  HEIC é convertido para JPEG; antes do envio reduz a 2000 px. O limite do gateway é desconhecido.
- **Timeouts HTTP (cliente):** texto 120 s; visão 180 s (parâmetro `timeout`, e o `timeout` do formulário fica 10 s abaixo).
- **Códigos tratados (texto):**
  - 502/503/504: `OrbitaTimeout` (subclasse de `requests.RequestException`), com retry.
  - 400: `ValueError(ORBITA_TOO_LARGE_MESSAGE)` ("A mensagem ficou grande demais…"); **não** propaga o `HTTPError`
    porque a mensagem dele contém a URL com o token. Sem retry (ValueError não é `RequestException`).
  - 403: token inválido/ausente (cai em `raise_for_status()`, `HTTPError`, que é `RequestException` e retenta;
    a mensagem contém a URL com token, ver seção 8).
  - Demais 4xx/5xx: `raise_for_status()`.
- **Visão:** só `raise_for_status()` (sem tratamento 400/502-504 dedicado).
- **Retry (tenacity), qualquer `requests.RequestException`, `reraise=True`, `wait_exponential(multiplier=1, min=2, max=10)`:**
  - `/api/ask`: `stop_after_attempt(3)`.
  - `/api/ask-image`: `stop_after_attempt(2)`.
  - Atenção: timeouts de rede e HTTPError 4xx também são retentados, pois herdam de `RequestException`.
- **Mensagens ao usuário:** timeout: "O serviço de IA demorou a responder (tempo esgotado)…" (`ORBITA_TIMEOUT_MESSAGE`);
  payload grande: `ORBITA_TOO_LARGE_MESSAGE`; outros erros gravados truncados em 500 chars em `ai_error`.
- **Cache (opcional):** `_call_orbita_ai_cached` guarda a resposta no cache Django por `sha256(prompt)` (TTL padrão 3600 s;
  chat usa 600 s com cache desligado). A chave não inclui `system`.

## 6. Custo e uso

- O gateway **não devolve contagem de tokens** nas respostas observadas (chaves: `ok`, `response`, `elapsed_ms`, `images`).
- `_extract_usage` procura `usage.input_tokens/output_tokens` (ou `prompt_tokens/completion_tokens`); como não vem, cai na estimativa:
  `tokens ≈ len(texto) // 4` (`_estimate_tokens`), para prompt (entrada) e resposta (saída).
  A imagem em si **não** entra na estimativa de entrada (só o texto do prompt).
- `log_ai_usage` grava `AiUsageLog` (usuário, endpoint, modelo, tokens in/out, flag `estimated`). Nunca quebra a geração (exceção engolida).
  O usuário vem do argumento `user` ou de um thread-local (`set_current_ai_user`) preenchido pelo throttle nas views.
- Custo (`pricing.py`): preço por 1M tokens (USD, entrada/saída), casando por substring do nome do modelo:
  opus 15/75, sonnet 3/15, haiku 0,80/4; modelo desconhecido ou vazio = sonnet.
  `usd_to_brl` usa `AI_USD_BRL_RATE` (padrão 5.20). São valores **aproximados**, não a cobrança do gateway.
- Limites do próprio Mnemo (não do gateway): throttle `THROTTLE_AI_RATE` (60/hour), quota diária `AI_DAILY_QUOTA` (300).

## 7. Exemplos mínimos (validados)

Variável: `export ORBITA_TOKEN=...` (de um `.env` não versionado).

### curl (testado: HTTP 200, `{"ok":true,"response":"ok",...}`)

```bash
curl -sS -m 120 -X POST "https://orbita.mlutegar.com/api/ask?t=${ORBITA_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"message":"responda apenas: ok","model":"claude-sonnet-4-6"}'
```

Cuidado: não use `-v` nem `curl -G ... -d` (o `-G` transforma o POST em GET).

### Python / requests (testado: 200, `ok: True`)

```python
import os, requests

def ask(message, system=None, model="claude-sonnet-4-6"):
    payload = {"message": message, "model": model}
    if system:
        payload["system"] = system
    r = requests.post("https://orbita.mlutegar.com/api/ask",
                      params={"t": os.environ["ORBITA_TOKEN"]},
                      json=payload, timeout=120)
    if r.status_code == 400:
        raise ValueError("mensagem recusada (provável tamanho > ~20k chars)")
    if r.status_code in (502, 503, 504):
        raise TimeoutError(f"gateway {r.status_code}")
    r.raise_for_status()   # CUIDADO: a exceção contém a URL com o token; não logue str(e)
    data = r.json()
    if not data.get("ok"):
        raise ValueError(f"Orbita erro: {data}")
    return data["response"]

print(ask("responda apenas: ok"))
```

Visão (testado: 200, `images: 1`):

```python
r = requests.post("https://orbita.mlutegar.com/api/ask-image",
                  params={"t": os.environ["ORBITA_TOKEN"]},
                  data={"message": "Transcreva o texto da imagem.", "timeout": 170},
                  files=[("files", ("img.jpg", open("img.jpg", "rb").read(), "image/jpeg"))],
                  timeout=180)
print(r.json()["response"])
```

### JavaScript / TypeScript (fetch, Node 18+; testado: 200, `ok: true`)

```ts
const url = new URL("https://orbita.mlutegar.com/api/ask");
url.searchParams.set("t", process.env.ORBITA_TOKEN!);

const res = await fetch(url, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ message: "responda apenas: ok", model: "claude-sonnet-4-6" }),
  signal: AbortSignal.timeout(120_000),
});
if (!res.ok) throw new Error(`Orbita HTTP ${res.status}`); // não inclua a url na mensagem
const data = await res.json();
console.log(data.response);
```

## 8. Boas práticas

- Chame o Orbita **só do backend**; o token na query string nunca deve ir para o navegador/bundle (`VITE_*` incluído).
- Não versione `.env`; use variável de ambiente/secret manager. Rotacione o token se ele aparecer em log, issue ou histórico git.
- Não logue a URL completa nem `str(exception)` de `requests` (carrega `?t=`). Capture e registre só status e tipo.
- Trunque o prompt abaixo de ~19.000 chars antes de enviar, preservando o final.
- Timeouts: 120 s para texto, 180 s para visão. Retry: 3 tentativas com backoff exponencial 2 a 10 s só para 502/503/504 e erros
  de rede; **não** retente 400 nem 403 (o Mnemo retenta por herança de `RequestException`, o que é desperdício).
- Reduza imagens (≤ 2000 px, JPEG q85) antes de enviar; trate chamadas como lentas (2 a 10 s no teste) e use fila (Celery) para as longas.

## 9. Pontos em aberto

O que o código e os testes não permitem afirmar:

- **Rate limit do gateway:** não há tratamento de 429 nem documentação; os limites do Mnemo (`THROTTLE_AI_RATE`, `AI_DAILY_QUOTA`) são próprios.
- **Outros endpoints** do Orbita além de `/api/ask` e `/api/ask-image` (ex.: streaming, listagem de modelos, health): desconhecidos.
- **Formato do erro com `ok:false`** e dos 5xx; só se viu `{"error":"forbidden"}` (403) e `{"error":"message obrigatório"}` (400).
- **Modelos aceitos** pelo parâmetro `model`, e o modelo padrão do servidor quando omitido (no visão).
- **Limite exato** (caracteres vs bytes) e se o limite de ~20k vale também para o `message` de `/api/ask-image`.
- **Limites de imagem no gateway:** tamanho, quantidade de arquivos por requisição, formatos aceitos (o Mnemo só envia JPEG).
- **Contagem de tokens real:** o gateway não devolve `usage`; se passar a devolver, `_extract_usage` já a usaria.
- **Escopo/validade do token**, rotação, e se o token identifica o cliente (cota por token).
- **Concorrência** máxima e SLA; `elapsed_ms` no corpo sugere medição no servidor, semântica não confirmada.
- **Ambientes:** não há staging/dev conhecido; teste local consome o mesmo gateway/cota.
- O Mnemo tem um segundo caminho de visão via API Anthropic direta (`ANTHROPIC_API_KEY`), fora do escopo deste guia.

## 10. API de agentes com ferramentas (Órbita P1b)

Além de `/api/ask` e `/api/ask-image` (inalterados), existe `POST /api/v1/agents/run` para agentes com ferramentas do
consumidor (tool use executado por ele). Autenticação **separada**: `Authorization: Bearer orb_agt_...` por integração
cadastrada; o token legado `?t=` não vale nela, e a chave de agente não vale nas APIs legadas. Contrato completo,
exemplos Python/TypeScript, limites, erros e migração do IAZAN Assistente: `docs/ORBITA_AGENT_API.md`.
Os códigos de erro estruturados do P1a (`usage_limit`, `rate_limited`, `auth_invalid`...) valem também lá.
