import assert from 'node:assert/strict'
import { headerLevel } from './headerLevel.js'

assert.equal(headerLevel(0), 0)        // ainda não medido
assert.equal(headerLevel(1050), 0)     // 1280 com sidebar
assert.equal(headerLevel(794), 1)      // 1024 com sidebar
assert.equal(headerLevel(768), 1)
assert.equal(headerLevel(600), 1)
assert.equal(headerLevel(559), 2)
assert.equal(headerLevel(390), 2)
console.log('headerLevel ok')
