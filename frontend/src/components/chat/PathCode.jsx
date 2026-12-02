import React, { useState, useEffect } from 'react'
import { useApp, getPathFromKey } from '../../context/AppContext'
import useOpenInFiles from '../files/useOpenInFiles'
import { pfResolve } from '../files/filesApi'
import { kindOf, extOf, cleanRel, relativeTo } from '../../utils/fileKinds'

// Parece um caminho de arquivo? (tem extensão conhecida; sem espaço/URL/comando)
const PATH_RE = /^(?:[A-Za-z]:[\\/]|\.{0,2}\/)?[\w@.+()\\/-]+\.[A-Za-z0-9]{1,8}$/

export function looksLikePath(t) {
  const s = String(t || '').trim()
  if (!s || s.length > 260 || /\s|:\/\/|^https?:/.test(s) || !PATH_RE.test(s)) return false
  if (kindOf(s) === 'other' && !/[\\/]/.test(s)) return false     // "os.path", "self.x": só com pasta
  if (!extOf(s)) return false
  return true
}

// existência verificada uma vez por (projeto, caminho)
const seen = new Map()

/** `caminho/do/arquivo.ext` no texto do Claude: se o arquivo existe no projeto, vira link para a aba Arquivos. */
export default function PathCode({ text, tabKey, codeProps }) {
  const { state } = useApp()
  const open = useOpenInFiles()
  const project = (tabKey && state.tabs[tabKey]?.path) || (tabKey ? getPathFromKey(tabKey) : '')
  const cand = looksLikePath(text)
  const abs = cand && /^([A-Za-z]:[\\/]|\/)/.test(text)
  const rel = cand ? (abs ? relativeTo(project, text) : cleanRel(text.replace(/^\.\//, ''))) : null
  const key = `${project}|${rel}`
  const [ok, setOk] = useState(() => seen.get(key) ?? null)

  useEffect(() => {
    if (!cand || !project || rel == null) return undefined
    if (seen.has(key)) { setOk(seen.get(key)); return undefined }
    let dead = false
    pfResolve(project, rel).then(r => { seen.set(key, !!r); if (!dead) setOk(!!r) })
    return () => { dead = true }
  }, [cand, project, rel, key])

  if (cand && ok && rel != null) {
    return (
      <code className="md-code-inline md-path-link" role="link" tabIndex={0} title="Abrir na aba Arquivos" data-testid="path-link"
        onClick={() => open(tabKey, text, text.split(/[\\/]/).pop())}
        onKeyDown={e => { if (e.key === 'Enter') open(tabKey, text, text.split(/[\\/]/).pop()) }}
        {...codeProps}>{text}</code>
    )
  }
  return <code className="md-code-inline" {...codeProps}>{text}</code>
}

/** Link markdown: caminho relativo/absoluto do projeto abre na aba Arquivos; o resto abre em nova aba. */
export function PathLink({ href, tabKey, children }) {
  const open = useOpenInFiles()
  const isExternal = !href || /^([a-z][a-z0-9+.-]*:|#|\/\/)/i.test(href) && !/^[A-Za-z]:[\\/]/.test(href)
  if (!isExternal && looksLikePath(decodeURIComponent(href))) {
    const p = decodeURIComponent(href)
    return <a href="#" onClick={e => { e.preventDefault(); open(tabKey, p, p.split(/[\\/]/).pop()) }}>{children}</a>
  }
  return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
}
