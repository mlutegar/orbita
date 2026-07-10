import React from 'react'
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter'
import { vscDarkPlus, vs } from 'react-syntax-highlighter/dist/esm/styles/prism'

/**
 * Wrapper isolado do react-syntax-highlighter para permitir carregamento
 * sob demanda (React.lazy) — a lib é o maior peso do bundle.
 */
export default function Highlighter({ dark, ...props }) {
  return <SyntaxHighlighter style={dark ? vscDarkPlus : vs} {...props} />
}
