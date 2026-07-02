/**
 * Extrai uma lista de sugestões numeradas/com marcadores da última resposta do assistente.
 * Retorna: [{ id, text, selected }]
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
  const patterns = [
    /^\d+[.)]\s+(.+)/,     // "1. texto" ou "1) texto"
    /^[-*•]\s+(.+)/,       // "- texto" ou "* texto"
    /^[a-z][.)]\s+(.+)/i,  // "a. texto" ou "a) texto"
  ]

  for (const line of lines) {
    const trimmed = line.trim()
    for (const pattern of patterns) {
      const match = trimmed.match(pattern)
      if (match) {
        const text = match[1].trim()
        if (text.length > 3) {
          suggestions.push({ id: suggestions.length, text, selected: true })
        }
        break
      }
    }
  }

  return suggestions
}
