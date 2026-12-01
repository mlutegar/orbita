// Rode com:  node src/utils/tabName.test.mjs
import assert from 'node:assert'
import { duplicateName, modalLayout, pickInitialModel, buildOpenBody, NAME_MAX, FALLBACK_MODEL_ID, baseName } from './tabName.js'

// duplicar: "<nome> (cópia)" e respeita o limite
assert.equal(duplicateName('API'), 'API (cópia)')
assert.equal(duplicateName('  API  '), 'API (cópia)')
assert.ok(duplicateName('x'.repeat(200)).length <= NAME_MAX)
assert.ok(duplicateName('x'.repeat(200)).endsWith(' (cópia)'))
assert.equal(duplicateName(''), '')

// viewport mobile => bottom sheet; PC => dialog
assert.equal(modalLayout(390), 'sheet')
assert.equal(modalLayout(899), 'sheet')
assert.equal(modalLayout(900), 'dialog')
assert.equal(modalLayout(1440), 'dialog')

// modelo inicial
const list = [{ id: 'claude-opus-5-5' }, { id: 'claude-sonnet-5-5' }, { id: 'claude-haiku-5-5' }]
assert.equal(pickInitialModel('claude-opus-5-5', 'claude-haiku-5-5', list), 'claude-opus-5-5')      // aba original manda
assert.equal(pickInitialModel(null, 'claude-haiku-5-5', list), 'claude-haiku-5-5')                  // aba nova: padrão
assert.equal(pickInitialModel('claude-velho', 'claude-haiku-5-5', list), 'claude-haiku-5-5')        // original retirado
assert.equal(pickInitialModel('x', 'y', list), FALLBACK_MODEL_ID)                                   // tudo retirado
assert.equal(pickInitialModel(null, null, []), FALLBACK_MODEL_ID)

// corpo do /api/open
assert.deepEqual(buildOpenBody({ path: '/p/api', name: 'api', folderName: 'api', model: 'm1', defaultModel: 'm1' }), { path: '/p/api' })
assert.deepEqual(
  buildOpenBody({ path: '/p/api', name: 'API (cópia)', folderName: 'api', model: 'm2', defaultModel: 'm1', groupId: 'g1', tag: 'testando' }),
  { path: '/p/api', label: 'API (cópia)', model: 'm2', group_id: 'g1', tag: 'testando' })
assert.equal(buildOpenBody({ path: '/p', name: 'x', folderName: 'p', remember: true }).remember, true)
assert.equal(baseName('C:\\proj\\api\\'), 'api')
console.log('ok: tabName')
