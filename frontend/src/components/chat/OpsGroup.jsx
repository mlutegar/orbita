import React, { useEffect, useState } from 'react'
import Icon from '../Icon'
import { FileActions } from './Message'
import { copyToClipboard } from '../../utils/clipboard'
import { bgTime, entrySummary, isOpen, setOpen, summaryLabel, summarizeOps } from '../../utils/opsGroups'

const STATE_ICON = { running: null, completed: 'done', failed: 'warn', stopped: 'blocked', lost: 'help' }

function StateIcon({ e }) {
  if (e.kind === 'tool') return e.failed ? <Icon name="warn" /> : <Icon name="wrench" />
  const st = e.status
  if (st === 'running') return <span className="bg-process-spinner" data-testid="op-spinner" />
  return <Icon name={STATE_ICON[st] || 'done'} />
}

function CodeBox({ text, label }) {
  const [ok, setOk] = useState(false)
  return (
    <div className="ops-code">
      <button className="ops-copy" type="button" title="Copiar" aria-label={`Copiar ${label}`}
        onClick={async () => { if (await copyToClipboard(text)) { setOk(true); setTimeout(() => setOk(false), 1500) } }}>
        <Icon name={ok ? 'check' : 'copy'} /> {ok ? 'copiado' : 'copiar'}
      </button>
      <pre>{text}</pre>
    </div>
  )
}

function Detail({ e, tabKey }) {
  if (e.kind === 'tool') {
    const diff = Array.isArray(e.item?.diff) ? e.item.diff : []
    return (
      <div className="ops-detail">
        {e.summary && <CodeBox text={e.summary} label="comando" />}
        {diff.length > 0 && (
          <pre className="tool-diff">
            {diff.map((ln, i) => (
              <div key={i} className={ln.startsWith('+') ? 'diff-add' : ln.startsWith('-') ? 'diff-del' : ln.startsWith('@@') ? 'diff-hunk' : 'diff-ctx'}>{ln || ' '}</div>
            ))}
          </pre>
        )}
        {e.item?.file_path && <FileActions filePath={e.item.file_path} tabKey={tabKey} toolName={e.name} />}
        {e.output ? <CodeBox text={e.output} label="saída" /> : null}
      </div>
    )
  }
  if (e.kind === 'proc') return <div className="ops-detail"><CodeBox text={e.cmd} label="comando" /></div>
  return (
    <div className="ops-detail">
      <CodeBox text={e.command || e.desc} label="comando" />
      {e.exit != null && <div className="ops-meta">código de saída {e.exit}</div>}
    </div>
  )
}

function Entry({ e, gkey, mode, tabKey, now }) {
  const k = `${gkey}|${e.key}`
  const [, bump] = useState(0)
  const open = isOpen(k, mode) // reage à mudança do modo; o que o usuário abriu/fechou prevalece
  const toggle = () => { setOpen(k, !open); bump(n => n + 1) }
  const time = e.kind === 'bg' ? bgTime(e, now) : ''
  const status = e.kind === 'bg' ? (e.status === 'running' ? 'rodando' : e.status === 'completed' ? 'concluída' : e.status === 'failed' ? 'falhou' : e.status === 'stopped' ? 'parada' : 'sem resultado') : ''
  return (
    <div className={`ops-entry ${e.failed || e.status === 'failed' ? 'is-fail' : ''}`} data-testid="ops-entry" data-kind={e.kind} data-status={e.status || (e.failed ? 'failed' : 'ok')}>
      <button type="button" className="ops-entry-head" aria-expanded={open} onClick={toggle}>
        <span className="ops-arrow"><Icon name={open ? 'chevron-down' : 'chevron-right'} /></span>
        <span className="ops-entry-icon"><StateIcon e={e} /></span>
        {e.kind === 'tool' && <strong className="ops-name">{e.name}</strong>}
        {e.kind === 'bg' && <strong className="ops-name">Tarefa</strong>}
        {e.kind === 'proc' && <strong className="ops-name">Processo</strong>}
        <span className="ops-entry-text">{entrySummary(e)}</span>
        {status && <span className="ops-entry-state" data-testid="ops-state">{status}{time ? ` · ${time}` : ''}</span>}
      </button>
      {open && <Detail e={e} tabKey={tabKey} />}
    </div>
  )
}

/** Uma linha recolhida por trecho de operações entre duas mensagens do Claude. */
export default function OpsGroup({ block, tabKey, mode }) {
  const gkey = `${tabKey}|${block.anchor}`
  const [, bump] = useState(0)
  const open = isOpen(gkey, mode)
  const s = summarizeOps(block.entries)
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!s.running) return undefined
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [s.running])
  const toggle = () => { setOpen(gkey, !open); bump(n => n + 1) }
  const lead = s.running ? <span className="bg-process-spinner" /> : s.failed ? <Icon name="warn" /> : null
  return (
    <div className={`ops-group ${s.failed ? 'has-fail' : ''}`} data-testid="ops-group" data-failed={s.failed} data-running={s.running}>
      <button type="button" className="ops-toggle" aria-expanded={open} onClick={toggle} data-testid="ops-toggle">
        <span className="ops-arrow"><Icon name={open ? 'chevron-down' : 'chevron-right'} /></span>
        {lead}
        <span className="ops-label">{summaryLabel(block.entries)}</span>
      </button>
      {open && (
        <div className="ops-body" data-testid="ops-body">
          {block.entries.map(e => <Entry key={e.key} e={e} gkey={gkey} mode={mode} tabKey={tabKey} now={now} />)}
        </div>
      )}
    </div>
  )
}
