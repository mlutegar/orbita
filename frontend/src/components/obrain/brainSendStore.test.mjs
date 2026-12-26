// Regras puras de "Enviar ao Brain" (P10.1.35). Rodar: node --test src/components/obrain/brainSendStore.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'

// brainSend.js importa 'react' (hook); as funções puras são copiadas por import dinâmico com um stub mínimo
const stub = { useSyncExternalStore: () => null }
globalThis.__reactStub = stub
const src = (await import('node:fs')).readFileSync(new URL('./brainSendStore.js', import.meta.url), 'utf8').replace("import { useSyncExternalStore } from 'react'", 'const { useSyncExternalStore } = globalThis.__reactStub')
const mod = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'))

test('mensagem: vínculo final conclui; parcial não conclui', () => {
  assert.match(mod.sentMessage({ linked: true, concluded: true, run: { code: 'P3' } }), /Concluído com relatório/)
  const p = mod.sentMessage({ linked: true, partial: true, run: { code: 'P3' } })
  assert.match(p, /PARCIAL/); assert.match(p, /não foi marcada como concluída/)
})
test('mensagem: sem vínculo é "Resultado recebido" e análise só com confirmação', () => {
  const m = mod.sentMessage({ linked: false, received: { tab_name: 'Aba X' } })
  assert.match(m, /Resultado recebido/); assert.match(m, /Aba X/); assert.match(m, /confirmar/)
})
test('mensagem: repetição em andamento não duplica', () => {
  assert.match(mod.sentMessage({ already_sent: true, in_progress: true }), /Nada foi duplicado/)
})
test('destino: execução, projeto sugerido e sem Brain', () => {
  assert.match(mod.targetText({ kind: 'run', project_name: 'P', code: 'P3', attempt: 2, state_label: 'Interrompido · recuperável' }), /tentativa 2.*Interrompido/)
  assert.match(mod.targetText({ kind: 'project', project_name: 'P', suggested: true }), /sugerido pela pasta/)
  assert.match(mod.targetText({ kind: 'none' }), /Sem Brain/)
})
test('abrir/fechar a janela guarda só a origem', () => {
  mod.openBrainSend({ tabKey: 'k', scope: 'selection', text: 'abc' })
  assert.deepEqual({ tab: mod.brainSendGet().tabKey, sc: mod.brainSendGet().scope }, { tab: 'k', sc: 'selection' })
  mod.openBrainSend({})            // sem aba: ignorado
  assert.equal(mod.brainSendGet().tabKey, 'k')
  mod.closeBrainSend(); assert.equal(mod.brainSendGet(), null)
})
