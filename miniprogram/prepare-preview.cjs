// Build a self-contained local or production IDE import package.
// Secrets, personal AppID, IDE sign-in and server data stay out of the repository.
const fs = require('node:fs')
const path = require('node:path')
const { normalizeApiBase } = require('./src/lib/network')
const sourceConfig = require('./src/config')
const sourceProject = require('./project.config.json')
const source = path.resolve(__dirname, 'src')
const runtime = path.resolve(__dirname, '../.runtime')
const validId = /^wx[a-f0-9]{16}$/i

function settings({ mode = 'local', apiBase, appId } = {}) {
  if (!['local','production'].includes(mode)) throw Error('请使用 --local 或 --production。')
  const baseUrl = normalizeApiBase(apiBase || (mode === 'local' ? sourceConfig.baseUrl : ''), mode)
  const id = (appId || (mode === 'local' ? 'touristappid' : '')).trim()
  if ((mode === 'production' || id !== 'touristappid') && !validId.test(id)) {
    throw Error('请通过 WECHAT_APP_ID 明确提供正式小程序 AppID；正式包不继承以前的账号。')
  }
  const config = structuredClone(sourceProject)
  config.appid = id
  config.projectname = mode === 'production' ? 'ArteryLab-Production' : 'ArteryLab-Local'
  config.setting.urlCheck = mode === 'production'
  return { mode, baseUrl, config }
}

function writePackage(opts, out) {
  const { mode, baseUrl, config } = settings(opts)
  if (!out) {
    fs.mkdirSync(runtime,{recursive:true})
    // Production uses a fresh, private output on each build. Local keeps the
    // historic import path for existing IDE sessions and local testing.
    out = mode === 'production'
      ? fs.mkdtempSync(path.join(runtime, 'wechat-production-'))
      : path.join(runtime, 'wechat-v03')
  }
  const target = path.join(out, 'src')
  fs.mkdirSync(target, {recursive:true})
  // Only app code/static assets; no source tree metadata, test data or IDE files.
  for (const entry of fs.readdirSync(source,{recursive:true,withFileTypes:true})) {
    if (!entry.isFile() || !/\.(js|json|wxml|wxss|png|svg|webp)$/.test(entry.name)) continue
    const from = path.join(entry.parentPath,entry.name)
    const to = path.join(target,path.relative(source,from))
    fs.mkdirSync(path.dirname(to),{recursive:true})
    fs.copyFileSync(from,to)
  }
  fs.writeFileSync(path.join(target,'config.js'),
    '// Generated deployment config. API host is public, no secrets.\n' +
    'module.exports = {\n  mode: ' + JSON.stringify(mode) +
    ',\n  baseUrl: ' + JSON.stringify(baseUrl) +
    ',\n  pollMs: ' + sourceConfig.pollMs +
    ',\n  sliceFile: index => \'slice_\' + index + \'.png\'\n}\n', 'utf8')
  fs.writeFileSync(path.join(out,'project.config.json'),JSON.stringify(config,null,2)+'\n')
  return {out, mode, baseUrl}
}

function main(args=process.argv.slice(2),env=process.env) {
  if (args.some(x=>!['--local','--production'].includes(x)) || args.length > 1) {
    throw Error('用法：node prepare-preview.cjs [--local|--production]')
  }
  const mode = args[0] === '--production' ? 'production' : 'local'
  // For production both values must be provided explicitly.
  const result = writePackage({mode,apiBase:env.API_BASE,appId:env.WECHAT_APP_ID})
  console.log('微信开发者工具导入目录：',result.out)
  console.log('模式：',result.mode,'；API：',result.baseUrl)
  if(mode==='production') console.log('已生成待审核的 HTTPS 包；尚未上传、发布或真机验证。')
  else console.log('仅用于本地开发者工具或离线教学；不要上传此本地包。')
  return result
}
module.exports={settings,writePackage,main}
if(require.main===module){try{main()}catch(err){console.error(err.message);process.exitCode=1}}
