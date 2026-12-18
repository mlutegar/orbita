// P10.1.11 — Configurações → "Acesso a arquivos e entre projetos": o que o Brain pode LER. Somente leitura; nada aqui executa comandos.
import React, { useCallback, useEffect, useState } from 'react'
import { Card, Row, Toggle } from '../settings/ui'
import FolderBrowserModal from '../FolderBrowserModal'
import { oGet, oPost } from './obrainApi'

const KIND = { project: 'Pasta do projeto', kb: 'Base de conhecimento', extra: 'Pasta extra' }

export default function ObrainAccess({ projects = [] }) {
  const [st, setSt] = useState(null)
  const [msg, setMsg] = useState(null)
  const [browsing, setBrowsing] = useState(false)
  const [audit, setAudit] = useState(null)
  const [who, setWho] = useState('')
  const load = useCallback(async () => {
    const r = await oGet('access', who ? { project: who } : undefined)
    if (r.ok) setSt(r)
  }, [who])
  useEffect(() => { load() }, [load])
  const act = async (path, body, okText) => {
    const r = await oPost(path, body)
    setMsg(r.ok ? (okText ? { kind: 'ok', text: okText } : null) : { kind: 'err', text: r.error || 'Falhou.' })
    await load()
  }
  if (!st) return null
  const pathOf = (k) => projects.find(p => p.key === k)?.path || k
  return (
    <Card icon="folder" title="Acesso a arquivos e entre projetos" testId="ob-access"
      desc="O Brain só LÊ, sob demanda, as pastas autorizadas abaixo (nunca todo o disco, nunca segredos, chaves ou .env) e só consulta o conhecimento de outro projeto se você autorizar. Ele não executa comandos nem altera arquivos.">
      <Toggle checked={st.enabled} onChange={(v) => act('access/enable', { enabled: v })} label="Permitir que o Brain leia arquivos autorizados" testId="ob-access-enabled" />
      <Row label="Pastas autorizadas para um Brain" stack>
        <select className="txt" value={who} onChange={e => setWho(e.target.value)} aria-label="Brain" data-testid="ob-access-who">
          <option value="">(escolha um Brain para ver as pastas)</option>
          {projects.map(p => <option key={p.key} value={pathOf(p.key)}>{p.name}</option>)}
        </select>
        {who && (st.roots || []).map((r, i) => <div key={i} className="st-row-desc" data-testid="ob-access-root"><b>{KIND[r.kind] || r.kind}</b> · {r.label} <code>{r.path}</code></div>)}
        {who && !(st.roots || []).length && <div className="st-row-desc">Nenhuma pasta disponível para este Brain.</div>}
      </Row>
      <Row label="Pastas extras (valem para todos os Brains)" stack>
        {(st.extra_roots || []).map(r => (
          <div key={r.id} className="st-row-desc" data-testid="ob-access-extra">
            <b>{r.label}</b> <code>{r.path}</code>{' '}
            <button className="ob-link" onClick={() => act('access/roots/remove', { id: r.id }, 'Acesso revogado.')} data-testid="ob-access-revoke">revogar</button>
          </div>
        ))}
        {!(st.extra_roots || []).length && <div className="st-row-desc">Nenhuma. Ex.: pasta de relatórios, evidências ou documentos técnicos.</div>}
        <button className="confirm-btn" onClick={() => setBrowsing(true)} data-testid="ob-access-add">Autorizar pasta…</button>
        {browsing && <FolderBrowserModal mode="root" title="Pasta que o Brain poderá ler" onClose={() => setBrowsing(false)}
          onAddRoot={(p) => { setBrowsing(false); act('access/roots/add', { path: p }, 'Pasta autorizada (somente leitura).') }} />}
      </Row>
      <Row label="Consulta entre projetos" stack desc="Por padrão nenhum Brain consulta outro. Marque quais projetos cada Brain pode consultar (só a base de conhecimento, nunca conversas nem pastas).">
        {(st.projects || []).map(p => (
          <div key={p.key} className="st-row-desc" data-testid="ob-access-cross">
            <b>{p.name}</b> pode consultar:{' '}
            {(st.projects || []).filter(q => q.key !== p.key && !q.restricted).map(q => {
              const on = (p.can_consult || []).includes(q.key) || (p.can_consult || []).includes('*')
              return <label key={q.key} style={{ marginRight: 10 }}><input type="checkbox" checked={on} disabled={(p.can_consult || []).includes('*')}
                onChange={e => act('access/cross', { project: pathOf(p.key), targets: [...(p.can_consult || []).filter(x => x !== q.key), ...(e.target.checked ? [q.key] : [])] })} /> {q.name}</label>
            })}
            <label style={{ marginLeft: 6 }}><input type="checkbox" checked={p.restricted} onChange={e => act('access/restrict', { project: pathOf(p.key), restricted: e.target.checked })} /> restrito (ninguém consulta)</label>
          </div>
        ))}
        {!(st.projects || []).length && <div className="st-row-desc">Abra projetos no Órbita para cadastrá-los.</div>}
        <div className="st-row-desc">Limites por mensagem: {st.limits?.rounds} rodadas, {st.limits?.files} arquivos, {Math.round((st.limits?.chars || 0) / 1000)} mil caracteres. Sem papéis corporativos granulares nesta versão: o controle é por projeto, neste computador.</div>
      </Row>
      <Row label="Auditoria (sem conteúdo)" stack>
        <button className="ob-link" onClick={async () => { const r = await oGet('access/audit', { limit: 30 }); setAudit(r.items || []) }} data-testid="ob-access-audit-btn">ver últimas consultas</button>
        {audit && <ul data-testid="ob-access-audit" style={{ margin: '4px 0 0 16px', fontSize: 12 }}>{audit.slice().reverse().map((a, i) => <li key={i}>{a.op} · {a.status} · {a.requester}{a.target && a.target !== a.requester ? ` → ${a.target}` : ''} · {a.path || ''} · {a.bytes || 0} B · {a.ms} ms</li>)}</ul>}
      </Row>
      {msg && <div className={'st-msg ' + msg.kind} role="status" data-testid="ob-access-msg">{msg.text}</div>}
    </Card>
  )
}
