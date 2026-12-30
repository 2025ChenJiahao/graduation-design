// Only invoked by integration.py with a disposable server on an ephemeral loopback port.
const assert = require('node:assert/strict')
const config = require('../src/config')
const port = Number(process.argv[2])
assert.ok(Number.isInteger(port) && port > 0 && process.env.ARTERYLAB_DOCTOR_PASSWORD)
config.baseUrl = 'http://127.0.0.1:' + port + '/api'
const api = require('../src/lib/api')
const view = require('../src/lib/view')
let auth
global.wx = {
  reLaunch() {},
  showToast() { throw Error('unexpected logout failure') },
  arrayBufferToBase64: bytes => Buffer.from(bytes).toString('base64'),
  async request(opts) {
    try {
      auth = opts.header.Authorization
      const response = await fetch(opts.url, {
        method: opts.method, headers: opts.header, body: JSON.stringify(opts.data)
      })
      const data = opts.responseType === 'arraybuffer' ? await response.arrayBuffer() : await response.json()
      opts.success({ statusCode: response.status, data })
    } catch (error) { opts.fail({ errMsg: error.message }) }
  }
}

async function test() {
  await api.login('reader', process.env.ARTERYLAB_DOCTOR_PASSWORD)
  assert.equal((await api.me()).role, 'doctor')
  const rows = await api.cases()
  assert.equal(rows.length, 1)
  assert.equal(rows[0].demo, true)
  const id = rows[0].id
  const item = await api.detail(id)
  assert.equal(view.summary(item).evaluation, '未评估')
  const volume = view.layers(item.meta)
  assert.ok(volume.marked.includes(volume.center))
  for (const index of [0, volume.center, volume.depth - 1]) {
    const src = await api.slice(id, index)
    assert.ok(src.startsWith('data:image/png;base64,'))
    const bytes = Buffer.from(src.split(',')[1], 'base64')
    assert.equal(bytes.readUInt32BE(16), item.meta.width)
    assert.equal(bytes.readUInt32BE(20), item.meta.height)
  }
  // 模拟工作站向本次测试新建的合成病例写入两个版本。
  for (const content of ['合成版本一', '合成版本二']) {
    const reply = await fetch(config.baseUrl + '/cases/' + id + '/reports', {
      method: 'POST', headers: { Authorization: auth, 'Content-Type': 'application/json' },
      body: JSON.stringify({ content })
    })
    assert.ok(reply.ok)
  }
  assert.deepEqual(view.versions(await api.detail(id)).map(r => r.content), ['合成版本二', '合成版本一'])
  await api.logout()
  assert.equal(api.user(), null)
  const expired = await fetch(config.baseUrl + '/me', { headers: { Authorization: auth } })
  assert.equal(expired.status, 401)
  console.log('PASS isolated FastAPI: login, me, demo, 3 PNG slices, center box, 2 report versions, logout + 401')
}

test().catch(err => { console.error(err.message); process.exitCode = 1 })
