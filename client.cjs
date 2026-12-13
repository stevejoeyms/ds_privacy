'use strict'
window.__ModuleLoader__.load({
  id: '@local/ds-privacy',
  factory() {
    function isRpcSuccess(reply) {
      if (!reply || typeof reply !== 'object' || reply.ok !== true) return false
      return !('value' in reply) || reply.value?.ok === true
    }
    return {
      name: 'ds-privacy',
      inject: ['inputTriggers', 'connection'],
      apply(ctx) {
        const actions = [
          { name: 'privacy', label: '@Privacy', description: '本地选择文件并生成脱敏副本，请勿上传原件' },
          { name: 'privacy-query', label: '@Privacy-query', description: '本机输入手机号，单次查询订单状态' },
        ]
        ctx.effect(() => ctx.inputTriggers.registerSource({
          trigger: '@', name: 'ds-privacy', order: 2, showGroupTitle: false,
          async candidates(_session, { query, quoted, drilled, signal }) {
            if (signal.aborted || quoted || drilled || !query) return []
            return actions.filter(a => a.name.startsWith(query.toLowerCase()))
          },
          onPick({ candidate, action }) {
            if (action !== 'pick' || !actions.some(a => a.name === candidate.name)) return
            ctx.connection.rpc.call('/api', 'privacy/open', { args: { action: candidate.name } })
              .then(reply => {
                if (!isRpcSuccess(reply)) window.alert('未能打开本地隐私窗口。请检查 Python、Tk 和插件配置。')
              })
              .catch(() => window.alert('本地隐私窗口不可用。请勿将原件或手机号发入聊天。'))
            return { text: '' }
          },
        }), 'Privacy 本地入口')
      },
    }
  },
})
