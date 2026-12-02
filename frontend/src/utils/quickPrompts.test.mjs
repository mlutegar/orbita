// Rode com:  node src/utils/quickPrompts.test.mjs
import assert from 'node:assert/strict'
import { visibleCards, samePath, parseImport, exportJson, filterCards, newCard } from './quickPrompts.js'

let n = 0
function t(name, fn) { fn(); n++; console.log('ok:', name) }

const cards = [
  newCard({ id: 'a', name: 'Todos', text: 'x' }),
  newCard({ id: 'b', name: 'Desligado', enabled: false }),
  newCard({ id: 'c', name: 'So PC', devices: 'desktop' }),
  newCard({ id: 'd', name: 'So celular', devices: 'mobile' }),
  newCard({ id: 'e', name: 'Projeto', scope: 'projects', projects: ['C:/proj/Alfa/'] }),
]

t('samePath ignora barras, caixa e barra final', () => {
  assert.ok(samePath('C:\\proj\\alfa', 'c:/PROJ/alfa/'))
  assert.ok(!samePath('C:/proj/alfa', 'C:/proj/beta'))
})
t('celular: esconde desativado, só-PC e projeto que não é o atual', () => {
  assert.deepEqual(visibleCards(cards, { isMobile: true, path: 'C:/proj/beta' }).map(c => c.id), ['a', 'd'])
})
t('PC no projeto certo: mostra só-PC e o card do projeto', () => {
  assert.deepEqual(visibleCards(cards, { isMobile: false, path: 'c:/proj/alfa' }).map(c => c.id), ['a', 'c', 'e'])
})
t('exportar e importar fazem ida e volta, com ids novos se colidirem', () => {
  const out = parseImport(exportJson(cards), cards)
  assert.equal(out.length, cards.length)
  assert.ok(out.every(c => !cards.some(x => x.id === c.id)))
  assert.equal(out[4].projects[0], 'C:/proj/Alfa/')
})
t('importar JSON inválido ou vazio dá erro claro', () => {
  assert.throws(() => parseImport('{nao e json'), /JSON/)
  assert.throws(() => parseImport({ cards: [] }), /Nenhum/)
})
t('busca filtra por nome e por texto', () => {
  const l = [newCard({ name: 'Deploy', text: 'suba no vps' }), newCard({ name: 'Git', text: 'faca commit' })]
  assert.deepEqual(filterCards(l, 'commit').map(c => c.name), ['Git'])
  assert.deepEqual(filterCards(l, 'DEPL').map(c => c.name), ['Deploy'])
  assert.equal(filterCards(l, '').length, 2)
})
console.log(`\n${n} TESTES PASSARAM [OK]`)
