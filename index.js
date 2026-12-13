import { spawn } from 'node:child_process'
import { randomBytes, randomUUID } from 'node:crypto'
import { existsSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, isAbsolute, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

export const inject = ['llm']
export const name = 'ds-privacy'
const script = fileURLToPath(new URL('./desktop.py', import.meta.url))

function launch(action, signal) {
  const command = process.env.DS_PRIVACY_PYTHON
  if (!command || !isAbsolute(command) || !existsSync(command)) throw Error('需要本地 Python 解释器')
  const env = Object.fromEntries(Object.entries(process.env)
    .filter(([key]) => /^(systemroot|windir|temp|tmp|home|userprofile|lang|ds_privacy_crm|ssl_cert_file)$/i.test(key)))
  return new Promise((resolve) => {
    const child = spawn(command, ['-I', '-B', script, action, randomUUID()], {
      signal, stdio: 'ignore', windowsHide: true, shell: false, env,
    })
    child.once('error', () => resolve(false))
    child.once('exit', code => resolve(code === 0))
  })
}

let warnedMissingPrincipal = false

export function ownerOf(invocation) {
  if (invocation?.peer && typeof invocation.peer === 'object' && 'principal' in invocation.peer) {
    return invocation.peer.principal
  }
  if (invocation && typeof invocation === 'object' && 'principal' in invocation) {
    return invocation.principal
  }
  if (!warnedMissingPrincipal) {
    warnedMissingPrincipal = true
    console.warn('ds-privacy: invocation missing peer.principal and principal')
  }
  return undefined
}

export function service({ TypertRemoteService, Remote }, run = launch) {
  const initializers = []
  class LocalPrivacy extends TypertRemoteService {
    constructor(ctx) {
      super(ctx, 'localPrivacy', { namespace: 'privacy' })
      for (const init of initializers) init.call(this)
      this.lifetime = new AbortController()
      ctx.on('dispose', () => this.lifetime.abort())
    }
    async open(action, signal) {
      const invocation = this.ctx.invocation
      const peerSignals = [invocation?.signal, invocation?.peer?.signal].filter(Boolean)
      if (ownerOf(invocation)?.kind !== 'owner' || !peerSignals.length || !signal || this.busy
          || !['privacy','privacy-query'].includes(action)) return { ok: false }
      const abort = AbortSignal.any([signal, ...peerSignals, this.lifetime.signal])
      if (abort.aborted) return { ok: false }
      this.busy = true
      try {
        return { ok: await run(action, abort) }
      } catch {
        return { ok: false }
      } finally {
        this.busy = false
      }
    }
  }
  Remote(LocalPrivacy.prototype.open, {
    kind: 'method', name: 'open', static: false, private: false,
    addInitializer: init => initializers.push(init),
  })
  return LocalPrivacy
}

export async function startRoute(ctx, sdk, env = process.env) {
  const command = env.DS_PRIVACY_PYTHON
  if (!command || !isAbsolute(command)) throw Error('需要 DS_PRIVACY_PYTHON 绝对路径')
  const childEnv = Object.fromEntries(Object.entries(env)
    .filter(([key]) => /^(systemroot|windir|temp|tmp|home|userprofile|lang|ds_privacy_upstream|ssl_cert_file)$/i.test(key)))
  const localToken = randomBytes(24).toString('hex')
  const child = spawn(command, ['-I','-B',fileURLToPath(new URL('./route.py',import.meta.url))], {
    stdio: ['pipe','pipe','ignore'], windowsHide: true, shell: false, env: childEnv,
  })
  const stop = () => child.stdin.end()
  ctx.on('dispose', stop)
  ctx.on('session/disposed', session => {
    if (session?.id && child.stdin.writable && !/[\r\n]/.test(session.id)) {
      child.stdin.write(String(session.id) + '\n')
    }
  })
  child.stdin.on('error', () => child.kill())
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(fail, 15000)
    function fail() {
      clearTimeout(timer)
      child.kill()
      reject(Error('本地脱敏服务未启动，受保护模型不可用'))
    }
    child.once('error', fail)
    child.once('exit', fail)
    let output = ''
    child.stdout.on('data', data => {
      output += data
      if (output.length > 8) return fail()
      if (!output.includes('\n')) return
      const port = Number(output)
      if (!Number.isInteger(port) || port <= 0 || port > 65535) return fail()
      child.off('exit', fail)
      clearTimeout(timer)
      resolve(port)
    })
    child.stdin.write(localToken + '\n')
  })
  // A completed headless command must be able to exit. EOF stops the child.
  child.unref()
  child.stdin.unref()
  child.stdout.unref()
  const options = sdk.resolveAdapterOptions({ baseURL: 'http://127.0.0.1:' + port })
  const route = 'privacy-deepseek'
  sdk.registerDeepSeekProvider(ctx, route, {
    providerName: 'Privacy · DeepSeek（文本脱敏）',
    options: () => options,
    resolveAuth: async () => {
      if (child.exitCode !== null || child.signalCode !== null || child.stdin.destroyed || !env.DS_PRIVACY_API_KEY) {
        throw Error('受保护路由不可用，请检查服务与专用凭据')
      }
      return { headers: { 'x-api-key': env.DS_PRIVACY_API_KEY, 'x-ds-privacy-local-token': localToken } }
    },
    discoverModels: async provider => options.models.map(m => sdk.catalogModelInfo(provider,m)),
  })
}

export async function apply(ctx) {
  const resources = process.resourcesPath || join(dirname(process.execPath), 'resources')
  const roots = [process.env.DSH_INSTALL_DIR,join(resources, 'app.asar', 'dsh')].filter(Boolean)
  const load = async (name) => {
    for (const root of roots) {
      const anchor = join(root, 'package.json')
      if (!existsSync(anchor)) continue
      const module = createRequire(anchor).resolve('@deepseek-ai/dsh-' + name)
      return import(pathToFileURL(module).href)
    }
    throw Error('未找到 DSH 运行库')
  }
  if (process.env.DS_PRIVACY_UPSTREAM) await startRoute(ctx, await load('llm-deepseek'))
  const protocol = await load('typert-protocol')
  await ctx.plugin(service(protocol)).await()
}
