import React, { useState, useRef } from 'react'
import { useApp } from '../../context/AppContext'
import { apiFetch } from '../../api'
import Icon from '../Icon'

const SIZES = [
  { value: '1024x1024', label: '1:1 — Quadrado' },
  { value: '1792x1024', label: '16:9 — Paisagem' },
  { value: '1024x1792', label: '9:16 — Retrato (stories)' },
]

const MODELS = [
  { value: 'dall-e-3',    label: 'DALL-E 3 (melhor qualidade)' },
  { value: 'gpt-image-2', label: 'GPT Image 2 (mais rápido)' },
]

const QUALITIES = [
  { value: 'standard', label: 'Padrão' },
  { value: 'hd',       label: 'HD (mais detalhado, mais lento)' },
]

export default function ImageGenScreen({ active }) {
  const { dispatch } = useApp()
  const [prompt, setPrompt]     = useState('')
  const [size, setSize]         = useState('1024x1024')
  const [model, setModel]       = useState('dall-e-3')
  const [quality, setQuality]   = useState('standard')
  const [loading, setLoading]   = useState(false)
  const [result, setResult]     = useState(null)  // { url, revised_prompt }
  const [error, setError]       = useState(null)
  const [history, setHistory]   = useState([])
  const textRef = useRef(null)

  function goBack() {
    dispatch({ type: 'SET_SCREEN', screen: 'settings' })
  }

  async function generate() {
    if (!prompt.trim() || loading) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const r = await apiFetch('/api/image/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: prompt.trim(), size, model, quality }),
      })
      const d = await r.json()
      if (d.error) { setError(d.error); return }
      setResult(d)
      setHistory(h => [{ ...d, prompt: prompt.trim(), size, model }, ...h.slice(0, 9)])
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  function downloadImage(url, idx) {
    const a = document.createElement('a')
    a.href = url
    a.download = `imagem-${Date.now()}-${idx}.png`
    a.target = '_blank'
    a.click()
  }

  if (!active) return null

  return (
    <div className="scr on" id="image-gen">
      {/* header */}
      <div className="top">
        <button onClick={goBack}>‹ Voltar</button>
        <div className="title"><Icon name="palette" /> Gerar Imagem</div>
      </div>

      <div className="pad" style={{ flex: 1, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 14 }}>

        {/* prompt */}
        <div style={{ background: 'var(--card)', borderRadius: 12, padding: 16 }}>
          <label style={{ fontSize: 13, color: 'var(--muted)', display: 'block', marginBottom: 8 }}>
            Descreva a imagem que você quer gerar:
          </label>
          <textarea
            ref={textRef}
            className="txt"
            value={prompt}
            onChange={e => setPrompt(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) generate() }}
            placeholder="Ex: um gato astronauta flutuando no espaço, arte digital, cores vibrantes..."
            style={{ height: 100, padding: 12, fontSize: 15, resize: 'vertical', lineHeight: 1.5 }}
          />
        </div>

        {/* opções */}
        <div style={{ background: 'var(--card)', borderRadius: 12, padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div>
            <label style={{ fontSize: 13, color: 'var(--muted)', display: 'block', marginBottom: 6 }}>Modelo:</label>
            <select className="txt" value={model} onChange={e => setModel(e.target.value)}
              style={{ padding: '10px 12px', fontSize: 14 }}>
              {MODELS.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
            </select>
          </div>
          <div>
            <label style={{ fontSize: 13, color: 'var(--muted)', display: 'block', marginBottom: 6 }}>Tamanho:</label>
            <select className="txt" value={size} onChange={e => setSize(e.target.value)}
              style={{ padding: '10px 12px', fontSize: 14 }}>
              {SIZES.map(s => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
          {model === 'dall-e-3' && (
            <div>
              <label style={{ fontSize: 13, color: 'var(--muted)', display: 'block', marginBottom: 6 }}>Qualidade:</label>
              <select className="txt" value={quality} onChange={e => setQuality(e.target.value)}
                style={{ padding: '10px 12px', fontSize: 14 }}>
                {QUALITIES.map(q => <option key={q.value} value={q.value}>{q.label}</option>)}
              </select>
            </div>
          )}
        </div>

        {/* botão gerar */}
        <button
          onClick={generate}
          disabled={loading || !prompt.trim()}
          style={{
            background: loading || !prompt.trim() ? '#374151' : 'var(--blue)',
            color: '#fff', border: 'none', borderRadius: 12, padding: '16px 0',
            fontSize: 17, fontWeight: 700, cursor: loading || !prompt.trim() ? 'not-allowed' : 'pointer',
            opacity: loading || !prompt.trim() ? 0.6 : 1,
          }}
        >
          {loading ? <><Icon name="working" />{" Gerando…"}</> : <><Icon name="palette" />{" Gerar Imagem"}</>}
        </button>

        <div style={{ fontSize: 11, color: 'var(--muted)', textAlign: 'center', marginTop: -8 }}>
          Ctrl+Enter no campo de texto também gera • Requer OPENAI_API_KEY configurada
        </div>

        {/* erro */}
        {error && (
          <div style={{ background: 'var(--red-dim)', border: '1px solid #991b1b', borderRadius: 10,
            padding: 14, color: 'var(--t-red2)', fontSize: 13 }}>
            <Icon name="error" /> {error}
          </div>
        )}

        {/* resultado atual */}
        {result && (
          <div style={{ background: 'var(--card)', borderRadius: 12, padding: 16 }}>
            <img
              src={result.url}
              alt={prompt}
              style={{ width: '100%', borderRadius: 10, display: 'block', marginBottom: 12 }}
            />
            {result.revised_prompt && result.revised_prompt !== prompt && (
              <div style={{ fontSize: 11, color: 'var(--muted)', marginBottom: 12,
                background: 'var(--card2)', borderRadius: 8, padding: '8px 10px' }}>
                <strong>Prompt revisado pela IA:</strong> {result.revised_prompt}
              </div>
            )}
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                onClick={() => downloadImage(result.url, 0)}
                style={{ flex: 1, background: '#166534', color: '#fff', border: 'none',
                  borderRadius: 8, padding: '12px 0', fontSize: 14, fontWeight: 700, cursor: 'pointer' }}
              >
                <Icon name="download" /> Baixar
              </button>
              <button
                onClick={() => window.open(result.url, '_blank')}
                style={{ flex: 1, background: '#1d4ed8', color: '#fff', border: 'none',
                  borderRadius: 8, padding: '12px 0', fontSize: 14, fontWeight: 700, cursor: 'pointer' }}
              >
                <Icon name="link" /> Abrir
              </button>
            </div>
          </div>
        )}

        {/* histórico */}
        {history.length > 1 && (
          <div>
            <div style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 10, fontWeight: 600 }}>
              Geradas nesta sessão
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              {history.slice(1).map((h, i) => (
                <div key={i} style={{ background: 'var(--card)', borderRadius: 10, overflow: 'hidden', cursor: 'pointer' }}
                  onClick={() => setResult(h)}>
                  <img src={h.url} alt={h.prompt}
                    style={{ width: '100%', display: 'block', aspectRatio: '1', objectFit: 'cover' }} />
                  <div style={{ padding: '6px 8px', fontSize: 10, color: 'var(--muted)',
                    overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis' }}>
                    {h.prompt}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

      </div>
    </div>
  )
}
