import test from 'node:test'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { service } from '../index.js'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

function createLocal(invocation, run) {
  let dispose
  const ctx = { on: (_, cb) => { dispose = cb }, invocation }
  const Local = service(
    { TypertRemoteService: class { constructor(c) { this.ctx = c } }, Remote() {} },
    run,
  )
  return { ctx, instance: new Local(ctx), dispose: () => dispose() }
}

function loadClient(file, rpcCall) {
  let plugin, source
  const alerts = []
  const window = {
    __ModuleLoader__: { load: mod => { plugin = mod.factory() } },
    alert: msg => alerts.push(msg),
  }
  runInNewContext(readFileSync(file, 'utf8'), { window })
  plugin.apply({
    effect: fn => fn(),
    inputTriggers: { registerSource: x => { source = x } },
    connection: { rpc: { call: rpcCall } },
  })
  return { source, alerts }
}

const flush = () => new Promise(resolve => setImmediate(resolve))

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

test('AT-01: non-owner or null/undefined peer.principal never falls back to legacy principal', async () => {
  const calls = []
  const run = async action => { calls.push(action); return true }
  const { ctx, instance } = createLocal({ signal: new AbortController().signal }, run)

  for (const principal of [{ kind: 'guest' }, { kind: 'member' }, null, undefined]) {
    ctx.invocation = {
      peer: { principal },
      principal: { kind: 'owner' },
      signal: new AbortController().signal,
    }
    assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })
  }
  assert.equal(calls.length, 0)
})

test('AT-02: peer.principal precedence, legacy fallback, and one-time missing-principal warn', async () => {
  const mod = await import('../index.js')
  assert.equal(typeof mod.ownerOf, 'function')

  const calls = []
  const run = async action => { calls.push(action); return true }
  const { ctx, instance } = createLocal({}, run)

  ctx.invocation = {
    peer: { principal: { kind: 'owner' } },
    principal: { kind: 'guest' },
    signal: new AbortController().signal,
  }
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: true })

  ctx.invocation = {
    principal: { kind: 'owner' },
    signal: new AbortController().signal,
  }
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: true })

  ctx.invocation = {
    peer: { signal: new AbortController().signal },
    principal: { kind: 'owner' },
  }
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: true })
  assert.equal(calls.length, 3)

  const warns = []
  const origWarn = console.warn
  console.warn = (...args) => warns.push(args)
  try {
    ctx.invocation = { signal: new AbortController().signal }
    assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })
    ctx.invocation = { peer: { signal: new AbortController().signal } }
    assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })
    ctx.invocation = null
    assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })
  } finally {
    console.warn = origWarn
  }
  assert.equal(warns.length, 1)
  assert.equal(calls.length, 3)
})

test('AT-03: peer.signal compatibility, abort, missing signal, concurrency, dispose, and invalid action', async () => {
  const calls = []
  let releaseFirst
  const run = action => {
    calls.push(action)
    if (calls.length === 1) {
      return new Promise(resolve => { releaseFirst = () => resolve(true) })
    }
    return Promise.resolve(true)
  }
  const { ctx, instance, dispose } = createLocal({}, run)

  // Missing invocation signal and missing call signal
  ctx.invocation = { peer: { principal: { kind: 'owner' } } }
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })

  const peerAc = new AbortController()
  ctx.invocation = { peer: { principal: { kind: 'owner' }, signal: peerAc.signal } }
  assert.deepEqual(await instance.open('privacy'), { ok: false })

  // Invalid action object
  assert.deepEqual(await instance.open({ action: 'privacy', path: 'bad' }, new AbortController().signal), { ok: false })

  // Aborted call signal
  const abortedCall = new AbortController()
  abortedCall.abort()
  assert.deepEqual(await instance.open('privacy', abortedCall.signal), { ok: false })

  // Valid peer.signal + concurrency guard
  const first = instance.open('privacy', new AbortController().signal)
  assert.deepEqual(await instance.open('privacy-query', new AbortController().signal), { ok: false })
  releaseFirst()
  assert.deepEqual(await first, { ok: true })

  // Aborted peer.signal
  peerAc.abort()
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })

  // Disposed lifetime
  ctx.invocation = { peer: { principal: { kind: 'owner' }, signal: new AbortController().signal } }
  dispose()
  assert.deepEqual(await instance.open('privacy', new AbortController().signal), { ok: false })

  assert.deepEqual(calls, ['privacy'])

  // Coexisting invocation.signal (active) and invocation.peer.signal (pre-aborted and mid-run aborted)
  const dualCalls = []
  let combinedSignal
  let releaseMidRun
  const dual = createLocal({}, (action, sig) => {
    dualCalls.push(action)
    combinedSignal = sig
    return new Promise(resolve => { releaseMidRun = () => resolve(!sig.aborted) })
  })
  const activeInvAc = new AbortController()
  const preAbortedPeerAc = new AbortController()
  preAbortedPeerAc.abort()
  dual.ctx.invocation = {
    signal: activeInvAc.signal,
    peer: { principal: { kind: 'owner' }, signal: preAbortedPeerAc.signal },
  }
  assert.deepEqual(await dual.instance.open('privacy', new AbortController().signal), { ok: false })
  assert.equal(dualCalls.length, 0)

  const midRunPeerAc = new AbortController()
  dual.ctx.invocation = {
    signal: activeInvAc.signal,
    peer: { principal: { kind: 'owner' }, signal: midRunPeerAc.signal },
  }
  const midRun = dual.instance.open('privacy', new AbortController().signal)
  assert.equal(dualCalls.length, 1)
  assert.equal(combinedSignal.aborted, false)
  midRunPeerAc.abort()
  assert.equal(combinedSignal.aborted, true)
  releaseMidRun()
  assert.deepEqual(await midRun, { ok: false })
})

test('AT-04: client.js alerts once on inner/outer failure, malformed truthy values, and rejections', async () => {
  const cases = [
    () => Promise.resolve({ ok: true, value: { ok: false } }),
    () => Promise.resolve({ ok: false }),
    () => Promise.resolve({ ok: true, value: null }),
    () => Promise.resolve({ ok: 'false' }),
    () => Promise.resolve({ ok: 1, value: { ok: true } }),
    () => Promise.resolve({ ok: true, value: { ok: 'true' } }),
    () => Promise.reject(new Error('rpc failed')),
  ]
  for (const rpcImpl of cases) {
    const { source, alerts } = loadClient('client.js', rpcImpl)
    const picked = source.onPick({ candidate: { name: 'privacy' }, action: 'pick' })
    assert.equal(JSON.stringify(picked), '{"text":""}')
    await flush()
    assert.equal(alerts.length, 1)
  }
})

test('AT-05: client.js succeeds silently on legacy { ok: true } and DSH 0.3 { ok: true, value: { ok: true } }', async () => {
  for (const reply of [{ ok: true }, { ok: true, value: { ok: true } }]) {
    const calls = []
    const { source, alerts } = loadClient('client.js', async (...args) => {
      calls.push(args)
      return reply
    })
    for (const action of ['privacy', 'privacy-query']) {
      const picked = source.onPick({ candidate: { name: action }, action: 'pick' })
      assert.equal(JSON.stringify(picked), '{"text":""}')
    }
    await flush()
    assert.equal(alerts.length, 0)
    assert.equal(JSON.stringify(calls), JSON.stringify([
      ['/api', 'privacy/open', { args: { action: 'privacy' } }],
      ['/api', 'privacy/open', { args: { action: 'privacy-query' } }],
    ]))
  }
})

test('AT-06: client.js and client.cjs are byte-identical and package.json/npm pack satisfy DSH 0.3 contract', () => {
  const clientJs = readFileSync('client.js')
  const clientCjs = readFileSync('client.cjs')
  assert.equal(Buffer.compare(clientJs, clientCjs), 0)

  const pkg = JSON.parse(readFileSync('package.json', 'utf8'))
  assert.equal(pkg.version, '0.1.3')
  assert.equal(pkg.exports['./client'], './client.js')
  assert.equal(pkg.exports['./client.js'], './client.js')
  assert.ok(pkg.files.includes('client.js'))
  assert.ok(pkg.files.includes('client.cjs'))
  assert.equal(pkg.engines?.dsh, '>=0.2.2-rc.5 || >=0.3.0-rc.1')
  assert.ok(!pkg.engines.dsh.includes('<0.3.0'))

  const packOut = execFileSync('npm', ['pack', '--dry-run', '--json'], { encoding: 'utf8' })
  const [packInfo] = JSON.parse(packOut)
  const paths = packInfo.files.map(f => f.path)
  assert.ok(paths.includes('client.js'))
  assert.ok(paths.includes('client.cjs'))
})
