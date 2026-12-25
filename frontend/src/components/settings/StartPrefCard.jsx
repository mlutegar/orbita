import React from 'react'
import { Card, Row, Select } from './ui'
import useStartPref from '../../hooks/useStartPref'
import { START_PREFS, START_PREF_LABEL } from '../../utils/startScreen'

/** P10.1.25 — Configurações > Geral > "Ao abrir o Órbita". */
export default function StartPrefCard() {
  const [pref, setPref] = useStartPref()
  return (
    <Card icon="layers" title="Ao abrir o Órbita" desc="Qual tela aparece ao abrir. Links diretos (aba, arquivo, pareamento) sempre abrem no destino." testId="start-pref-card">
      <Row label="Tela inicial" stack>
        <Select testId="start-pref" label="Ao abrir o Órbita" value={pref} onChange={setPref}
          options={START_PREFS.map(v => ({ value: v, label: START_PREF_LABEL[v] }))} />
      </Row>
    </Card>
  )
}
