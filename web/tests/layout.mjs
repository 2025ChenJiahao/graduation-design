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
        fonts:document.fonts.status,
        sliceLayout:(()=>{
          const nav=document.querySelector('.sliceNavigator'),stage=document.querySelector('.stage')
          if(!nav||!stage)return true
          const box=el=>el.getBoundingClientRect(),within=(a,b)=>a.left>=b.left-1&&a.right<=b.right+1&&a.top>=b.top-1&&a.bottom<=b.bottom+1
          const track=nav.querySelector('.sliceTrack'), ruler=nav.querySelector('.ruler'),input=ruler.querySelector('input'),readout=nav.querySelector('.sliceReadout'), controls=nav.querySelector('.sliceNavigation')
          const stageBox=box(stage),viewerBox=box(stage.parentElement),rulerBox=box(ruler)
          return stageBox.left>viewerBox.left+4&&stageBox.right<viewerBox.right-4&&getComputedStyle(stage).borderRadius!=='0px'&&
            within(box(track),rulerBox)&&box(readout).bottom<=box(controls).top+1&&within(box(controls),box(nav))&&
            [...ruler.querySelectorAll('button')].every(marker=>box(marker).bottom<=box(input).top+1)
        })()
      }))
      stats.push({name,width,...sizes})
      await page.screenshot({path:resolve(folder,name+width+'.png')})
      if(sizes.doc>width||sizes.overflow.length)console.log('layout',name,width,sizes)
    }
  }
  try{
    await page.goto(url)
    await expect(page.locator('.live canvas')).toBeVisible()
    const backdrop = page.locator('.atlasSculpture')
    await expect(backdrop).toHaveCSS('opacity','0.24')
    await expect(backdrop).toHaveCSS('pointer-events','none')
    await expect(page.locator('.accessSculpture')).toHaveCSS('opacity','0.085')
    await expect(page.locator('.accessSculpture')).toHaveCSS('pointer-events','none')
    expect(await page.locator('.accessSculpture').evaluate(el=>getComputedStyle(el).maskImage)).toContain('linear-gradient')
    const loaded = await page.evaluate(async()=>{const image=new Image();image.src='/exhibit/login-sculpture.webp';await image.decode();return image.naturalWidth>500})
    expect(loaded).toBe(true)
    expect(await page.locator('.accessSculpture').evaluate(el=>getComputedStyle(el,'::before').backgroundImage)).toContain('login-flow.webp')
    expect(await page.evaluate(async()=>{const i=new Image();i.src='/exhibit/login-flow.webp';await i.decode();return i.naturalWidth===1000})).toBe(true)
    await check('login')
    await page.locator('.login').evaluate(el=>{el.scrollTop=(el.scrollHeight-el.clientHeight)*.32})
    await delay(400)
    const early=await page.locator('.atlasEtching').evaluate(el=>getComputedStyle(el).transform)
    await page.locator('.login').evaluate(el=>{el.scrollTop=(el.scrollHeight-el.clientHeight)*.72})
    await delay(450)
    const late=await page.locator('.atlasEtching').evaluate(el=>getComputedStyle(el).transform)
    expect(early).not.toEqual(late)
    await expect(page.locator('.atlasCaptionDetail')).toHaveAttribute('aria-hidden','false')
    await page.screenshot({path:resolve(folder,'scrollMid.png')})
    await page.locator('.login').evaluate(el=>{el.scrollTop=0})
    await delay(450)
    await expect(page.locator('.atlasCaptionWhole')).toHaveAttribute('aria-hidden','false')
    await page.emulateMedia({reducedMotion:'reduce'})
    await expect(page.locator('.atlasEtching')).toHaveCSS('transform','none')
    await expect(backdrop).toHaveCSS('transform','none')
    await expect(page.locator('.accessSculpture')).toHaveCSS('transform','none')
    await page.emulateMedia({reducedMotion:'no-preference'})
    await page.locator('input[name=username]').fill('unregistered')
    await page.locator('input[name=password]').fill('test-user')
    await page.locator('input[name=password]').press('Enter')
    await expect(page.locator('[role=alert]')).toBeVisible()
    await page.screenshot({path:resolve(folder,'loginError.png')})
    await click('医生演示')
    await expect(page.locator('.continueCase')).toBeVisible()
    await expect(page.locator('.workflowStrip button')).toHaveCount(3)
    for(const kind of ['archive','processing','report']){
      expect(await page.evaluate(async kind=>{const image=new Image();image.src='/exhibit/workspace-'+kind+'.webp';await image.decode();return image.naturalWidth>500},kind)).toBe(true)
    }
    await check('overview')
    for(const kind of ['intake','optics','reconstruction','access','engine','audit','monitor']) expect(await page.evaluate(async kind=>{const im=new Image();im.src='/exhibit/studio-'+kind+'.webp';await im.decode();return im.naturalWidth>500},kind)).toBe(true)
    await click('病例档案')
    await expect(page.locator('.archivePlate')).toHaveCSS('background-color','rgb(232, 239, 241)')
    await page.locator('.plateStats button').nth(1).click()
    await expect(page.getByLabel('筛选病例状态')).toHaveValue('ready')
    await page.locator('.plateStats button').first().click()
    await check('archive')
    await page.getByLabel('筛选档案').fill('no-such-key')
    await expect(page.locator('.hubBlank')).toBeVisible()
    await page.screenshot({path:resolve(folder,'empty.png')})
    await click('分析任务')
    await expect(page.locator('.taskPlate')).toHaveCSS('background-color','rgb(229, 238, 232)')
    await check('tasks')
    await page.locator('.queueChart button').first().click()
    await expect(page.locator('.hubBlank')).toBeVisible()
    await click('报告中心')
    await expect(page.locator('.reportPlate')).toHaveCSS('background-color','rgb(243, 232, 223)')
    await page.locator('.reportPlate .plateStats button').first().click()
    await expect(page.locator('.hubReportItem')).toHaveCount(0)
    await page.getByRole('button',{name:'清除报告筛选'}).click()
    await expect(page.locator('.hubReportItem')).toHaveCount(1)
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
    await expect(page.locator('.viewportTitle strong')).toHaveText('轴位影像')
    await expect(page.locator('.sequenceFacts strong')).toHaveCount(2)
    await expect(page.locator('.stage')).toHaveCSS('background-color','rgb(5, 5, 5)')
    await expect(page.locator('.stage .atlasScenery')).toHaveCount(0)
    await expect(page.locator('.readerShell')).toHaveCSS('background-color','rgb(244, 243, 238)')
    await expect(page.locator('.evidencePanel')).toHaveCSS('background-color','rgb(255, 253, 249)')
    await page.locator('.companionLauncher').click()
    await expect(page.locator('.scout3dReady canvas')).toBeVisible()
    await page.screenshot({path:resolve(folder,'blenderScout.png')})
    await page.getByRole('button',{name:'当前病例怎么样？',exact:true}).click()
    await expect(page.getByRole('log')).toContainText('160 层')
    await page.getByLabel('向小脉提问').fill('怎么调窗宽窗位？')
    await page.getByRole('button',{name:'发送给小脉'}).click()
    await expect(page.getByRole('log')).toContainText('WW（窗宽）')
    await page.getByLabel('向小脉提问').fill('帮我确诊')
    await page.getByRole('button',{name:'发送给小脉'}).click()
    await expect(page.getByRole('log')).toContainText('不能从这张图判断疾病')
    await page.screenshot({path:resolve(folder,'companion.png')})
    await page.locator('.companionLauncher').click()
    await check('reader')
    await click('退出登录')
    await page.emulateMedia({reducedMotion:'reduce'})
    await click('管理员演示')
    await expect(page.locator('.adminPanel')).toBeVisible()
    await expect(page.locator('.adminStudioArt img')).toHaveAttribute('src','/exhibit/studio-access.webp')
    await check('users')
    await click('模型管理')
    await expect(page.locator('.adminStudioArt img')).toHaveAttribute('src','/exhibit/studio-engine.webp')
    await check('models')
    await click('任务监控')
    await expect(page.locator('.adminStudioArt img')).toHaveAttribute('src','/exhibit/studio-monitor.webp')
    await check('monitor')
    await click('操作日志')
    await expect(page.locator('.adminStudioArt img')).toHaveAttribute('src','/exhibit/studio-audit.webp')
    await check('logs')
    await expect(page.locator('.adminPanel')).toHaveCSS('animation-name','none')
    expect(errors).toEqual([])
    writeFileSync(resolve(folder,'layout.json'),JSON.stringify(stats,null,2))
    expect(stats.filter(s=>s.doc>s.width||s.overflow.length||!s.activeVisible||!s.sliceLayout)).toEqual([])
    console.log('PASS',stats.length,'layouts, reduced motion, empty state, login error')
  }catch(err){
    await page.screenshot({path:resolve(folder,'failed.png')})
    throw err
  }
}finally{
  await browser?.close()
  server.kill()
}
