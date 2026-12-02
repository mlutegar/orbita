import test from 'node:test'
import assert from 'node:assert/strict'
import { kindOf, extOf, humanSize, relativeTo, cleanRel, joinRel, parseCsv, langFor, baseName, dirName } from './fileKinds.js'

test('kindOf cobre os tipos do P45', () => {
  const t = { 'a.png': 'image', 'A.JPG': 'image', 'x.svg': 'image', 'a.gif': 'image', 'a.webp': 'image', 'r.md': 'markdown',
    'r.pdf': 'pdf', 'd.csv': 'csv', 'p.html': 'html', 'a.py': 'code', 'a.json': 'code', 'a.yml': 'code', 'a.css': 'code',
    'a.txt': 'text', 'a.log': 'text', 'a.mp4': 'video', 'a.webm': 'video', 'a.mp3': 'audio', 'a.wav': 'audio',
    'a.docx': 'office', 'a.xlsx': 'office', 'a.zip': 'archive', 'a.xyz': 'other', Dockerfile: 'code' }
  for (const [n, k] of Object.entries(t)) assert.equal(kindOf(n), k, n)
})

test('caminhos', () => {
  assert.equal(extOf('a/b/c.TXT'), 'txt'); assert.equal(baseName('C:\\x\\y.png'), 'y.png'); assert.equal(dirName('a/b/c.md'), 'a/b')
  assert.equal(relativeTo('C:\\proj\\alfa', 'c:/proj/alfa/src/a.py'), 'src/a.py')
  assert.equal(relativeTo('C:/proj/alfa', 'C:/proj/alfa-outro/a.py'), null)
  assert.equal(cleanRel('./a/b.png'), 'a/b.png'); assert.equal(cleanRel('../x'), null); assert.equal(cleanRel('/etc/x'), null)
  assert.equal(cleanRel('C:/x'), null)
  assert.equal(joinRel('docs', '../img/a.png'), 'img/a.png'); assert.equal(joinRel('', '../a'), null)
})

test('tamanho legível e csv', () => {
  assert.equal(humanSize(512), '512 B'); assert.equal(humanSize(2048), '2.0 KB'); assert.equal(humanSize(5 * 1024 * 1024), '5.0 MB')
  assert.deepEqual(parseCsv('a,b\n"x,1","y""z"\n3,4\n'), [['a', 'b'], ['x,1', 'y"z'], ['3', '4']])
  assert.deepEqual(parseCsv('a;b\r\n1;2'), [['a', 'b'], ['1', '2']])
  assert.equal(langFor('x.py'), 'python')
})
