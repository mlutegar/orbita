// P10.1.42 — estado do modo Arquivos, compartilhado entre a barra lateral e a tela. Fica em memória: trocar de modo
// não desmonta nada, então pasta, busca, filtro e arquivo aberto continuam como estavam.
import { useSyncExternalStore } from 'react'
import { arqGet, arqPost } from './arqApi'

let state = {
  roots: null, rootsError: '',
  view: 'recent',            // 'recent' | 'browse'
  root: '', dir: '',         // pasta atual (view 'browse')
  recentType: 'images', browseType: 'all',
  q: '',
  picking: false,            // modal "Adicionar pasta…" aberto
}
const subs = new Set()
export function arqSet(patch) { state = { ...state, ...patch }; subs.forEach(f => f()) }
export const arqGetState = () => state
export const useArq = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, arqGetState)

export const openRecent = () => arqSet({ view: 'recent', q: '' })
export const openFolder = (root, dir = '') => arqSet({ view: 'browse', root, dir, q: '' })

function applyRoots(roots) {
  const gone = state.view === 'browse' && !roots.some(r => r.id === state.root)
  arqSet({ roots, rootsError: '', ...(gone ? { view: 'recent', root: '', dir: '', q: '' } : {}) })
}

export async function loadRoots() {
  const r = await arqGet('roots')
  if (r.ok) applyRoots(r.data.roots || [])
  else arqSet({ roots: state.roots || [], rootsError: r.data?.error || 'Não foi possível ler as pastas' })
}

/** Adiciona e abre a pasta. Devolve a mensagem de erro, ou ''. */
export async function addRoot(path) {
  const r = await arqPost('roots', { path })
  if (!r.ok) return r.data?.error || 'Não foi possível adicionar a pasta'
  applyRoots(r.data.roots || [])
  openFolder(r.data.id, '')
  return ''
}

export async function removeRoot(id) {
  const r = await arqPost('roots/remove', { id })
  if (!r.ok) return r.data?.error || 'Não foi possível remover a pasta'
  applyRoots(r.data.roots || [])
  return ''
}
