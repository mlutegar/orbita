import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatElapsed, mergeBgTask, finishedSince, runningTasks, doneKind, mergeDone, bgTooltip,
  finishNotice, loadCloseOrig, saveCloseOrig, closeOrigWarnings,
} from './bgTasks.js'

test('formatElapsed', () => {
  assert.equal(formatElapsed(5.9), '5s')
  assert.equal(formatElapsed(65), '1min 5s')
  assert.equal(formatElapsed(3725), '1h 2min')
  assert.equal(formatElapsed(-3), '0s')
})

test('mergeBgTask: início, saída parcial/atualização e fim', () => {
  let list = mergeBgTask([], { id: 'a', status: 'running' })
  list = mergeBgTask(list, { id: 'b', status: 'running' })
  list = mergeBgTask(list, { id: 'a', status: 'completed', exit_code: 0 })
  assert.equal(list.length, 2)
  assert.equal(list[0].status, 'completed')
  assert.equal(list[0].exit_code, 0)
})

test('finishedSince detecta término (e parada)', () => {
  const prev = { a: 'running', b: 'running', c: 'completed' }
  const now = [{ id: 'a', status: 'completed' }, { id: 'b', status: 'running' }, { id: 'c', status: 'completed' }, { id: 'd', status: 'stopped' }]
  assert.deepEqual(finishedSince(prev, now).map(t => t.id), ['a'])
})

// ── P39 ──────────────────────────────────────────────────────────────────────
const mkStore = () => { const m = {}; return { getItem: k => (k in m ? m[k] : null), setItem: (k, v) => { m[k] = String(v) } } }

test('indicador: só conta tarefas rodando e o tooltip lista há quanto tempo', () => {
  const tasks = [
    { id: 'a', status: 'running', command: 'pytest -q', started: 1000 },
    { id: 'b', status: 'completed', command: 'ls', started: 900 },
    { id: 'c', status: 'running', description: 'npm run dev', started: 940 },
  ]
  assert.equal(runningTasks(tasks).length, 2)
  const tip = bgTooltip(tasks, 1065 * 1000)
  assert.match(tip, /^2 tarefas em segundo plano/)
  assert.match(tip, /• pytest -q · 1min 5s/)
  assert.match(tip, /• npm run dev · 2min 5s/)
  assert.equal(bgTooltip([{ id: 'x', status: 'completed' }], 0), '')
})

test('ponto de aviso: verde com código 0, vermelho se falhou; vermelho não é apagado por verde', () => {
  assert.equal(doneKind({ status: 'completed', exit_code: 0 }), 'ok')
  assert.equal(doneKind({ status: 'completed', exit_code: null }), 'ok')
  assert.equal(doneKind({ status: 'completed', exit_code: 1 }), 'fail')
  assert.equal(doneKind({ status: 'failed' }), 'fail')
  assert.equal(mergeDone(null, 'ok'), 'ok')
  assert.equal(mergeDone('ok', 'fail'), 'fail')
  assert.equal(mergeDone('fail', 'ok'), 'fail')
})

test('notificação ao terminar: nome da aba, comando resumido e resultado', () => {
  const ok = finishNotice('Meu app', { status: 'completed', exit_code: 0, command: 'pytest -q' })
  assert.equal(ok.title, 'Concluída · Meu app')
  assert.equal(ok.body, 'pytest -q — concluída (código 0)')
  const bad = finishNotice('Meu app', { status: 'failed', exit_code: 2, command: 'x'.repeat(200) })
  assert.match(bad.title, /^Falhou · Meu app$/)
  assert.ok(bad.body.length < 120 && bad.body.includes('…') && bad.body.includes('código 2'))
})

test('duplicar: escolha de fechar a original é por aparelho e começa desligada', () => {
  const st = mkStore()
  assert.equal(loadCloseOrig(st), false)
  saveCloseOrig(st, true)
  assert.equal(loadCloseOrig(st), true)
  saveCloseOrig(st, false)
  assert.equal(loadCloseOrig(st), false)
  assert.equal(loadCloseOrig({ getItem() { throw new Error('x') } }), false)
})

test('duplicar: aba ocupada ou com tarefa em segundo plano pede confirmação', () => {
  assert.deepEqual(closeOrigWarnings({ busy: false, bgTasks: [] }), [])
  assert.deepEqual(closeOrigWarnings({ busy: false, bgTasks: [{ id: 'a', status: 'completed' }] }), [])
  assert.equal(closeOrigWarnings({ busy: true }).length, 1)
  const both = closeOrigWarnings({ busy: true, bgTasks: [{ id: 'a', status: 'running' }, { id: 'b', status: 'running' }] })
  assert.equal(both.length, 2)
  assert.match(both[1], /2 tarefas/)
})

import { shortCommand, toastText, splitToasts, bgCounts } from './bgTasks.js'

test('P40: shortCommand nunca devolve heredoc/várias linhas', () => {
  const heredoc = { command: "cat > /tmp/x.py <<'EOF' import os print(1) EOF", description: 'Check public DNS for the new subdomain' }
  assert.equal(shortCommand(heredoc, 40), 'Check public DNS for the new subdomain')
  assert.equal(shortCommand({ command: 'cat > /tmp/x.py <<EOF\nline2\nEOF' }, 40), 'cat > /tmp/x.py')
  assert.equal(shortCommand({ command: 'a\nb\nc' }, 40), 'a')
  assert.ok(shortCommand({ command: 'x'.repeat(100) }, 40).length <= 40)
  assert.equal(shortCommand({ command: 'pytest -q' }, 40), 'pytest -q')
})
test('P40: toastText e pilha', () => {
  assert.equal(toastText({ command: 'pytest -q', status: 'completed', exit_code: 0 }), 'Concluída · pytest -q · código 0')
  assert.ok(toastText({ command: 'make', status: 'failed', exit_code: 2 }).startsWith('Falhou · make'))
  assert.deepEqual(splitToasts([1, 2, 3, 4, 5]), { visible: [1, 2, 3], extra: 2 })
  assert.equal(bgCounts([{ status: 'running' }, { status: 'running' }, { status: 'completed' }]), '2 rodando · 1 concluída')
})
