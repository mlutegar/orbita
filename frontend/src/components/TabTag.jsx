import React from 'react'
import Icon from './Icon'
import { splitLeadingTag } from '../utils/iconMap'

/**
 * P41 — tag de aba. O nome da aba guarda o emoji da tag como prefixo (compatível com abas antigas);
 * na exibição o emoji salvo vira o ícone lucide equivalente.
 *   <TabTag name={tb.name} />{tagRest(tb.name)}
 */
export function tagRest(name) { return splitLeadingTag(name).rest }

export default function TabTag({ name, size = 'sm' }) {
  const { icon } = splitLeadingTag(name)
  return icon ? <><Icon name={icon} size={size} />{' '}</> : null
}
