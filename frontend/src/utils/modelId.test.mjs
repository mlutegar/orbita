import test from 'node:test'
import assert from 'node:assert/strict'
import { validateModelId, catalogCheckedLabel } from './modelId.js'

test('IDs válidos', () => {
  for (const id of ['claude-opus-5-6', 'opus', 'claude-opus-4-8[1m]', 'claude-haiku-4-5@20251001', 'us.anthropic.claude-opus-4-5-20251101-v1:0'])
    assert.deepEqual(validateModelId(`  ${id} `), { ok: true, id, error: '' })
})
test('injeção e formato inválido', () => {
  for (const bad of ['', '  ', 'a b', 'x; calc', '$(id)', '`id`', 'a|b', 'a&&b', '-p', '--model', 'a\nb', 'a>b', '"x"', "'x'", 'a\\b', 'a/b', 'x'.repeat(101), null, 5, undefined])
    assert.equal(validateModelId(bad).ok, false, String(bad))
})
test('rótulo de última consulta', () => {
  const now = new Date('2026-12-25T15:00:00').getTime()
  assert.match(catalogCheckedLabel({ last_ok: now / 1000 - 60 }, now), /^Atualizado hoje às \d\d:\d\d$/)
  assert.match(catalogCheckedLabel({ last_ok: now / 1000 - 86400 }, now), /^Atualizado ontem/)
  assert.equal(catalogCheckedLabel({ last_ok: now / 1000 - 5 * 86400 }, now), 'Atualizado há 5 dias')
  assert.equal(catalogCheckedLabel({ source: 'none' }, now), 'Ainda não consultado')
})
