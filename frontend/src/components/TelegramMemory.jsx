import React, { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'
import Icon from './Icon'
import { Card, Row, Toggle, Message } from './settings/ui'

const SOURCE = { explicita: 'pedido no chat', confirmada: 'confirmada no chat', manual: 'adicionada à mão', importada: 'importada' }

function day(ts) {
  if (!ts) return '—'
  try { return new Date(ts * 1000).toLocaleDateString('pt-BR', { dateStyle: 'short' }) } catch { return '—' }
}

/** Configurações → Telegram → Memória (P47): o que o bot lembra, o resumo da conversa e o histórico. */
export default function TelegramMemory() {
  const { invoke } = useUiActions()
  const [mem, setMem] = useState(null)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const [newText, setNewText] = useState('')
  const [editId, setEditId] = useState(null)
  const [editText, setEditText] = useState('')
  const [days, setDays] = useState('')
  const [importMode, setImportMode] = useState('merge')
  const fileRef = useRef(null)

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/telegram/memory')
      if (r.ok) setMem(await r.json())
    } catch { /* offline: tenta de novo no próximo ciclo */ }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [load])

  useEffect(() => { if (mem && days === '') setDays(String(mem.settings.retention_days)) }, [mem, days])

  async function call(path, body, okText) {
    setBusy(true); setMsg(null)
    try {
      const r = await api(path, body || {}, { noRetry: true, timeout: 20000 })
      const j = await r.json().catch(() => ({}))
      if (j.memory) setMem(j.memory)
      if (!r.ok) setMsg({ ok: false, text: j.error || 'Não foi possível concluir.' })
      else if (okText) setMsg({ ok: true, text: typeof okText === 'function' ? okText(j) : okText })
      return r.ok ? j : null
    } catch { setMsg({ ok: false, text: 'Sem resposta do Órbita.' }); return null }
    finally { setBusy(false) }
  }

  async function add() {
    if (await call('/api/telegram/memory/add', { text: newText }, j => (j.created ? 'Item guardado.' : 'Esse item já estava na memória.'))) setNewText('')
  }
  async function saveEdit(id) {
    if (await call('/api/telegram/memory/update', { id, text: editText }, 'Item atualizado.')) setEditId(null)
  }
  async function del(f) {
    const ok = await invoke('confirm', { title: 'Apagar item', danger: true, confirmLabel: 'Apagar', message: `O bot esquece: “${f.text}”.` })
    if (ok) call('/api/telegram/memory/delete', { id: f.id }, 'Item apagado.')
  }
  async function clearHistory() {
    const ok = await invoke('confirm', { title: 'Limpar histórico', danger: true, confirmLabel: 'Limpar',
      message: 'Apaga as trocas guardadas e o resumo da conversa. A memória de longo prazo (apelidos e preferências) continua.' })
    if (ok) call('/api/telegram/memory/clear-history', {}, 'Histórico limpo.')
  }
  async function clearAll() {
    const ok = await invoke('confirm', { title: 'Apagar tudo', danger: true, confirmLabel: 'Apagar tudo',
      message: 'Apaga TODA a memória de longo prazo, o resumo e o histórico do bot. Não dá para desfazer.' })
    if (ok) call('/api/telegram/memory/clear-all', {}, 'Memória e histórico apagados.')
  }
  async function exportJson() {
    setMsg(null)
    try {
      const r = await apiFetch('/api/telegram/memory/export')
      if (!r.ok) { const j = await r.json().catch(() => ({})); return setMsg({ ok: false, text: j.error || 'Não foi possível exportar.' }) }
      const blob = new Blob([await r.text()], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url; a.download = 'orbita-memoria.json'; document.body.appendChild(a); a.click(); a.remove()
      setTimeout(() => URL.revokeObjectURL(url), 2000)
    } catch { setMsg({ ok: false, text: 'Sem resposta do Órbita.' }) }
  }
  async function importFile(e) {
    const file = e.target.files && e.target.files[0]
    e.target.value = ''
    if (!file) return
    if (file.size > 200000) return setMsg({ ok: false, text: 'Arquivo grande demais (máx. 200 KB).' })
    const text = await file.text()
    if (importMode === 'replace') {
      const ok = await invoke('confirm', { title: 'Substituir a memória', danger: true, confirmLabel: 'Substituir',
        message: 'Os itens atuais da memória de longo prazo são trocados pelos do arquivo. Itens sensíveis são sempre ignorados.' })
      if (!ok) return
    }
    call('/api/telegram/memory/import', { data: text, mode: importMode },
      j => `Importados ${j.imported.added}, repetidos ${j.imported.duplicates}, ignorados ${j.imported.skipped}.`)
  }
  function setKeep(v) { setMem(m => ({ ...m, settings: { ...m.settings, keep_history: v } })); call('/api/telegram/memory/settings', { keep_history: v }) }
  function saveDays() {
    const n = parseInt(days, 10)
    if (!(n >= 1 && n <= 3650)) { setDays(String(mem.settings.retention_days)); return setMsg({ ok: false, text: 'A retenção deve ser de 1 a 3650 dias.' }) }
    if (n !== mem.settings.retention_days) call('/api/telegram/memory/settings', { retention_days: n }, 'Retenção atualizada.')
  }

  if (!mem) return <Card icon="brain" title="Memória" desc="Carregando…"><Message msg={msg} /></Card>
  const st = mem.stats

  return (
    <Card icon="brain" title="Memória" testId="tg-memory"
      desc="O que o bot lembra entre uma conversa e outra: apelidos, preferências e contexto que você ensinou, mais o histórico e um resumo. Tudo fica só neste computador. Nunca guarda senhas, tokens, chaves, conteúdo de arquivos, respostas do Claude nem dados sensíveis.">
      {!mem.has_chat && <div className="st-row-desc" data-testid="tg-mem-nochat">Vincule um chat para o bot começar a lembrar. Você também pode adicionar itens depois de vincular.</div>}
      {mem.has_chat && !mem.linked && <div className="st-row-desc" data-testid="tg-mem-unlinked">Chat desvinculado: esta é a memória guardada do chat anterior. Ela volta a valer se o mesmo chat for vinculado de novo.</div>}
      <Message msg={msg} />

      <h4 className="st-row-label" style={{ marginTop: 10 }}>Memória de longo prazo ({mem.facts.length})</h4>
      {mem.facts.length === 0 && <div className="st-row-desc" data-testid="tg-mem-empty">Nada guardado ainda. No Telegram, diga “lembra que maia é a PLATAFORMA-MAIA”, ou adicione abaixo.</div>}
      {mem.facts.map(f => (
        <div key={f.id} className="st-row" data-testid="tg-mem-item" style={{ alignItems: 'flex-start' }}>
          <div className="st-row-text" style={{ minWidth: 0 }}>
            {editId === f.id ? (
              <input className="txt" data-testid="tg-mem-edit-input" autoFocus maxLength={mem.fact_max} value={editText}
                onChange={e => setEditText(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') saveEdit(f.id); if (e.key === 'Escape') setEditId(null) }} />
            ) : (
              <div className="st-row-label" style={{ overflowWrap: 'anywhere' }}>{f.text}</div>
            )}
            <div className="st-row-desc">
              {SOURCE[f.source] || f.source} · {day(f.created)}{f.uses ? ` · usado ${f.uses}×` : ''}
              {!f.in_prompt && <span className="st-badge" style={{ marginLeft: 6 }} title="Não cabe nos 3.000 caracteres do prompt agora (os mais antigos e menos usados saem). Continua guardado.">fora do prompt</span>}
            </div>
          </div>
          <div className="st-row-ctl" style={{ display: 'flex', gap: 6 }}>
            {editId === f.id ? (
              <>
                <button className="st-btn st-btn--sm" data-testid="tg-mem-save" disabled={busy || !editText.trim()} onClick={() => saveEdit(f.id)}><Icon name="check" /> Salvar</button>
                <button className="st-btn st-btn--sm" data-testid="tg-mem-cancel" onClick={() => setEditId(null)}><Icon name="x" /> Cancelar</button>
              </>
            ) : (
              <>
                <button className="st-btn st-btn--sm" data-testid="tg-mem-edit" aria-label="Editar" disabled={busy} onClick={() => { setEditId(f.id); setEditText(f.text) }}><Icon name="edit" /></button>
                <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-mem-delete" aria-label="Apagar" disabled={busy} onClick={() => del(f)}><Icon name="trash" /></button>
              </>
            )}
          </div>
        </div>
      ))}

      <div style={{ display: 'flex', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
        <input className="txt" style={{ flex: '1 1 240px' }} data-testid="tg-mem-new" maxLength={mem.fact_max} placeholder="Novo item (ex.: sempre crie abas novas com Opus)"
          value={newText} onChange={e => setNewText(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && newText.trim()) add() }} />
        <button className="st-btn st-btn--sm" data-testid="tg-mem-add" disabled={busy || !newText.trim() || !mem.has_chat} onClick={add}><Icon name="plus" /> Adicionar</button>
      </div>

      <h4 className="st-row-label" style={{ marginTop: 16 }}>Conversa</h4>
      <Toggle testId="tg-mem-keep" checked={mem.settings.keep_history} onChange={setKeep} label="Guardar histórico da conversa"
        desc="Desligado, o bot só lembra do que você pediu para anotar; a conversa em si é esquecida em 30 min." />
      <Row label="Retenção" desc="Trocas mais velhas viram parte do resumo e são apagadas.">
        <span style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <input className="txt" type="number" min="1" max="3650" style={{ width: 90 }} data-testid="tg-mem-days" value={days}
            onChange={e => setDays(e.target.value)} onBlur={saveDays} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur() }} />
          dias
        </span>
      </Row>
      <Row label="Tamanho do histórico" desc={`${st.history} ${st.history === 1 ? 'troca' : 'trocas'} guardadas, ${st.folded} já no resumo. O prompt leva as últimas 12 mais o resumo.`}>
        <span className="st-row-desc" data-testid="tg-mem-size">{st.history} · resumo {st.summary_chars}/{mem.summary_max}</span>
      </Row>
      <details style={{ marginTop: 6 }}>
        <summary className="st-row-desc" style={{ cursor: 'pointer' }} data-testid="tg-mem-summary-toggle">Resumo da conversa</summary>
        <div className="st-row-desc" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', marginTop: 6 }} data-testid="tg-mem-summary">
          {mem.summary || 'Ainda não há resumo: ele começa depois de 12 trocas.'}
        </div>
      </details>

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 14 }}>
        <button className="st-btn st-btn--sm" data-testid="tg-mem-export" disabled={busy || !mem.has_chat} onClick={exportJson}><Icon name="download" /> Exportar JSON</button>
        <button className="st-btn st-btn--sm" data-testid="tg-mem-import" disabled={busy || !mem.has_chat} onClick={() => fileRef.current && fileRef.current.click()}><Icon name="upload" /> Importar JSON</button>
        <select className="txt st-select" style={{ width: 'auto' }} aria-label="Ao importar" data-testid="tg-mem-import-mode" value={importMode} onChange={e => setImportMode(e.target.value)}>
          <option value="merge">Importar: juntar</option>
          <option value="replace">Importar: substituir</option>
        </select>
        <input ref={fileRef} type="file" accept="application/json,.json" style={{ display: 'none' }} data-testid="tg-mem-file" onChange={importFile} />
        <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-mem-clear-history" disabled={busy || !mem.has_chat} onClick={clearHistory}><Icon name="trash" /> Limpar histórico</button>
        <button className="st-btn st-btn--sm st-btn--danger" data-testid="tg-mem-clear-all" disabled={busy || !mem.has_chat} onClick={clearAll}><Icon name="trash" /> Apagar tudo</button>
      </div>
    </Card>
  )
}
