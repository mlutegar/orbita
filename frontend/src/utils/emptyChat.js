// P55: lógica pura do estado vazio da aba nova (sem React, testável).

/** Título da sessão: primeira mensagem do usuário, numa linha só. */
export function sessionTitle(s) {
  const t = String(s?.first_msg || s?.last_msg || '').replace(/\s+/g, ' ').trim()
  if (!t) return 'Conversa sem título'
  return t.length > 70 ? t.slice(0, 69) + '…' : t
}

/** As `n` sessões mais recentes do projeto: com mensagens, fora a aba atual e as já abertas. */
export function recentSessions(list, currentKey, n = 3) {
  return (Array.isArray(list) ? list : [])
    .filter(s => s && s.key !== currentKey && !s.is_open && (s.msg_count || 0) > 0)
    .sort((a, b) => (b.last_active || b.created_at || 0) - (a.last_active || a.created_at || 0))
    .slice(0, n)
}

export function formatSessionDate(ts, now = Date.now()) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  const today = new Date(now)
  const yest = new Date(now - 86400000)
  const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
  if (d.toDateString() === today.toDateString()) return `Hoje, ${hora}`
  if (d.toDateString() === yest.toDateString()) return `Ontem, ${hora}`
  return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })
}
