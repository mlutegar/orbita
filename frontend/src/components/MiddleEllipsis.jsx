import React from 'react'
import { splitName } from '../utils/names'

/**
 * Nome longo encurtado no MEIO ("gerenciar_cl…_iphone"): o começo ocupa o espaço que
 * houver (com reticências) e o final fica sempre visível. Tooltip (PC) com o nome completo;
 * no celular, o toque longo da linha abre o menu que mostra o nome inteiro.
 * Com "Quebrar nomes longos em 2 linhas" ligado (classe names-wrap), quebra em vez de encurtar.
 */
export default function MiddleEllipsis({ text }) {
  const name = String(text ?? '')
  const { head, tail } = splitName(name)
  return (
    <span className="mid-ellipsis" data-fullname={name} title={name}>
      <span className="mid-head">{head}</span>
      {tail && <span className="mid-tail">{tail}</span>}
    </span>
  )
}
