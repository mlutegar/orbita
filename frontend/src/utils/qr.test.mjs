// Rode com:  node src/utils/qr.test.mjs
// Garante que o QR é gerado sem nenhuma chamada de rede.
import assert from 'node:assert'
globalThis.fetch = () => { throw new Error('rede proibida') }
const { qrPath } = await import('./qr.js')
const { size, path } = qrPath('http://100.101.102.103:8765/?t=abc')
assert.ok(size > 21 && path.startsWith('M'))
console.log('ok: qr gerado localmente, size =', size)
