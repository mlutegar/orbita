import React, { useState, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import useOpenInFiles from '../files/useOpenInFiles'
import { pfResolve, pfUrl } from '../files/filesApi'
import { baseName, dirName, humanSize, iconForKind, kindOf, cleanRel } from '../../utils/fileKinds'

const VISIBLE = 5

/** Miniatura pequena só para imagens. Se não carregar (arquivo ainda não escrito, caminho errado,
 *  removido), mostra o ícone de imagem em vez do quadro quebrado com o nome por cima. */
function Thumb({ src }) {
  const [bad, setBad] = useState(false)
  if (bad) return <span className="gf-thumb gf-thumb-bad" data-testid="gf-thumb-fallback"><Icon name="image" /></span>
  return <img className="gf-thumb" src={src} alt="" loading="lazy" onError={() => setBad(true)} data-testid="gf-thumb" />
}

function Row({ path, tabKey, project }) {
  const open = useOpenInFiles()
  const [res, setRes] = useState({ state: 'loading' })      // loading | ok | missing
  const rel0 = /^([A-Za-z]:[\\/]|\/)/.test(path) ? null : cleanRel(path)
  const name = baseName(path)
  const kind = kindOf(name)

  useEffect(() => {
    let dead = false
    if (!project || rel0 == null) { setRes({ state: 'ok', info: null, rel: null }); return undefined }
    setRes({ state: 'loading' })
    pfResolve(project, rel0).then(r => { if (!dead) setRes(r ? { state: 'ok', info: r.info, rel: r.rel } : { state: 'missing' }) })
    return () => { dead = true }
  }, [project, rel0])

  const rel = res.rel || rel0
  const folder = dirName(rel || path)
  const missing = res.state === 'missing'
  return (
    <div className={'gf-row' + (missing ? ' missing' : '')} data-testid="gf-row">
      <button className="gf-main" onClick={() => open(tabKey, rel || path, name)} title={missing ? 'Arquivo não encontrado no projeto' : (rel || path)}>
        {kind === 'image' && res.state === 'ok' && project && rel
          ? <Thumb src={pfUrl('raw', project, rel, { v: res.info?.mtime })} />
          : <span className="gf-ico"><Icon name={missing ? 'warn' : iconForKind(kind)} /></span>}
        <span className="gf-name">{name}</span>
        {folder && <span className="gf-folder">{folder}</span>}
        <span className="gf-size">{missing ? 'não encontrado' : res.info ? humanSize(res.info.size) : ''}</span>
      </button>
      <button className="gf-eye" onClick={() => open(tabKey, rel || path, name)} title="Abrir na aba Arquivos" aria-label={`Abrir ${name}`}><Icon name="eye" /></button>
    </div>
  )
}

/** "Arquivos gerados": lista compacta, um arquivo por linha; 5 e "ver todos (N)". */
export default function GeneratedFiles({ paths, tabKey }) {
  const { state } = useApp()
  const [all, setAll] = useState(false)
  const project = state.tabs[tabKey]?.path || ''
  const list = all ? paths : paths.slice(0, VISIBLE)
  return (
    <div className="gf" data-testid="generated-files">
      <div className="gf-head"><Icon name="folder" /> Arquivos gerados <span className="gf-count">{paths.length}</span></div>
      {list.map(p => <Row key={p} path={p} tabKey={tabKey} project={project} />)}
      {paths.length > VISIBLE && (
        <button className="gf-all" onClick={() => setAll(a => !a)} data-testid="gf-all">
          {all ? 'ver menos' : `ver todos (${paths.length})`}
        </button>
      )}
    </div>
  )
}
