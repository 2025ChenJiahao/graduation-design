import { chromium, expect } from '@playwright/test'
import { spawn } from 'node:child_process'
import { mkdirSync, mkdtempSync, writeFileSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'

const root = fileURLToPath(new URL('../../', import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder = mkdtempSync(resolve(root,'.runtime/layout-'))
const env = { ...process.env, ARTERYLAB_RUNTIME:folder, ARTERYLAB_WEIGHTS:resolve(folder,'weights'), ARTERYLAB_SEED_DEMO:'1' }
delete env.DATABASE_URL
for (const key of Object.keys(env)) if (/^ARTERYLAB_(DOCTOR|ADMIN)_/.test(key)) delete env[key]
const server = spawn(resolve(root,'.venv/Scripts/python.exe'),['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','0','--no-access-log'],{cwd:root, env, windowsHide:true})
let browser
try {
  const url = await new Promise((ready,fail)=>{
    server.on('exit',code=>fail(Error('exit '+code)))
    server.stderr.on('data',buffer=>{
      const address = buffer.toString().match(/http:\/\/127\.0\.0\.1:\d+/)
      if(address) ready(address[0])
      else console.log(buffer.toString().slice(-400))
    })
  })
  browser = await chromium.launch({channel:'msedge',headless:true, args:['--enable-unsafe-swiftshader']})
  console.log(folder)
  const page=await browser.newPage({viewport:{width:1440,height:900}})
  page.setDefaultTimeout(16000)
  const errors=[],stats=[]
  page.on('pageerror',e=>errors.push(e.message))
  const click=async name=>page.getByRole('button',{name,exact:true}).first().click()
  async function check(name){
    await page.evaluate(()=>document.fonts.ready)
    for(const [width,height] of [[1024,720],[390,850],[320,660],[1440,900]]){
      await page.setViewportSize({width,height})
      await delay(380)
      const sizes=await page.evaluate(()=>({
        doc:document.documentElement.scrollWidth,
        activeVisible:[...document.querySelectorAll('.moduleNav [aria-current]')].every(el=>{
          const box=el.getBoundingClientRect()
          return box.left>=-1&&box.right<=window.innerWidth+1
        }),
        overflow:[...document.querySelectorAll('.hub,.operations,.cover,.access,.workspace,.windowBar,.adminPanel,.partDock')].filter(el=>el.scrollWidth>el.clientWidth+1).map(el=>el.className),
        fonts:document.fonts.status
      }))
      stats.push({name,width,...sizes})
      await page.screenshot({path:resolve(folder,name+width+'.png')})
      if(sizes.doc>width||sizes.overflow.length)console.log('layout',name,width,sizes)
    }
  }
  try{
    await page.goto(url)
    await expect(page.locator('.live canvas')).toBeVisible()
    await check('login')
    await page.locator('input[name=username]').fill('unregistered')
    await page.locator('input[name=password]').fill('test-user')
    await page.locator('input[name=password]').press('Enter')
    await expect(page.locator('[role=alert]')).toBeVisible()
    await page.screenshot({path:resolve(folder,'loginError.png')})
    await click('医生演示')
    await expect(page.locator('.continueCase')).toBeVisible()
    await check('overview')
    await click('病例档案')
    await check('archive')
    await page.getByLabel('筛选档案').fill('no-such-key')
    await expect(page.locator('.hubBlank')).toBeVisible()
    await page.screenshot({path:resolve(folder,'empty.png')})
    await click('分析任务')
    await check('tasks')
    await page.locator('.queueChart button').first().click()
    await expect(page.locator('.hubBlank')).toBeVisible()
    await click('报告中心')
    await check('reports')
    await page.getByLabel('搜索报告病例').fill('no-such-key')
    await expect(page.locator('.hubReportItem')).toHaveCount(0)
    await click('解剖图谱')
    await expect(page.locator('.storyStage canvas')).toBeVisible()
    await expect(page.locator('.modelNotice')).toHaveCount(0)
    await check('atlas')
    await click('自由拆解')
    await expect(page.locator('.partDock')).toBeVisible()
    await check('heart')
    await page.setViewportSize({width:320,height:660})
    await page.keyboard.press('Escape')
    await click('定位分离血管与组织')
    await expect(page.locator('.chapters .lit h2')).toHaveText('分离血管与组织')
    await page.setViewportSize({width:1440,height:900})
    await page.keyboard.press('Escape')
    await click('影像阅片')
    await expect(page.locator('.plate canvas')).toBeVisible()
    await check('reader')
    await click('退出登录')
    await page.emulateMedia({reducedMotion:'reduce'})
    await click('管理员演示')
    await expect(page.locator('.adminPanel')).toBeVisible()
    await check('users')
    await click('模型管理')
    await check('models')
    await click('任务监控')
    await check('monitor')
    await click('操作日志')
    await check('logs')
    await expect(page.locator('.adminPanel')).toHaveCSS('animation-name','none')
    expect(errors).toEqual([])
    writeFileSync(resolve(folder,'layout.json'),JSON.stringify(stats,null,2))
    expect(stats.filter(s=>s.doc>s.width||s.overflow.length||!s.activeVisible)).toEqual([])
    console.log('PASS',stats.length,'layouts, reduced motion, empty state, login error')
  }catch(err){
    await page.screenshot({path:resolve(folder,'failed.png')})
    throw err
  }
}finally{
  await browser?.close()
  server.kill()
}
