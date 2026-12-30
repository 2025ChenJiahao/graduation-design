// Keep the real project identifier and signed-in IDE state out of the public source tree.
const fs = require('node:fs')
const path = require('node:path')
const out = path.resolve(__dirname, '../.runtime/wechat-v03')
const project = path.join(out, 'project.config.json')
const local = fs.existsSync(project) ? JSON.parse(fs.readFileSync(project, 'utf8')) : {}
const id = (process.env.WECHAT_APP_ID || local.appid || '').trim()
if (!/^wx[a-f0-9]{16}$/i.test(id)) throw Error('请通过 WECHAT_APP_ID 提供小程序 AppID。')
const config = require('./project.config.json')
config.appid = id
config.projectname = 'ArteryLab-V03'
config.setting.urlCheck = true
const src = path.join(__dirname, 'src')
const target = path.join(out, 'src')
fs.mkdirSync(target, {recursive:true})
// Copy only application files. Never include the repository, tests or local server data.
for (const entry of fs.readdirSync(src,{recursive:true,withFileTypes:true})) {
  if (!entry.isFile() || !/\.(js|json|wxml|wxss|png|svg|webp)$/.test(entry.name)) continue
  const from = path.join(entry.parentPath,entry.name)
  const to = path.join(target,path.relative(src,from))
  fs.mkdirSync(path.dirname(to),{recursive:true})
  fs.copyFileSync(from,to)
}
fs.writeFileSync(project,JSON.stringify(config,null,2)+'\n')
console.log('微信开发者工具导入目录',out)
