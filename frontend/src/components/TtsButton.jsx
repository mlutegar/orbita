// P10.1.23.3 — botão Ouvir/Parar por resposta + ajustes (voz pt-BR, leitura automática, consentimento).
import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { apiFetch } from '../api'
import Icon from './Icon'
import { ttsPrefs, ttsSubscribe, ttsState, ttsSpeak, ttsStop, ttsClaimAuto } from '../utils/tts'

let infoP = null
const loadInfo = () => (infoP ||= apiFetch('/api/tts/status', { timeout: 8000 }).then(r => r.json()).catch(() => { infoP = null; return null }))
const snap = () => { const s = ttsState(); return s.id + '|' + s.status + '|' + s.error + '|' + ttsPrefs.consent() + ttsPrefs.voice() + ttsPrefs.auto() }

export default function TtsButton({ id, text, streaming = false, mode = 'link', className = '' }) {
  useSyncExternalStore(ttsSubscribe, snap)
  const s = ttsState()
  const mine = s.id === id
  const [info, setInfo] = useState(null)
  const [dlg, setDlg] = useState(false)       // consentimento
  const [cfg, setCfg] = useState(false)       // ajustes
  const wasStreaming = useRef(streaming)
  useEffect(() => { loadInfo().then(setInfo) }, [])

  // Leitura automática: só resposta que ACABOU de terminar de chegar aqui (nunca histórico/reconexão) e 1x por id.
  useEffect(() => {
    const done = wasStreaming.current && !streaming
    wasStreaming.current = streaming
    if (!done || !text || !ttsPrefs.auto() || !ttsPrefs.consent() || !info?.available) return
    if (ttsState().id != null || !ttsClaimAuto(id)) return
    ttsSpeak(id, text)
  }, [streaming, text, id, info])

  if ((info && !info.available) || streaming) return null
  const click = () => {
    if (mine) return ttsStop()
    if (!ttsPrefs.consent()) return setDlg(true)
    ttsSpeak(id, text)
  }
  const label = mine ? (s.status === 'loading' ? 'Parar (preparando…)' : 'Parar') : 'Ouvir'
  const accept = () => { ttsPrefs.setConsent(true); setDlg(false); ttsSpeak(id, text) }
  const box = { position: 'fixed', inset: 0, zIndex: 9999, background: 'rgba(0,0,0,.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }
  const card = { background: 'var(--z900, #18181b)', color: 'var(--z200, #e4e4e7)', border: '1px solid var(--z700, #3f3f46)', borderRadius: 10, padding: 16, maxWidth: 420, fontSize: 13 }
  return (
    <>
      <span className={'tts-wrap ' + className} style={{ display: 'inline-flex', gap: 6, alignItems: 'center', position: 'relative' }}>
        <button type="button" className={mode === 'link' ? 'ob-act' : ''} data-testid="tts-btn" aria-label={label} onClick={click} title={mine ? 'Parar leitura (Esc)' : 'Ouvir esta resposta'}
          style={mode === 'link' ? undefined : { background: 'transparent', border: 'none', cursor: 'pointer', color: 'inherit', padding: 0, font: 'inherit' }}>
          {mode === 'link' ? <><Icon name={mine ? 'stop-sq' : 'volume'} size={14} /><span className="ob-act-t">{label}</span></> : <>{mine ? '■' : '🔊'} {label}</>}
        </button>
        <button type="button" className={mode === 'link' ? 'ob-act' : undefined} data-testid="tts-cfg" aria-label="Ajustes de voz" title="Ajustes de voz" onClick={() => setCfg(v => !v)}
          style={mode === 'link' ? undefined : { background: 'transparent', border: 'none', cursor: 'pointer', color: 'inherit', padding: 0 }}>{mode === 'link' ? <Icon name="settings" size={14} /> : '⚙'}</button>
        {cfg && <div data-testid="tts-panel" style={{ ...card, position: 'absolute', bottom: '100%', right: 0, zIndex: 50, width: 260, padding: 10 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>Voz (pt-BR)<br />
            <select data-testid="tts-voice" value={ttsPrefs.voice()} onChange={e => ttsPrefs.setVoice(e.target.value)} style={{ width: '100%' }}>
              {(info?.voices || [{ id: ttsPrefs.voice(), label: ttsPrefs.voice() }]).map(v => <option key={v.id} value={v.id}>{v.label}</option>)}
            </select></label>
          <label style={{ display: 'block', marginBottom: 8 }}><input type="checkbox" data-testid="tts-auto" checked={ttsPrefs.auto()}
            onChange={e => { if (e.target.checked && !ttsPrefs.consent()) { setCfg(false); setDlg(true); return } ttsPrefs.setAuto(e.target.checked) }} /> Ler respostas novas automaticamente</label>
          {ttsPrefs.consent() && <button type="button" className="ob-link" onClick={() => { ttsPrefs.setConsent(false); ttsPrefs.setAuto(false); ttsStop() }}>Revogar autorização de envio</button>}
        </div>}
        {!mine && s.error && s.id == null && <span role="status" style={{ color: 'rgb(248 113 113)' }} data-testid="tts-err" title={s.error}>⚠</span>}
      </span>
      {dlg && createPortal(
        <div style={box} role="dialog" aria-modal="true" data-testid="tts-consent" onClick={() => setDlg(false)}>
          <div style={card} onClick={e => e.stopPropagation()}>
            <b>Ouvir em voz alta</b>
            <p style={{ margin: '8px 0' }}>{info?.notice || 'O texto da resposta será enviado a um serviço de voz online externo (Microsoft, via edge-tts não oficial).'}</p>
            <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
              <button type="button" onClick={() => setDlg(false)}>Cancelar</button>
              <button type="button" data-testid="tts-accept" onClick={accept}>Autorizar e ouvir</button>
            </div>
          </div>
        </div>, document.body)}
    </>
  )
}
