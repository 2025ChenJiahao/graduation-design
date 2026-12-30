const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const compiler = require('miniprogram-compiler')
const root = path.resolve(__dirname, '../src')
const wxml = compiler.wxmlToJs(root)
const wxss = compiler.wxssToJs(root)
new Function('global', wxss)
const render = new Function('global', 'window', wxml)({}, {})
const app = require('../src/app.json')
for (const page of app.pages) {
  let spec
  global.Page = value => { spec = value }
  require(path.join(root, page + '.js'))
  const template = fs.readFileSync(path.join(root, page + '.wxml'), 'utf8')
  for (const [, handler] of template.matchAll(/(?:bind|catch)\w+="(\w+)"/g)) {
    assert.equal(typeof spec[handler], 'function', page + ': ' + handler)
  }
  assert.ok(wxss.includes(page + '.wxss'))
  const generated = render(page + '.wxml')
  assert.ok(generated(spec.data))
  console.log('PASS WXML + WXSS + bindings', page)
}
