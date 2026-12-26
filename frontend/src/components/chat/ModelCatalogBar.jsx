import React, { useState } from 'react'
import Icon from '../Icon'
import { validateModelId, catalogCheckedLabel } from '../../utils/modelId'

/**
 * P10.1.30 — rodapé único do seletor de modelos (aba, Configurações): horário da última consulta,
 * "Atualizar modelos" e o campo "ID de modelo personalizado".
 * Props: catalog ({last_ok, source, error, installed_cli}), refreshing, onRefresh(), onUseCustom(id) -> Promise<void>,
 *        useLabel ('Usar nesta aba' | 'Definir como padrão'), busy.
 */
export default function ModelCatalogBar({ catalog, refreshing, onRefresh, onUseCustom, useLabel = 'Usar', busy }) {
  const [text, setText] = useState('')
  const [err, setErr] = useState('')
  const label = catalogCheckedLabel(catalog)

  async function submit(e) {
    e?.preventDefault?.()
    const v = validateModelId(text)
    if (!v.ok) { setErr(v.error); return }
    setErr('')
    await onUseCustom(v.id)
    setText('')
  }

  return (
    <div className="model-catalog-bar" data-testid="model-catalog-bar">
      <div className="model-catalog-line">
        <span className="model-catalog-when" data-testid="catalog-checked">{label}</span>
        <button type="button" className="model-catalog-refresh" data-testid="catalog-refresh"
                disabled={refreshing} onClick={onRefresh}>
          <Icon name="refresh" /> {refreshing ? 'Atualizando…' : 'Atualizar modelos'}
        </button>
      </div>
      {catalog?.error && (
        <div className="model-catalog-warn" role="status" data-testid="catalog-error">
          Não foi possível consultar o Claude Code agora; mostrando a última lista conhecida.
        </div>
      )}
      <form className="model-custom" onSubmit={submit} data-testid="model-custom-form">
        <label htmlFor="model-custom-id" className="model-custom-label">ID de modelo personalizado</label>
        <div className="model-custom-row">
          <input id="model-custom-id" data-testid="model-custom-input" className="txt" value={text}
                 autoComplete="off" autoCapitalize="off" spellCheck={false} maxLength={100}
                 placeholder="ex.: claude-opus-5-6" aria-invalid={!!err} aria-describedby="model-custom-err"
                 onChange={e => { setText(e.target.value); if (err) setErr('') }} />
          <button type="submit" data-testid="model-custom-use" disabled={busy || !text.trim()}>{useLabel}</button>
        </div>
        {err && <div id="model-custom-err" role="alert" className="model-custom-err" data-testid="model-custom-error">{err}</div>}
        <div className="model-custom-hint">Vai direto ao Claude Code. Se a versão instalada não o suportar, o Órbita avisa e indica atualizar em Diagnóstico → Motor Claude.</div>
      </form>
    </div>
  )
}
