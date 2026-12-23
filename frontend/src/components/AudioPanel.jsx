import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { Card, Row, Field, Message, Select } from './settings/ui'
import Icon from './Icon'

const STATE = {
  not_configured: 'Não configurado',
  configured: 'Configurado (falta autorizar o envio de áudio)',
  available: 'Disponível',
  error: 'Com erro',
}

/** Configurações > Áudio e transcrição: motor (Groq preferencial ou Whisper local) e GROQ_API_KEY (só gravada no .env privado; nunca exibida). */
export default function AudioPanel() {
  const [st, setSt] = useState(null)
  const [key, setKey] = useState('')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try { const r = await apiFetch('/api/voice/status'); if (r.ok) setSt(await r.json()) } catch { /* mantém */ }
  }, [])
  useEffect(() => { load() }, [load])

  async function post(path, body, okText) {
    setBusy(true); setMsg(null)
    try {
      const r = await api(path, body, { noRetry: true, timeout: 40000 })
      const d = await r.json().catch(() => ({}))
      setMsg(r.ok ? { ok: true, text: okText } : { ok: false, text: d.error || 'Falha.' })
      return r.ok
    } catch { setMsg({ ok: false, text: 'Erro de conexão.' }); return false }
    finally { setBusy(false); load() }
  }

  async function saveKey(e) {
    e.preventDefault()
    if (await post('/api/voice/groq/key', { key: key.trim() }, 'Chave salva no .env privado.')) setKey('')
  }
  async function removeKey() {
    if (!window.confirm('Remover a GROQ_API_KEY deste PC?')) return
    await post('/api/voice/groq/key', { key: '' }, 'Chave removida.')
  }
  async function consent(v) {
    if (v && !window.confirm('O áudio das gravações será enviado à Groq (api.groq.com) para ser transcrito. Nada é enviado sem você gravar. Permitir?')) return
    await post('/api/voice/config', { groq_consent: v }, v ? 'Envio à Groq autorizado.' : 'Envio à Groq desautorizado.')
  }
  async function testTranscription() {
    if (!window.confirm('O teste envia 1 segundo de silêncio gerado pelo Órbita à Groq. Pode gerar custo mínimo na sua conta Groq. Continuar?')) return
    await post('/api/voice/groq/test', { mode: 'transcription', confirm_cost: true }, 'Transcrição de teste funcionou.')
  }

  const g = st?.groq
  const engine = st?.config?.engine || 'auto'
  const lt = g?.last_test
  return (
    <>
      <Card icon="mic" title="Áudio e transcrição" desc="Motor usado para ditar no Brain e nas abas. Não há troca automática: se o motor escolhido falhar, o erro aparece.">
        <Row label="Motor" desc="Groq é o recomendado (não exige Python nem Whisper local).">
          <Select testId="voice-engine" value={engine === 'auto' ? 'groq' : engine}
            onChange={v => post('/api/voice/config', { engine: v }, 'Motor atualizado.')}
            options={[{ value: 'groq', label: 'Groq (whisper-large-v3) — preferencial' }, { value: 'local_whisper', label: 'Whisper local' }, { value: 'off', label: 'Desligado' }]} />
        </Row>
        <Row label="Groq" desc={g ? `${g.model} · idioma pt · temperature 0` : ''}>
          <span className="st-badge" data-testid="groq-state">{g ? STATE[g.state] : '…'}</span>
        </Row>
        {lt && <div className="st-row-desc" data-testid="groq-last-test">Último teste ({lt.kind === 'connection' ? 'conexão' : 'transcrição'}): {lt.ok ? 'ok' : lt.error}</div>}
      </Card>

      <Card title="Chave da Groq" desc="Gravada em .env privado na pasta de dados do Órbita (fora do Git e da instalação). Nunca é exibida de novo.">
        <form onSubmit={saveKey}>
          <Field label={g?.key_configured ? 'Substituir GROQ_API_KEY' : 'GROQ_API_KEY'}>
            <input className="txt" type="password" value={key} onChange={e => setKey(e.target.value)} autoComplete="off" spellCheck={false} placeholder={g?.key_configured ? '•••••••• (já cadastrada)' : 'gsk_…'} data-testid="groq-key-input" />
          </Field>
          <div className="st-actions">
            <button className="st-btn st-btn--primary" type="submit" disabled={busy || !key.trim()}><Icon name="key" /> {g?.key_configured ? 'Substituir' : 'Salvar'}</button>
            {g?.key_configured && <button className="st-btn st-btn--danger" type="button" disabled={busy} onClick={removeKey}>Remover chave</button>}
          </div>
        </form>
        <Row label="Autorizar envio de áudio à Groq" desc="Obrigatório para ditar com a Groq.">
          <button className="st-btn" type="button" disabled={busy || !g?.key_configured} onClick={() => consent(!st.config.groq_consent)} data-testid="groq-consent">
            {st?.config?.groq_consent ? 'Revogar' : 'Autorizar'}
          </button>
        </Row>
        <div className="st-actions">
          <button className="st-btn" type="button" disabled={busy || !g?.key_configured} onClick={() => post('/api/voice/groq/test', { mode: 'connection' }, 'Conexão com a Groq ok.')} data-testid="groq-test-conn">Testar conexão</button>
          <button className="st-btn" type="button" disabled={busy || !g?.key_configured} onClick={testTranscription} data-testid="groq-test-transcribe">Testar transcrição</button>
        </div>
        <Message msg={msg} />
      </Card>
    </>
  )
}
