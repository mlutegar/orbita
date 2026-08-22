/**
 * Extrai uma lista de sugestões numeradas da última resposta do assistente.
 * Retorna: [{ id, title, description, text, selected }]
 *
 * Formato esperado na resposta do Claude:
 *   1. **Título da melhoria**: Descrição detalhada sem limite de tamanho.
 *   2. **Outro título**: Outra descrição.
 *
 * Também aceita formato simples (sem título/descrição separados):
 *   1. Texto da sugestão
 */
export function parseSuggestions(items) {
  // Pega os últimos itens consecutivos do tipo 'assistant'
  const tail = []
  for (let i = items.length - 1; i >= 0; i--) {
    if (items[i].type === 'assistant') tail.unshift(items[i].text || '')
    else break
  }

  if (!tail.length) return []
  const fullText = tail.join('')
  const lines = fullText.split('\n')

  const suggestions = []

  // Padrão com título em negrito: "1. **Título**: descrição"
  const patternTitled = /^\*{0,2}\d+[.)]\s+\*{1,2}(.+?)\*{1,2}[:\-–]\s*(.+)/
  // Padrão simples: "1. texto qualquer" ou "- texto" ou "a. texto"
  const patternSimple = [
    /^\*{0,2}\d+[.)]\s+(.+?)\*{0,2}$/,
    /^[-•]\s+(.+)/,
    /^[a-z][.)]\s+(.+)/i,
  ]

  for (const line of lines) {
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith('#')) continue

    // Tenta formato com título + descrição
    const titled = trimmed.match(patternTitled)
    if (titled) {
      const title = titled[1].trim()
      const description = titled[2].trim()
      suggestions.push({
        id: suggestions.length,
        title,
        description,
        text: `${title}: ${description}`,
        selected: true,
      })
      continue
    }

    // Fallback: formato simples
    for (const pattern of patternSimple) {
      const match = trimmed.match(pattern)
      if (match) {
        const raw = match[1].trim().replace(/^\*{1,2}|(\*{1,2})$/g, '').trim()
        if (raw.length > 3) {
          suggestions.push({
            id: suggestions.length,
            title: raw,
            description: '',
            text: raw,
            selected: true,
          })
        }
        break
      }
    }
  }

  return suggestions
}
