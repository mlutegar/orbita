// P61 — checagens da URL de clone no navegador (o servidor valida de novo; isto só avisa cedo).

/** Nome da pasta a partir da URL: .../dono/repo.git -> repo. */
export function suggestFolderName(url) {
  const u = String(url || '').trim().replace(/\/+$/, '')
  if (!u) return ''
  const tail = u.split(/[/:]/).pop() || ''
  return tail.replace(/\.git$/i, '').replace(/[\\:*?"<>|\x00-\x1f]/g, '').replace(/^[. ]+|[. ]+$/g, '') // eslint-disable-line no-control-regex
}

/** '' se estiver ok; senão a mensagem em português. */
export function gitUrlProblem(url) {
  const u = String(url || '').trim()
  if (!u) return ''
  if (/\s/.test(u) || u.startsWith('-')) return 'URL inválida: não use espaços.'
  const m = u.match(/^(https|ssh|git):\/\/([^/]+)\/\S+$/i)
  if (m) {
    const auth = m[2]
    if (auth.includes('@')) {
      const info = auth.slice(0, auth.lastIndexOf('@'))
      if (info.includes(':') || m[1].toLowerCase() === 'https') {
        return 'Não use usuário ou token na URL (https://usuario:token@...). Use a URL sem credencial e configure o Git no servidor (P60).'
      }
    }
    return ''
  }
  if (/^[\w.-]+@[\w.-]+:(?!\/\/)[\w.~/-]+$/.test(u)) return ''
  return 'URL inválida. Use https://github.com/dono/repo.git ou git@github.com:dono/repo.git.'
}
