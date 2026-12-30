// P10.1.39 — "Consulta entre projetos": chave de acesso total, pastas, projetos restritos e modo avançado (um seletor por Brain).
// A regra é aplicada no servidor (restrito > por Brain > acesso total > nenhum); esta tela só configura. Somente leitura.
import React, { useMemo, useState } from 'react'
import { Row, Toggle } from '../settings/ui'

const norm = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

// Seleção pesquisável com chips. `value`: chaves selecionadas; `options`: [{key,name}].
export function ProjectPicker({ options, value, onChange, placeholder = 'Buscar projeto…', testId, label }) {
  const [q, setQ] = useState('')
  const sel = new Set(value)
  const matches = useMemo(() => {
    const n = norm(q)
    return options.filter(o => !sel.has(o.key) && (!n || norm(o.name).includes(n))).slice(0, 50)
  }, [options, value, q]) // eslint-disable-line react-hooks/exhaustive-deps
  const byKey = new Map(options.map(o => [o.key, o]))
  return (
    <div className="ob-xp" data-testid={testId}>
      <div className="ob-chips" data-testid={testId ? testId + '-chips' : undefined}>
        {value.map(k => (
          <span key={k} className="ob-chip on ob-xp-chip" data-testid="ob-xp-chip">
            <span className="ob-xp-chip-name">{byKey.get(k)?.name || k}</span>
            <button type="button" className="ob-xp-x" aria-label={`Remover ${byKey.get(k)?.name || ''}`} onClick={() => onChange(value.filter(x => x !== k))}>×</button>
          </span>
        ))}
        {!value.length && <span className="st-row-desc">Nenhum selecionado.</span>}
      </div>
      <input className="txt ob-xp-search" type="search" value={q} onChange={e => setQ(e.target.value)} placeholder={placeholder}
        aria-label={label || placeholder} data-testid={testId ? testId + '-search' : undefined} />
      {q && (
        <ul className="ob-xp-list" role="listbox" data-testid={testId ? testId + '-list' : undefined}>
          {matches.map(o => (
            <li key={o.key}><button type="button" className="ob-xp-opt" data-testid="ob-xp-opt" onClick={() => { onChange([...value, o.key]); setQ('') }}>{o.name}</button></li>
          ))}
          {!matches.length && <li className="st-row-desc">Nenhum projeto encontrado.</li>}
        </ul>
      )}
    </div>
  )
}

const MODES = [['default', 'Padrão (segue a chave geral)'], ['all', 'Todos'], ['none', 'Nenhum'], ['some', 'Escolher…']]

export default function ObrainCross({ st, act, pathOf }) {
  const projects = st.projects || []
  const [choosing, setChoosing] = useState({})       // Brains cujo "Escolher…" está aberto (a seleção ainda pode estar vazia)
  const restricted = projects.filter(p => p.restricted).map(p => p.key)
  const opts = (except) => projects.filter(p => p.key !== except).map(p => ({ key: p.key, name: p.name }))
  const setMode = (p, mode) => {
    setChoosing(c => ({ ...c, [p.key]: mode === 'some' }))
    if (mode === 'some') return                      // só grava ao escolher o primeiro projeto
    act('access/cross', { project: pathOf(p.key), mode, targets: [] })
  }
  const total = !!st.cross_all
  return (
    <>
      <Toggle checked={total} onChange={(v) => act('access/cross_all', { enabled: v }, v ? 'Acesso total ligado (somente leitura).' : 'Acesso total desligado.')}
        label="Acesso total entre projetos" testId="ob-cross-all"
        desc="Todo Brain pode consultar todos os projetos cadastrados, só para leitura. Desligado: nenhum Brain consulta outro, a menos que você libere no modo avançado." />
      <Toggle checked={!!st.cross_folders} onChange={(v) => act('access/cross_folders', { enabled: v })}
        label="Incluir pastas dos projetos" testId="ob-cross-folders"
        desc="Além da base de conhecimento, os Brains podem pesquisar e ler (find, grep, read, list) as pastas dos outros projetos, sempre em modo leitura." />
      <Row label="Projetos restritos" stack desc="Um projeto restrito não é consultado por nenhum outro Brain, nem com o acesso total ligado.">
        <ProjectPicker options={opts()} value={restricted} testId="ob-cross-restricted" label="Buscar projeto para restringir"
          onChange={(next) => {
            const add = next.find(k => !restricted.includes(k)); const del = restricted.find(k => !next.includes(k))
            if (add) act('access/restrict', { project: pathOf(add), restricted: true })
            if (del) act('access/restrict', { project: pathOf(del), restricted: false })
          }} />
      </Row>
      <div className="st-row-desc ob-xp-block" data-testid="ob-cross-blocked">
        Sempre bloqueado, mesmo com acesso total: segredos, <code>.env</code>, chaves, certificados, bancos de dados, <code>.ssh</code> e qualquer parte do disco fora das pastas permitidas. Conversas de outros Brains nunca são lidas.
      </div>
      <details className="ob-xp-adv" data-testid="ob-cross-adv">
        <summary>Modo avançado: permissão por Brain</summary>
        <div className="st-row-desc">Vale mais que o acesso total (e menos que “restrito”). Um projeto restrito continua bloqueado.</div>
        {projects.map(p => {
          const mode = choosing[p.key] ? 'some' : p.mode
          return (
            <div key={p.key} className="ob-xp-brain" data-testid="ob-cross-brain">
              <div className="ob-xp-brain-head">
                <b className="ob-xp-brain-name">{p.name}</b>
                <select className="txt ob-xp-mode" value={mode} aria-label={`Consulta de ${p.name}`} data-testid="ob-cross-mode" onChange={e => setMode(p, e.target.value)}>
                  {MODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </div>
              {mode === 'some' && (
                <ProjectPicker options={opts(p.key)} value={(p.can_consult || []).filter(x => x !== '*')} label={`Projetos que ${p.name} pode consultar`}
                  onChange={(next) => act('access/cross', { project: pathOf(p.key), mode: 'some', targets: next })} />
              )}
            </div>
          )
        })}
        {!projects.length && <div className="st-row-desc">Abra projetos no Órbita para cadastrá-los.</div>}
      </details>
    </>
  )
}
