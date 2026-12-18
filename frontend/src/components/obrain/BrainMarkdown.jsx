// P10.1.4 — Markdown das mensagens do Brain. Reutiliza o renderizador das conversas normais (ReactMarkdown + remark-gfm +
// CodeBlock com botão de copiar). Segurança: sem HTML cru (não usamos rehype-raw), só links http/https/mailto,
// imagens NUNCA carregam (o texto do modelo/documentos não pode disparar requisições nem ler arquivos locais).
// O texto ORIGINAL (Markdown) continua no SQLite e é o que "copiar" entrega.
import React, { memo } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { makeMdComponents } from '../chat/Message'
import { PromptDraftBlock, StreamCtx } from './PromptCard'

const SAFE_HREF = /^(https?:\/\/|mailto:)/i

export const brainMdComponents = (() => {
  const base = makeMdComponents(null)
  return {
    ...base,
    pre(props) {
      const ch = props.children
      const el = Array.isArray(ch) ? ch[0] : ch
      if (/language-orbita-prompt/.test(el?.props?.className || '')) return <PromptDraftBlock code={String(el.props.children ?? '').replace(/\n$/, '')} />
      return base.pre(props)
    },
    a({ href, children }) {
      if (!href || !SAFE_HREF.test(href)) return <span className="ob-md-badlink" title="Link bloqueado por segurança">{children}</span>
      return <a href={href} target="_blank" rel="noopener noreferrer nofollow">{children}</a>
    },
    img({ alt }) { return <span className="ob-md-img">{alt ? `[imagem: ${alt}]` : '[imagem]'}</span> },
    table({ children }) { return <div className="ob-md-tablewrap"><table>{children}</table></div> },
  }
})()

function BrainMarkdown({ text, streaming = false }) {
  return <StreamCtx.Provider value={streaming}><div className="ob-md"><ReactMarkdown remarkPlugins={[remarkGfm]} components={brainMdComponents}>{text || ''}</ReactMarkdown></div></StreamCtx.Provider>
}
export default memo(BrainMarkdown)
