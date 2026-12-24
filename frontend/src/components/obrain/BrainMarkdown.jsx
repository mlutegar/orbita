// P10.1.4/P10.1.10 — Markdown das mensagens do Brain. Reutiliza o renderizador das conversas normais (ReactMarkdown + remark-gfm +
// CodeBlock com botão de copiar). Segurança: sem HTML cru (não usamos rehype-raw), só links http/https/mailto,
// imagens NUNCA carregam (o texto do modelo/documentos não pode disparar requisições nem ler arquivos locais).
// O texto ORIGINAL (Markdown) continua no SQLite e é o que "copiar" entrega.
// P10.1.10: referências técnicas de anexos ([anexo:att_...]) viram chips amigáveis e clicáveis (nome do arquivo).
import React, { createContext, memo, useContext, useMemo } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { makeMdComponents } from '../chat/Message'
import { PromptDraftBlock, StreamCtx, PromptRefsCtx } from './PromptCard'
import { FollowupBlock, MsgIdCtx } from './FollowupCard'
import { MensagemBlock, SaveAsMessage } from './MensagemCard'

const SAFE_HREF = /^(https?:\/\/|mailto:)/i
export const ATT_REF = /\[anexo:\s*([A-Za-z0-9_-]{4,64})\s*\]/g
const PROMPT_FENCE = /```orbita-prompt[ \t]*\n([\s\S]*?)```/g

// id do anexo -> {name, att?}; fornecido pela conversa (anexos das mensagens) e usado para trocar o ID técnico pelo nome
export const AttachRefCtx = createContext({ byId: {}, open: () => {} })

export function linkAttachmentRefs(text, byId = {}) {
  return (text || '').replace(ATT_REF, (_m, id) => {
    const name = (byId[id]?.name || 'anexo').replace(/[[\]()]/g, ' ')
    return `[${name}](#anexo-${id})`
  })
}

export function promptBodies(text) {
  const out = []
  let m
  const re = new RegExp(PROMPT_FENCE.source, 'g')
  while ((m = re.exec(text || ''))) out.push(m[1].trim())
  return out
}

function AttachChip({ id, children }) {
  const { open } = useContext(AttachRefCtx)
  return <button type="button" className="ob-attchip" onClick={() => open(id)} title="Abrir anexo" data-testid="ob-attchip">{children}</button>
}

export const brainMdComponents = (() => {
  const base = makeMdComponents(null)
  return {
    ...base,
    pre(props) {
      const ch = props.children
      const el = Array.isArray(ch) ? ch[0] : ch
      if (/language-orbita-prompt/.test(el?.props?.className || '')) return <PromptDraftBlock code={String(el.props.children ?? '').replace(/\n$/, '')} />
      if (/language-orbita-continuacao/.test(el?.props?.className || '')) return <FollowupBlock code={String(el.props.children ?? '').replace(/\n$/, '')} />   // P10.1.20
      if (/language-orbita-mensagem/.test(el?.props?.className || '')) return <MensagemBlock code={String(el.props.children ?? '').replace(/\n$/, '')} />   // P10.1.27
      if (/language-orbita-memory/.test(el?.props?.className || '')) return null   // registro automático: aparece só como a indicação discreta "Memória atualizada"
      // P10.1.27.3: só blocos de TEXTO comum ganham a ação manual (nunca código, comandos ou relatórios)
      const lang = (/language-([\w-]+)/.exec(el?.props?.className || '') || [])[1] || ''
      const body = String(el?.props?.children ?? '').replace(/\n$/, '')
      if (['', 'text', 'txt', 'plain', 'plaintext'].includes(lang.toLowerCase())) return <>{base.pre(props)}<SaveAsMessage text={body} /></>
      return base.pre(props)
    },
    a({ href, children }) {
      const m = /^#anexo-([A-Za-z0-9_-]+)$/.exec(href || '')
      if (m) return <AttachChip id={m[1]}>{children}</AttachChip>
      if (!href || !SAFE_HREF.test(href)) return <span className="ob-md-badlink" title="Link bloqueado por segurança">{children}</span>
      return <a href={href} target="_blank" rel="noopener noreferrer nofollow">{children}</a>
    },
    img({ alt }) { return <span className="ob-md-img">{alt ? `[imagem: ${alt}]` : '[imagem]'}</span> },
    table({ children }) { return <div className="ob-md-tablewrap"><table>{children}</table></div> },
  }
})()

function BrainMarkdown({ text, streaming = false, refs = [], attachments = {}, msgId = '' }) {
  const shown = useMemo(() => linkAttachmentRefs(text, attachments), [text, attachments])
  const idxByBody = useMemo(() => { const mp = new Map(); promptBodies(text).forEach((b, i) => { if (!mp.has(b)) mp.set(b, i) }); return mp }, [text])
  const pr = useMemo(() => ({ refs, idxByBody }), [refs, idxByBody])
  return <StreamCtx.Provider value={streaming}><PromptRefsCtx.Provider value={pr}><MsgIdCtx.Provider value={msgId}><div className="ob-md">
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={brainMdComponents}>{shown}</ReactMarkdown>
  </div></MsgIdCtx.Provider></PromptRefsCtx.Provider></StreamCtx.Provider>
}
export default memo(BrainMarkdown)
