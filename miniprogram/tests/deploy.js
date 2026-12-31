const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {normalizeApiBase,requestBase}=require('../src/lib/network')
const {settings,writePackage}=require('../prepare-preview.cjs')
const compiler=require('miniprogram-compiler')
assert.equal(normalizeApiBase('https://api.example.com:443/api/','production'),'https://api.example.com/api')
for(const x of ['', 'http://api.example.com/api','https://127.0.0.1/api','https://localhost/api',
  'https://a.local/api','https://user:secret@api.example.com/api','https://api.example.com/api?q=a',
  'https://api.example.com/api#hash','https://api.example.com:8765/api','https://api.example.com/',
  'https://api.weixin.qq.com/api','https://bad..example.com/api','https://[::1]/api']) {
  assert.throws(()=>normalizeApiBase(x,'production'), x)
}
assert.equal(normalizeApiBase('http://localhost:8765/api/','local'),'http://localhost:8765/api')
assert.throws(()=>normalizeApiBase('http://192.168.1.2:8765/api','local'))
assert.throws(()=>requestBase({mode:'local',baseUrl:'http://127.0.0.1:8765/api'},{getDeviceInfo:()=>({platform:'ios'})}),/HTTPS/)
assert.throws(()=>requestBase({mode:'local',baseUrl:'http://127.0.0.1:8765/api'},{}),/HTTPS/)
assert.equal(requestBase({mode:'local',baseUrl:'http://127.0.0.1:8765/api'},{getSystemInfoSync:()=>({platform:'devtools'})}),'http://127.0.0.1:8765/api')
assert.equal(requestBase({mode:'production',baseUrl:'https://api.example.com/api'},{getDeviceInfo:()=>({platform:'android'})}),'https://api.example.com/api')
// Pure builder tests avoid the user's existing signed-in IDE project/identity.
assert.throws(()=>settings({mode:'production',appId:'wx0000000000000000'}),/API_BASE/)
assert.throws(()=>settings({mode:'production',apiBase:'https://api.example.com/api'}),/WECHAT_APP_ID/)
assert.throws(()=>settings({mode:'production',apiBase:'https://api.example.com/api',appId:'touristappid'}),/WECHAT_APP_ID/)
assert.equal(settings().config.appid,'touristappid')
assert.equal(settings().config.setting.urlCheck,false)
const runtime=path.resolve(__dirname,'../../.runtime')
fs.mkdirSync(runtime,{recursive:true})
const dir=fs.mkdtempSync(path.join(runtime,'wechat-build-test-'))
// Synthetic example AppID/domain; the package is never opened or sent.
try {
  const prod=writePackage({mode:'production',apiBase:'https://api.example.com/api',appId:'wx0000000000000000'},dir)
  const generated=require(path.join(prod.out,'src/config.js'))
  assert.equal(generated.mode,'production')
  assert.equal(generated.baseUrl,'https://api.example.com/api')
  assert.equal(generated.sliceFile(7),'slice_7.png')
  const project=require(path.join(prod.out,'project.config.json'))
  assert.equal(project.setting.urlCheck,true)
  assert.equal(project.appid,'wx0000000000000000')
  assert.ok(!fs.existsSync(path.join(prod.out,'project.private.config.json')))
  const root=path.join(prod.out,'src'),wxml=compiler.wxmlToJs(root),wxss=compiler.wxssToJs(root)
  new Function('global',wxss)
  const render=new Function('global','window',wxml)({},{})
  for(const page of require(path.join(root,'app.json')).pages){
    let spec
    global.Page=value=>{spec=value}
    require(path.join(root,page+'.js'))
    assert.ok(render(page+'.wxml')(spec.data))
  }
  console.log('PASS production package: 4 compiled pages, HTTPS policy, explicit AppID, URL check enabled, no private config')
} finally {
  // Only the dedicated freshly-created test directory may be removed.
  const resolved=path.resolve(dir)
  assert.equal(path.dirname(resolved),runtime)
  assert.ok(path.basename(resolved).startsWith('wechat-build-test-'))
  fs.rmSync(resolved,{recursive:true,force:true})
}
console.log('PASS local simulator only / real-device HTTPS and offline-capable guard')
