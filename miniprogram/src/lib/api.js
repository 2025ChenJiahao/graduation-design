const config = require('../config')
const base = config.baseUrl.replace(/\/+$/, '')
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
  const auth = path !== '/login'
  if (auth && !owner) return Promise.reject(fail('请重新登录', 401))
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
}

async function logout() {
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
  const rows = await request('/cases')
  if (!Array.isArray(rows)) throw fail('未能读取病例列表，请重试')
  return rows
}

async function detail(id) {
  const row = await request(casePath(id))
  if (!row || row.id !== id) throw fail('病例信息不匹配，请刷新')
  return row
}

async function slice(id, index) {
  const file = encodeURIComponent(config.sliceFile(index))
  const bytes = await request(casePath(id) + '/files/' + file, { image: true })
  const head = new Uint8Array(bytes)
  const type = head[0] === 137 && head[1] === 80 ? 'png'
    : head[0] === 255 && head[1] === 216 ? 'jpeg' : ''
  if (!type) throw fail('切片格式无效，请刷新病例')
  return 'data:image/' + type + ';base64,' + wx.arrayBufferToBase64(bytes)
}

module.exports = {
  login, logout, cases, detail, slice,
  me: () => request('/me'),
  user: () => session && session.user,
  select(id) { selected = id },
  selection: () => selected
}
