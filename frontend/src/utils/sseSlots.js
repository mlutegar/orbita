/**
 * P10.1.26.1 — vagas de conexão ao vivo (SSE) entre as janelas do Órbita abertas no MESMO navegador.
 *
 * Causa comprovada: cada janela segurava 1 SSE para sempre e o Chromium só abre 6 conexões HTTP/1.1 por endereço, somando todas as
 * janelas. Com 6 abertas não sobrava conexão: envio, diagnóstico leve e abrir aba ficavam pendentes até o timeout COM O SERVIDOR
 * SAUDÁVEL (respondendo em ~2 ms). Aqui as janelas combinam entre si (BroadcastChannel, mesmo navegador + mesmo endereço = mesmo
 * limite) quem fica ao vivo: visíveis primeiro, depois as usadas por último. As demais pausam e religam ao voltar a ser usadas (o
 * `hello` do servidor refaz o estado). Toda janela ao vivo recebe os eventos de todas as abas, então os avisos continuam chegando.
 */
export const VISIBLE_LIMIT = 4     // no máximo 4 ao vivo no total: sobram ao menos 2 conexões para pedidos
export const HIDDEN_LIMIT = 3      // janela oculta só mantém a conexão se estiver entre as 3 primeiras
const SETTLE_MS = 200

/** a tem prioridade sobre b? (visível > usada por último > id, para nunca empatar) */
export function ranksBefore(a, b) {
  if (a.visible !== b.visible) return a.visible
  if (a.since !== b.since) return a.since > b.since
  return a.id < b.id
}

export function mayStream(self, peers) {
  const ahead = [...peers].filter(p => ranksBefore(p, self)).length
  return ahead < (self.visible ? VISIBLE_LIMIT : HIDDEN_LIMIT)
}

/**
 * Coordenação sem estado persistente: a cada rodada ('who') todos se reapresentam, então janela que morreu some sozinha.
 * PAUSAR é imediato (saber de mais janelas só tira prioridade); LIGAR espera SETTLE_MS para ouvir as respostas.
 */
export function createSseSlots({ id, channel, visible, onChange, now = Date.now, setTimer = setTimeout, clearTimer = clearTimeout }) {
  const self = { id, visible, since: visible ? now() : 0 }
  const peers = new Map()
  let live = false, timer = null, closed = false

  const post = type => { try { channel?.postMessage({ type, ...self }) } catch { /* canal fechado */ } }
  function set(v) {
    if (closed || v === live) return
    live = v
    onChange(v)
  }
  function settle() {
    clearTimer(timer)
    timer = setTimer(() => { if (mayStream(self, peers.values())) set(true) }, SETTLE_MS)
  }
  function round() {
    if (closed) return
    if (!channel) { set(true); return }         // navegador sem BroadcastChannel: comportamento antigo
    peers.clear()
    post('who')
    settle()
  }
  function receive(m) {
    if (closed || !m || !m.id || m.id === self.id) return
    if (m.type === 'bye') {
      peers.delete(m.id)
      if (!live) round()
      return
    }
    if (m.type === 'who') peers.clear()
    peers.set(m.id, { id: m.id, visible: !!m.visible, since: Number(m.since) || 0 })
    if (m.type === 'who') post('state')
    if (!mayStream(self, peers.values())) set(false)
    else if (!live) settle()
  }
  if (channel) channel.onmessage = e => receive(e.data)

  return {
    start: round,
    setVisible(v) {
      self.visible = v
      if (v) self.since = now()
      round()
    },
    /** foco/clique numa janela visível porém pausada (muitas lado a lado): ela passa à frente. */
    touch() {
      self.since = now()
      if (!live) round()
    },
    /** congelada/fechando: solta a conexão na hora, porque depois não poderá responder às outras. */
    leave() { set(false); clearTimer(timer); post('bye') },
    stop() { clearTimer(timer); post('bye'); closed = true },
    get live() { return live },
  }
}
