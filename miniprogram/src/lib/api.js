const config = require('../config')
const { requestBase } = require('./network')
let session = null
let selected = null

function fail(message, code) {
  const error = new Error(message)
  error.code = code
  return error
}

function reset(expired) {
  session = null
  selected = null
  wx.reLaunch({ url: '/pages/login/index' + (expired ? '?expired=1' : '') })
}

function message(status, body) {
  if (status === 401) return '账号或密码不正确，请重新输入'
  if (status === 403) return '当前账号无权访问此内容'
  if (status === 404) return '内容暂不可用，请刷新病例'
  if (status >= 500) return '服务暂时不可用，请稍后重试'
  if (body && typeof body.detail === 'string') return body.detail.slice(0, 90)
  return '请求失败，请重试（' + status + '）'
}

function request(path, options = {}) {
  const owner = session
  if (owner && owner.sample) return Promise.reject(fail('离线教学不访问服务器'))
  const auth = path !== '/login'
  if (auth && !owner) return Promise.reject(fail('请重新登录', 401))
  let base
  try { base = requestBase(config, wx) } catch (err) { return Promise.reject(fail(err.message)) }
  const header = { 'Content-Type': 'application/json' }
  if (auth) header.Authorization = 'Bearer ' + owner.token
  return new Promise((resolve, reject) => {
    wx.request({
      url: base + path,
      method: options.method || 'GET',
      header,
      data: options.data,
      responseType: options.image ? 'arraybuffer' : 'text',
      dataType: options.image ? 'text' : 'json',
      timeout: options.timeout || 15000,
      success({ statusCode, data }) {
        if (owner !== session && path !== '/logout') return reject(fail('会话已变更', 401))
        if (auth && statusCode === 401 && path !== '/logout') reset(true)
        if (statusCode < 200 || statusCode >= 300) {
          return reject(fail(message(statusCode, data), statusCode))
        }
        resolve(data)
      },
      fail(err) {
        const timeout = /timeout/i.test(err.errMsg)
        reject(fail(timeout ? '请求超时，请稍后重试' : '无法连接服务，请检查网络和服务地址'))
      }
    })
  })
}

async function login(username, password) {
  const reply = await request('/login', { method: 'POST', data: { username, password } })
  if (!reply || !reply.token || !reply.user || !['admin', 'doctor'].includes(reply.user.role)) {
    throw fail('登录响应无效，请检查服务地址')
  }
  session = { token: reply.token, user: reply.user }
  selected = null
  if (reply.user.role !== 'doctor') {
    try { await request('/logout', { method: 'POST', timeout: 5000 }) } catch (_) { /* clear locally */ }
    session = null
    throw fail('此处仅供医生登录，管理员请使用 Web 管理端')
  }
}

function startTeaching() {
  if (session) throw fail('请先退出当前工作台')
  selected = null
  session = { user: { username: '离线教学', role: 'demo' }, sample: require('./teaching').sample() }
}

async function logout() {
  if (session && session.sample) return reset(false)
  // 先发出带原令牌的请求，立即清空本地会话。迟到的响应不能影响下一位用户。
  const closing = request('/logout', { method: 'POST', timeout: 5000 })
  reset(false)
  try {
    await closing
  } catch (err) {
    if (!session && err.code !== 401) {
      wx.showToast({ title: '已本地退出，服务端注销未确认', icon: 'none' })
    }
  }
}

function casePath(id) {
  if (!id || id === '.' || id === '..') throw fail('病例编号无效')
  return '/cases/' + encodeURIComponent(id)
}

async function cases() {
  if (session && session.sample) return [session.sample]
  const rows = await request('/cases')
  if (!Array.isArray(rows)) throw fail('未能读取病例列表，请重试')
  return rows
}

async function detail(id) {
  if (session && session.sample) {
    if (id !== session.sample.id) throw fail('仅可访问内置合成体模', 404)
    return session.sample
  }
  const row = await request(casePath(id))
  if (!row || row.id !== id) throw fail('病例信息不匹配，请刷新')
  return row
}

async function slice(id, index) {
  if (session && session.sample) {
    const item = session.sample
    if (id !== item.id || !Number.isInteger(index) || index < 0 || index >= item.meta.depth) {
      throw fail('合成切片不存在', 404)
    }
    return '/teaching/section-' + index + '.png'
  }
  const file = encodeURIComponent(config.sliceFile(index))
  return imageFile(id, file)
}

async function imageFile(id, file) {
  const bytes = await request(casePath(id) + '/files/' + file, { image: true })
  if (!bytes || (file === 'reconstruction.png' && bytes.byteLength > 720000)) throw fail('影像预览过大，请在 Web 工作站查看原图')
  const head = new Uint8Array(bytes)
  const type = head.length > 20 && [137,80,78,71,13,10,26,10].every((b,i)=>head[i]===b) ? 'png'
    : head.length > 20 && head[0] === 255 && head[1] === 216 ? 'jpeg' : ''
  if (!type) throw fail('影像格式无效，请刷新病例')
  return 'data:image/' + type + ';base64,' + wx.arrayBufferToBase64(bytes)
}

async function reconstruction(id) {
  if (session && session.sample) throw fail('离线示例没有病例重建图', 404)
  return imageFile(id, 'reconstruction.png')
}

async function companion(question, skill) {
  if (session && session.sample) return require('./guidance').answer(question, skill)
  const reply = await request('/companion/chat', { method: 'POST', data: { question, skill }, timeout: 10000 })
  if (!reply || typeof reply.answer !== 'string' || !reply.answer.trim()) throw fail('小脉暂时不可用，请重试')
  return { answer: reply.answer, source: reply.source || '科研助手' }
}

module.exports = {
  startTeaching, login, logout, cases, detail, slice, reconstruction, companion,
  me: () => session && session.sample ? Promise.resolve(session.user) : request('/me'),
  user: () => session && session.user,
  select(id) { selected = id },
  selection: () => selected
}
