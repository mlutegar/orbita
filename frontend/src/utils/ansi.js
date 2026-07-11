// Parser ANSI leve — converte saída de terminal (Vite, npm, concurrently, git…)
// em segmentos { text, style } prontos pra render em <span>.
//
// Cobre o subconjunto que dev servers realmente usam: SGR (cores/negrito/etc.),
// e descarta sequências de controle não-visuais (limpar linha, mover cursor,
// título OSC). Sem HTML cru — o React cria os spans (seguro contra injeção).

// Paleta compatível com o fundo escuro do terminal (#0a0c12).
const FG = {
  30: '#4b5563', 31: '#f87171', 32: '#4ade80', 33: '#fbbf24',
  34: '#60a5fa', 35: '#e879f9', 36: '#22d3ee', 37: '#d1d5db',
  90: '#6b7280', 91: '#fca5a5', 92: '#86efac', 93: '#fde047',
  94: '#93c5fd', 95: '#f0abfc', 96: '#67e8f9', 97: '#f9fafb',
}
const BG = {
  40: '#1f2937', 41: '#7f1d1d', 42: '#14532d', 43: '#78350f',
  44: '#1e3a8a', 45: '#701a75', 46: '#155e75', 47: '#374151',
  100: '#374151', 101: '#991b1b', 102: '#166534', 103: '#92400e',
  104: '#1e40af', 105: '#86198f', 106: '#0e7490', 107: '#4b5563',
}

function emptyState() {
  return { color: null, background: null, bold: false, dim: false, italic: false, underline: false }
}

// Aplica uma sequência SGR (lista de códigos) sobre o estado atual (mutação).
function applySgr(state, codes) {
  for (let i = 0; i < codes.length; i++) {
    const n = codes[i]
    if (n === 0 || Number.isNaN(n)) { Object.assign(state, emptyState()); continue }
    if (n === 1) state.bold = true
    else if (n === 2) state.dim = true
    else if (n === 3) state.italic = true
    else if (n === 4) state.underline = true
    else if (n === 22) { state.bold = false; state.dim = false }
    else if (n === 23) state.italic = false
    else if (n === 24) state.underline = false
    else if (n === 39) state.color = null
    else if (n === 49) state.background = null
    else if (FG[n]) state.color = FG[n]
    else if (BG[n]) state.background = BG[n]
    else if (n === 38 || n === 48) {
      // cores 256/truecolor: consome os args e ignora (sem colorir)
      const target = n === 38 ? 'color' : 'background'
      if (codes[i + 1] === 5) { i += 2 }
      else if (codes[i + 1] === 2) { i += 4 }
      state[target] = null
    }
  }
}

function styleFromState(state) {
  const style = {}
  if (state.color) style.color = state.color
  if (state.background) style.background = state.background
  if (state.bold) style.fontWeight = 700
  if (state.italic) style.fontStyle = 'italic'
  if (state.underline) style.textDecoration = 'underline'
  if (state.dim && !state.color) style.opacity = 0.65
  return style
}

// Remove sequências de controle não-visuais e resolve carriage returns.
function preprocess(text) {
  // OSC (título): \x1b]...BEL ou \x1b]...ST
  let out = text.replace(/\x1b\][^\x07\x1b]*(\x07|\x1b\\)/g, '')
  // sobrescrita por \r: mantém só o trecho após o último \r de cada linha
  out = out.replace(/^.*\r(?!\n)/gm, '')
  return out
}

// Regex de sequências CSI: \x1b[ ... <letra final>
const CSI = /\x1b\[([0-9;?]*)([A-Za-z])/g

/**
 * Converte `text` numa lista de segmentos { text, style }.
 * Segmentos vazios são omitidos. Sequências não-SGR são descartadas.
 */
export function parseAnsi(text) {
  if (text == null) return []
  const src = preprocess(String(text))
  const state = emptyState()
  const segs = []
  let last = 0
  let m
  CSI.lastIndex = 0
  while ((m = CSI.exec(src)) !== null) {
    if (m.index > last) {
      segs.push({ text: src.slice(last, m.index), style: styleFromState(state) })
    }
    if (m[2] === 'm') {
      const codes = (m[1] === '' ? '0' : m[1]).split(';').map(s => parseInt(s, 10))
      applySgr(state, codes)
    }
    // outras sequências CSI (K, A, B, C, D, h, l…) são simplesmente descartadas
    last = CSI.lastIndex
  }
  if (last < src.length) {
    segs.push({ text: src.slice(last), style: styleFromState(state) })
  }
  return segs.filter(s => s.text !== '')
}
