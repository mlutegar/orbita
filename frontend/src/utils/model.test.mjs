// Testes puros da lógica de modelo (sem React, sem rede).
// Rode com:  node src/utils/model.test.mjs
import assert from 'node:assert'
import { normModel, modelNameFor, deriveModelHeader, modelRowInfo, prettyModelId } from './model.js'

const LIST = [
  { id: 'claude-haiku-4-5', name: 'Claude Haiku 4.5', input_mtok: 1, output_mtok: 5 },
  { id: 'claude-opus-4-8',  name: 'Claude Opus 4.8' },
  { id: 'claude-sonnet-5',  name: 'Claude Sonnet 5' },
]
let n = 0
const t = (name, fn) => { fn(); n++; console.log('ok:', name) }

t('normModel remove data/região/versão', () => {
  assert.equal(normModel('claude-sonnet-4-5-20250929'), 'claude-sonnet-4-5')
  assert.equal(normModel('us.anthropic.claude-sonnet-4-5-20250929-v1:0'), 'claude-sonnet-4-5')
  assert.equal(normModel('claude-sonnet-4-5'), 'claude-sonnet-4-5')
})

t('modelNameFor casa por normalização', () => {
  assert.equal(modelNameFor('claude-haiku-4-5-20250101', LIST), 'Claude Haiku 4.5')
  assert.equal(modelNameFor('claude-desconhecido', LIST), 'Desconhecido')
})

t('manual com modelo igual -> sem divergência', () => {
  const tab = { model: 'claude-haiku-4-5', actualModel: 'claude-haiku-4-5', actualModelConfirmed: true }
  const r = deriveModelHeader(tab, 'claude-sonnet-5', 'claude', LIST)
  assert.equal(r.modelMismatch, false)
  assert.equal(r.isAutoModel, false)
  assert.equal(r.currentModelName, 'Haiku 4.5')
})

t('manual com divergência confirmada -> mismatch', () => {
  const tab = { model: 'claude-sonnet-5', actualModel: 'claude-opus-4-8', actualModelConfirmed: true }
  const r = deriveModelHeader(tab, 'claude-sonnet-5', 'claude', LIST)
  assert.equal(r.modelMismatch, true)
})

t('divergência só por data NÃO conta (normaliza)', () => {
  const tab = { model: 'claude-haiku-4-5', actualModel: 'claude-haiku-4-5-20250101', actualModelConfirmed: true }
  const r = deriveModelHeader(tab, 'claude-sonnet-5', 'claude', LIST)
  assert.equal(r.modelMismatch, false)
})

t('não confirmado -> nunca mostra divergência', () => {
  const tab = { model: 'claude-sonnet-5', actualModel: 'claude-opus-4-8', actualModelConfirmed: false }
  const r = deriveModelHeader(tab, 'claude-sonnet-5', 'claude', LIST)
  assert.equal(r.modelMismatch, false)
})

t('modo Auto -> "Auto · <real>"', () => {
  const tab = { actualModel: 'claude-opus-4-8', actualModelConfirmed: true }  // sem model próprio
  const r = deriveModelHeader(tab, 'claude-sonnet-5', 'claude', LIST)
  assert.equal(r.isAutoModel, true)
  assert.equal(r.currentModelName, 'Auto · Opus 4.8')
})

t('modelRowInfo separa descrição, contexto e preço', () => {
  const r = modelRowInfo({ description: 'Equilíbrio velocidade/inteligência • 1M ctx • $2/10 MTok' })
  assert.strictEqual(r.desc, 'Equilíbrio velocidade/inteligência')
  assert.strictEqual(r.ctx, '1M ctx')
  assert.strictEqual(r.price, '$2/10 /MTok')
  assert.deepStrictEqual(modelRowInfo({ description: 'Legado', input_mtok: 5, output_mtok: 25, context: '1M' }),
    { desc: 'Legado', ctx: '1M ctx', price: '$5/25 /MTok' })
  assert.deepStrictEqual(modelRowInfo({}), { desc: '', ctx: '', price: '' })
})

console.log(`\n${n} TESTES PASSARAM [OK]`)

t('nome do modelo sem lista usa ponto na versão (P44: "Sonnet 5.5", não "Sonnet 5 5")', () => {
  assert.equal(prettyModelId('claude-sonnet-5-5'), 'Sonnet 5.5')
  assert.equal(prettyModelId('claude-opus-4-8'), 'Opus 4.8')
  assert.equal(prettyModelId('claude-haiku-4-5-20251001'), 'Haiku 4.5')
  assert.equal(prettyModelId('claude-sonnet-5'), 'Sonnet 5')
  assert.equal(prettyModelId('claude-3-5-sonnet-20241022'), 'Sonnet 3.5')
  assert.equal(prettyModelId('us.anthropic.claude-opus-4-6-v1:0'), 'Opus 4.6')
  assert.equal(modelNameFor('claude-sonnet-5-5', []), 'Sonnet 5.5')
})
