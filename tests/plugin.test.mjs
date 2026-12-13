import test from 'node:test'
import assert from 'node:assert/strict'
import { service } from '../index.js'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

test('only owner gets one isolated local action, never arbitrary arguments', async () => {
  const calls = []
  let dispose
  const ctx = { on: (_, cb) => { dispose = cb }, invocation: {
    principal: {kind:'guest'}, signal: new AbortController().signal,
  }}
  const Local = service({ TypertRemoteService:class { constructor(c){ this.ctx=c } }, Remote(){} },
    async action => { calls.push(action); return true })
  const instance = new Local(ctx)
  const open = action => instance.open(action,new AbortController().signal)
  assert.equal((await open('privacy')).ok,false)
  ctx.invocation.principal.kind = 'owner'
  assert.equal((await open({action:'privacy',path:'bad'})).ok,false)
  const first = open('privacy')
  assert.equal((await open('privacy-query')).ok,false)
  assert.equal((await first).ok,true)
  dispose()
  assert.equal((await open('privacy')).ok,false)
  assert.deepEqual(calls,['privacy'])
})

test('@Privacy pick bypasses chat and attachments', async () => {
  let plugin, source
  const calls=[]
  const window = {__ModuleLoader__:{load: mod => {plugin=mod.factory()}}}
  runInNewContext(readFileSync('client.cjs','utf8'),{window})
  plugin.apply({effect: fn=>fn(),inputTriggers:{registerSource:x=>{source=x}},
    connection:{rpc:{call:async (...args)=>{calls.push(args);return {ok:true}}}}})
  const items=await source.candidates(null,{query:'Privacy',signal:{aborted:false}})
  assert.equal(items.length,2)
  for (const candidate of items) {
    assert.equal(source.onPick({candidate,action:'pick'}).text,'')
  }
  assert.equal(JSON.stringify(calls),JSON.stringify(['privacy','privacy-query'].map(action=>['/api','privacy/open',{args:{action}}])))
})

test('env whitelist allows SSL_CERT_FILE and never leaks DS_PRIVACY_API_KEY', () => {
  const src = readFileSync('index.js', 'utf8')
  const filters = [...src.matchAll(/\.filter\(\(\[key\]\)\s*=>\s*\/([^/]+)\/i\.test\(key\)\)/g)]
    .map(([, pattern]) => new RegExp(pattern, 'i'))
  assert.equal(filters.length, 2)
  const [desktop, route] = filters
  for (const filter of filters) {
    assert.ok(filter.test('SSL_CERT_FILE'))
    assert.ok(!filter.test('DS_PRIVACY_API_KEY'))
    assert.ok(!filter.test('DEEPSEEK_API_KEY'))
  }
  assert.ok(desktop.test('DS_PRIVACY_CRM'))
  assert.ok(!desktop.test('DS_PRIVACY_UPSTREAM'))
  assert.ok(route.test('DS_PRIVACY_UPSTREAM'))
  assert.ok(!route.test('DS_PRIVACY_CRM'))
})
