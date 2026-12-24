// node --test src/utils/sseSlots.test.mjs
import test from 'node:test'
import assert from 'node:assert/strict'
import { createSseSlots, mayStream, VISIBLE_LIMIT } from './sseSlots.js'

function world() {
  const nodes = new Set()
  let clock = 1000, timers = []
  const channel = () => {
    const c = { onmessage: null, postMessage: d => queue.push([c, JSON.parse(JSON.stringify(d))]) }
    nodes.add(c)
    return c
  }
  const queue = []
  const pump = () => { while (queue.length) { const [from, d] = queue.shift(); nodes.forEach(n => { if (n !== from) n.onmessage?.({ data: d }) }) } }
  const run = () => { for (let i = 0; i < 20; i++) { pump(); const t = timers; timers = []; t.forEach(x => !x.off && x.fn()); if (!queue.length && !timers.length) break } }
  const open = (id, visible = true) => {
    const w = { id, live: false, c: channel(), max: 0 }
    w.s = createSseSlots({ id, channel: w.c, visible, now: () => ++clock, onChange: v => { w.live = v },
      setTimer: fn => { const t = { fn }; timers.push(t); return t }, clearTimer: t => { if (t) t.off = true } })
    w.s.start()
    return w
  }
  return { open, run, kill: w => nodes.delete(w.c) }
}

test('12 abas do navegador (só a última visível): nunca mais que o limite ao vivo, e a visível está ao vivo', () => {
  const w = world(), all = []
  for (let i = 0; i < 12; i++) {
    all.at(-1)?.s.setVisible(false)
    all.push(w.open('j' + i)); w.run()
    assert.ok(all.filter(x => x.live).length <= VISIBLE_LIMIT, 'n=' + (i + 1))
    assert.equal(all.at(-1).live, true)
  }
  all.at(-1).s.setVisible(false); all[0].s.setVisible(true); w.run()
  assert.equal(all[0].live, true)                       // voltar para uma pausada religa
  assert.ok(all.filter(x => x.live).length <= VISIBLE_LIMIT)
})

test('até 3 abas: todas ao vivo, como antes', () => {
  const w = world(), all = []
  for (let i = 0; i < 3; i++) { all.at(-1)?.s.setVisible(false); all.push(w.open('j' + i)); w.run() }
  assert.deepEqual(all.map(x => x.live), [true, true, true])
})

test('6 janelas visíveis lado a lado: a clicada fica ao vivo', () => {
  const w = world(), all = []
  for (let i = 0; i < 6; i++) { all.push(w.open('j' + i)); w.run() }
  const paused = all.find(x => !x.live)
  paused.s.touch(); w.run()
  assert.equal(paused.live, true)
  assert.equal(all.filter(x => x.live).length, VISIBLE_LIMIT)
})

test('janela que fecha ou morre devolve a vaga', () => {
  const w = world(), all = []
  for (let i = 0; i < 5; i++) { all.push(w.open('j' + i)); w.run() }
  const paused = all.find(x => !x.live)
  const dead = all.find(x => x.live)
  w.kill(dead); dead.live = false                      // travou sem avisar
  paused.s.touch(); w.run()
  assert.equal(paused.live, true)
  const other = all.find(x => x.live && x !== paused)
  other.s.leave(); w.run()
  assert.equal(other.live, false)
})

test('sem BroadcastChannel: liga direto', () => {
  let live = false
  createSseSlots({ id: 'a', channel: null, visible: true, onChange: v => { live = v } }).start()
  assert.equal(live, true)
  assert.equal(mayStream({ id: 'a', visible: false, since: 0 }, []), true)
})
