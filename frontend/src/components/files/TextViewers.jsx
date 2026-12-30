import React, { useState, useMemo, lazy, Suspense } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { makeMdComponents } from '../chat/Message'
import { pfUrl } from './filesApi'
import { langFor, parseCsv, joinRel, dirName } from '../../utils/fileKinds'

const Highlighter = lazy(() => import('../chat/Highlighter'))

const HIGHLIGHT_MAX_BYTES = 200 * 1024     // acima disso, texto simples (realce trava em arquivos grandes)
const LINES_PAGE = 3000                     // linhas renderizadas por vez

/** Código/texto com números de linha, quebra opcional e realce de sintaxe (arquivos pequenos). */
export function CodeView({ text, name, wrap, dark, plain = false }) {
  const lines = useMemo(() => text.split('\n'), [text])
  const [shown, setShown] = useState(LINES_PAGE)
  const small = text.length <= HIGHLIGHT_MAX_BYTES
  const lang = langFor(name)
  const slice = lines.length > shown ? lines.slice(0, shown) : lines
  const content = slice.join('\n')

  if (small && !plain && lang !== 'text') {
    return (
      <div className={'pf-code' + (wrap ? ' wrap' : '')} data-testid="code-view">
        <Suspense fallback={<PlainLines lines={slice} wrap={wrap} />}>
          <Highlighter dark={dark} language={lang} PreTag="div" showLineNumbers wrapLongLines={wrap}
            lineNumberStyle={{ minWidth: '3.2em', paddingRight: '1em', textAlign: 'right', opacity: 0.45, userSelect: 'none' }}
            customStyle={{ margin: 0, padding: '10px 12px', fontSize: '12.5px', background: 'transparent', overflow: 'visible' }}
            codeTagProps={{ style: { fontFamily: 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace' } }}>
            {content}
          </Highlighter>
        </Suspense>
        {lines.length > shown && <MoreLines total={lines.length} shown={shown} onMore={() => setShown(s => s + LINES_PAGE)} />}
      </div>
    )
  }
  return (
    <div className={'pf-code' + (wrap ? ' wrap' : '')} data-testid="code-view">
      <PlainLines lines={slice} wrap={wrap} />
      {lines.length > shown && <MoreLines total={lines.length} shown={shown} onMore={() => setShown(s => s + LINES_PAGE)} />}
    </div>
  )
}

function PlainLines({ lines, wrap }) {
  return (
    <div className={'pf-plain' + (wrap ? ' wrap' : '')}>
      {lines.map((l, i) => (
        <div key={i} className="pf-ln"><span className="pf-ln-n">{i + 1}</span><span className="pf-ln-t">{l || ' '}</span></div>
      ))}
    </div>
  )
}

function MoreLines({ total, shown, onMore }) {
  return (
    <button className="pf-more" onClick={onMore}>Mostrar mais linhas ({shown.toLocaleString('pt-BR')} de {total.toLocaleString('pt-BR')})</button>
  )
}

/** CSV como tabela (primeiras 500 linhas por vez). */
export function CsvTable({ text, truncatedTail }) {
  const rows = useMemo(() => parseCsv(truncatedTail ? text.replace(/\n[^\n]*$/, '') : text), [text, truncatedTail])
  const [shown, setShown] = useState(500)
  const head = rows[0] || []
  const body = rows.slice(1, shown + 1)
  return (
    <div className="pf-csv" data-testid="csv-table">
      <table>
        <thead><tr><th className="pf-csv-n">#</th>{head.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
        <tbody>
          {body.map((r, i) => (
            <tr key={i}><td className="pf-csv-n">{i + 1}</td>{head.map((_, j) => <td key={j}>{r[j] ?? ''}</td>)}</tr>
          ))}
        </tbody>
      </table>
      {rows.length - 1 > shown && (
        <button className="pf-more" onClick={() => setShown(s => s + 500)}>Mostrar mais linhas ({shown.toLocaleString('pt-BR')} de {(rows.length - 1).toLocaleString('pt-BR')})</button>
      )}
    </div>
  )
}

/** Markdown com o mesmo renderizador do chat (código com realce, tabelas) + links/imagens relativos ao arquivo. */
export function MarkdownView({ text, project, rel, onOpenRel, urlFor }) {
  const base = dirName(rel)
  const comps = useMemo(() => {
    const c = makeMdComponents(null)
    return {
      ...c,
      img({ src, alt }) {
        if (!src) return null
        if (/^(https?:|data:)/i.test(src)) return <img src={src} alt={alt || ''} className="pf-md-img" loading="lazy" />
        const r = joinRel(base, decodeURIComponent(src.split('?')[0]))
        if (r == null) return null
        return <img src={urlFor ? urlFor(r) : pfUrl('raw', project, r)} alt={alt || ''} className="pf-md-img" loading="lazy" />
      },
      a({ href, children }) {
        if (href && !/^([a-z][a-z0-9+.-]*:|#|\/\/)/i.test(href)) {   // link relativo → abre na aba Arquivos
          const target = joinRel(base, decodeURIComponent(href.split('#')[0].split('?')[0]))
          if (target != null) return <a href="#" onClick={e => { e.preventDefault(); onOpenRel?.(target) }}>{children}</a>
        }
        if (href && href.startsWith('#')) return <a href={href}>{children}</a>
        return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
      },
    }
  }, [base, project, onOpenRel, urlFor])
  return (
    <div className="pf-md msg-claude-body" data-testid="md-view">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={comps}>{text}</ReactMarkdown>
    </div>
  )
}

/** HTML: por padrão a fonte; "Pré-visualizar" abre num iframe SEM script e SEM acesso ao Órbita. */
export function HtmlPreview({ project, rel, version }) {
  return (
    <iframe
      className="pf-html-frame"
      title="Pré-visualização"
      data-testid="html-preview"
      // sandbox vazio: sem scripts, sem same-origin, sem formulários, sem popups.
      sandbox=""
      referrerPolicy="no-referrer"
      src={pfUrl('raw', project, rel, { v: version })}
    />
  )
}
