// Build-time and runtime share the same deliberately narrow transport policy.
// Production: own DNS name + HTTPS/default 443 + the backend's /api prefix.
// Local: loopback HTTP in the official developer-tools simulator only.
function normalizeApiBase(raw, mode) {
  if (typeof raw !== 'string' || !raw.trim()) throw Error('缺少 API_BASE，请先配置服务地址。')
  const value = raw.trim()
  if (mode === 'local') {
    const m = /^http:\/\/(127\.0\.0\.1|localhost):(\d{1,5})\/api\/?$/i.exec(value)
    const port = m && Number(m[2])
    if (!m || !port || port > 65535) throw Error('本地开发只接受 http://127.0.0.1:<端口>/api 或 localhost。')
    return 'http://' + m[1].toLowerCase() + ':' + port + '/api'
  }
  if (mode !== 'production') throw Error('未知的小程序环境。请重新构建。')
  const m = /^https:\/\/([a-z0-9.-]+)(?::443)?\/api\/?$/i.exec(value)
  if (!m) throw Error('生产 API_BASE 必须是 https://域名/api（默认 HTTPS 443，无凭据、查询或片段）。')
  const host = m[1].toLowerCase(), labels = host.split('.')
  const valid = labels.length >= 2 && host.length <= 253 &&
    labels.every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)) &&
    /^[a-z][a-z0-9-]{1,62}$/.test(labels[labels.length - 1]) &&
    !/\.(?:localhost|local|internal|lan|home|test|invalid|example|onion)$/.test(host) &&
    host !== 'api.weixin.qq.com'
  if (!valid) throw Error('生产 API_BASE 需要正式公网 DNS 域名；不允许 IP、localhost、内网或微信官方 API 域名。')
  return 'https://' + host + '/api'
}

function platform(wx) {
  try {
    const info = typeof wx.getDeviceInfo === 'function' ? wx.getDeviceInfo() : null
    if (info && info.platform) return String(info.platform).toLowerCase()
  } catch (_) { /* older base library */ }
  try {
    const info = typeof wx.getSystemInfoSync === 'function' ? wx.getSystemInfoSync() : null
    return info && info.platform ? String(info.platform).toLowerCase() : ''
  } catch (_) { return '' }
}

function requestBase(config, wx) {
  const base = normalizeApiBase(config.baseUrl, config.mode)
  if (config.mode === 'local' && platform(wx) !== 'devtools') {
    throw Error('当前为电脑模拟器地址。真机请配置获授权的 HTTPS 生产服务及合法域名。离线教学仍可使用。')
  }
  return base
}

module.exports = { normalizeApiBase, requestBase }
