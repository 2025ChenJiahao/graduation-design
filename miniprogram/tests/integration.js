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
  wx.getDeviceInfo = () => ({ platform:'ios' })
  const network = wx.request
  let requests = 0
  wx.request = () => { requests++; throw Error('offline test reached the network') }
  api.startTeaching()
  const [sample] = await api.cases()
  assert.equal((await api.me()).role, 'demo')
  assert.equal(view.summary(sample).offline, true)
  const local = await api.detail(sample.id)
  const layers = view.layers(local.meta)
  assert.deepEqual(layers.marked, [6])
  assert.equal(layers.depth, 13)
  assert.deepEqual(view.versions(local).map(v => v.version), [2,1])
  for (let i=0; i<layers.depth; i++) {
    const file = await api.slice(sample.id, i)
    const png = require('node:fs').readFileSync(require('node:path').join(__dirname,'../src',file))
    assert.equal(png.readUInt32BE(16),local.meta.width)
    assert.equal(png.readUInt32BE(20),local.meta.height)
  }
  await assert.rejects(api.detail('unknown'), {code:404})
  await assert.rejects(api.slice(sample.id,13), {code:404})
  assert.match((await api.companion('如何导入 CTA？','workflow')).answer,/DICOM/)
  assert.match((await api.companion('帮我诊断','review')).answer,/不能判断疾病/)
  await assert.rejects(api.reconstruction(sample.id), {code:404})
  assert.equal(view.filter([view.summary(sample)],'','reports').length,1)
  assert.equal(view.filter([view.summary(sample)],'','pending').length,0)
  const signal={...local.meta, exploratory:[{slice:2,x:.2,y:.2,w:.1,h:.1,label:'高密度信号',hu:360}],pipeline:{source:'dicom',segmentation:'heuristic',detection:'exploratory',classification:'density',exploratory_total:2,exploratory_truncated:true}}
  const summary=view.summary({...sample,meta:signal})
  assert.equal(summary.candidateCount,2)
  assert.equal(summary.candidateListed,1)
  assert.equal(summary.candidateTruncated,true)
  assert.match(summary.pipeline.detection,/未验证/)
  assert.deepEqual(view.layers(signal).candidateMarked,[2])
  assert.equal(view.layers(signal).exploratory[0].hu,360)
  assert.ok(!('confidence' in view.layers(signal).exploratory[0]))
  await api.logout()
  assert.equal(api.user(), null)
  assert.equal(requests, 0)
  wx.request = network
  console.log('PASS offline: 13 synthetic PNGs, teaching marker, two reports, assistant guides, no request, candidate contract')
  await assert.rejects(api.login('reader','unused'), /HTTPS/)
  assert.equal(auth, undefined)
  wx.getDeviceInfo = () => ({ platform:'devtools' })
  await assert.rejects(api.login('tester', process.env.ARTERYLAB_ADMIN_PASSWORD), /管理员/)
  assert.equal(api.user(), null)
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
  await assert.rejects(api.reconstruction(id), {code:404})
  // Model render transport uses authenticated GET, never POST from the mobile client.
  const oldRequest=wx.request
  const fixture=Buffer.from((await api.slice(id,volume.center)).split(',')[1],'base64')
  wx.request=opts=>{
    assert.equal(opts.method,'GET')
    assert.match(opts.url,/\/files\/reconstruction\.png$/)
    assert.match(opts.header.Authorization,/^Bearer /)
    opts.success({statusCode:200,data:fixture.buffer.slice(fixture.byteOffset,fixture.byteOffset+fixture.byteLength)})
  }
  assert.match(await api.reconstruction(id),/^data:image\/png;base64,/)
  wx.request=oldRequest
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
  console.log('PASS isolated FastAPI: login, me, demo, 3 PNG slices, authenticated reconstruction GET transport, missing render, 2 reports, logout + 401')
}

test().catch(err => { console.error(err.message); process.exitCode = 1 })
