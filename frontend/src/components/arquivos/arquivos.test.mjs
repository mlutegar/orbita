// P10.1.42 — modo Arquivos: modo derivado da tela, volta às Abas, "retomar", blocos da barra e caminho completo.
import test from 'node:test'
import assert from 'node:assert/strict'
import { modeOfScreen, abasTarget, resolveStartScreen, writeLastMode, readLastMode } from '../../utils/startScreen.js'
import { MODE_BLOCKS, sharedBlocks, nextUiMode } from '../../utils/sidebarModes.js'
import { absPath } from './arqFormat.js'

test('modo "arquivos": tela própria, Configurações mantém o modo, Abas não volta para Arquivos', () => {
  assert.equal(modeOfScreen('arquivos'), 'arquivos')
  assert.equal(modeOfScreen('files'), 'abas')                 // aba "Arquivos · projeto" (P45) continua no modo Abas
  assert.equal(nextUiMode('arquivos', 'arquivos', 'settings', modeOfScreen), 'arquivos')
  assert.equal(abasTarget({ lastAbasScreen: 'arquivos', tabs: {} }), 'picker')
})
test('"retomar onde parei" volta ao modo Arquivos', () => {
  const m = new Map(), storage = { getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v) }
  assert.ok(writeLastMode(storage, 1, 'arquivos'))
  assert.equal(resolveStartScreen({ pref: 'resume', lastMode: readLastMode(storage, 1) }), 'arquivos')
})
test('barra do modo Arquivos tem blocos exclusivos', () => {
  assert.ok(MODE_BLOCKS.arquivos.length)
  assert.deepEqual(sharedBlocks(), [])
})
test('caminho completo usa o separador da raiz', () => {
  assert.equal(absPath({ path: 'C:\\p\\app' }, 'a/b.png'), 'C:\\p\\app\\a\\b.png')
  assert.equal(absPath({ path: '/home/u/app/' }, 'a/b.png'), '/home/u/app/a/b.png')
})
