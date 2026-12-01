// Rode com:  node src/utils/hiddenFolders.test.mjs
import assert from 'node:assert'
import { isHiddenFolder as h } from './hiddenFolders.js'
for (const n of ['.aws', '.cache', '.android', '.ssh', 'AppData', 'node_modules', 'Library'])
  assert.equal(h({ name: n, path: '/home/u/' + n }), true, n)
for (const n of ['meu-projeto', 'Documentos', 'libraryx'])
  assert.equal(h({ name: n, path: '/home/u/' + n }), false, n)
assert.equal(h({ name: '.aws', path: '/x/.aws', recent: true }), false)
console.log('ok: hiddenFolders')
