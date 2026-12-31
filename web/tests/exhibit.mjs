import { chromium, expect } from '@playwright/test'
import { spawn, execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync, writeFileSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'

const root = fileURLToPath(new URL('../../', import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder = mkdtempSync(resolve(root,'.runtime/web-test-'))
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
  const viewport={width:1440,height:900}
  const page=await browser.newPage({viewport,recordVideo:{dir:folder,size:{width:1152,height:720}}})
  page.setDefaultTimeout(18000)
  const errors=[]
  page.on('pageerror',err=>errors.push(err.message))
  const click=async name=>page.getByRole('button',{name,exact:true}).first().click()
  const snap=async name=>{
    await delay(650)
    await page.screenshot({path:resolve(folder,name+'.png')})
  }
  async function drag(selector){
    const el=page.locator(selector)
    const {x,y,width,height}=await el.boundingBox()
    await page.mouse.move(x+width*.42,y+height*.5)
    await page.mouse.down()
    await page.mouse.move(x+width*.74,y+height*.4,{steps:14})
    await page.mouse.up()
  }
  try{
    await page.goto(url)
    await expect(page.locator('.live canvas')).toBeVisible()
    console.log('Entry to interactive heart (ms)',Math.round(await page.evaluate(()=>performance.now())))
    await snap('entrance')
    await click('近看冠脉')
    await delay(1500)
    await snap('closeup')
    await click('医生演示')
    await click('解剖图谱')
    await expect(page.locator('.storyStage canvas')).toBeVisible()
    await expect(page.locator('.modelNotice')).toHaveCount(0)
    await snap('atlas')
    for (const [i,title] of ['沿着前降支','分离血管与组织'].entries()){
      await click('定位'+title)
      await expect(page.locator('.chapters .lit h2')).toHaveText(title)
      await delay(990)
      await snap('chapter'+(i+2))
    }
    for(const [i,key] of ['heart','coronary','plaque','slices'].entries()){
      if(i===0)await click('自由拆解')
      else await page.getByRole('button',{name:'交互查看'}).nth(i-1).click()
      await expect(page.locator('dialog .partDock')).toBeVisible()
      await snap(key)
      await drag('dialog canvas')
      await page.locator('dialog .modelCanvas').press('ArrowRight')
      await click('重置视角')
      await delay(700)
      await click('分层展开')
      await page.getByRole('checkbox').first().uncheck()
      await page.getByRole('checkbox').first().check()
      await delay(720)
      await snap(key+'Open')
      if(key==='slices'){
        await page.getByLabel('切层数量').fill('4')
        await snap('four')
      }else{
        await click(key==='plaque'?'斑块核心':'左冠脉')
        await delay(700)
        await snap(key+'Focus')
      }
      await page.keyboard.press('Escape')
    }
    await click('病例档案')
    await click('导入影像')
    await expect(page.locator('.studioImport img')).toHaveAttribute('src','/exhibit/studio-intake.webp')
    await snap('importStudio')
    const testFile=resolve(folder,'study.nii')
    execFileSync(resolve(root,'.venv/Scripts/python.exe'),['-c',`
import numpy as np,nibabel as nib,sys
x,y,z=np.indices((80,80,70))
base=(x-39-8*np.sin(z/14))**2+(y-39-7*np.cos(z/11))**2
arm=(x-42-.55*(z-38))**2+(y-32+.12*(z-38))**2
hu=np.where(((base<21)|((z>38)&(arm<10)))&(z>2)&(z<67),380,-100).astype('<i2')
nib.save(nib.Nifti1Image(hu,np.diag([.65,.65,.8,1])),sys.argv[1])`,testFile],{windowsHide:true})
    await page.locator('input[name=name]').fill('CTA-V03 / 合成分叉体模')
    await page.locator('input[type=file]').setInputFiles(testFile)
    await page.getByRole('checkbox').check()
    await click('确认导入')
    const initiated=Date.now()
    await click('开始分析')
    await expect(page.locator('dialog .processAnalysis')).toBeVisible()
    await expect(page.locator('dialog .processAnalysis progress')).toHaveAttribute('max','100')
    await expect(page.locator('dialog .processObject')).toHaveAttribute('src','/exhibit/workspace-processing.webp')
    await expect(page.locator('dialog .studioSweep i')).toHaveCSS('animation-name','atlasDialogScan')
    expect(await page.locator('dialog').evaluate(d=>d.getBoundingClientRect().width)).toBeGreaterThan(850)
    await delay(360)
    await page.screenshot({path:resolve(folder,'analysisMotion.png')})
    await expect(page.locator('.plate canvas')).toBeVisible({timeout:45000})
    await expect(page.locator('.processAnalysis')).toHaveCount(0)
    console.log('Analyze to visible slice (ms)',Date.now()-initiated)
    await click('窄窗')
    await page.getByLabel('预览窗位').fill('170')
    await snap('uploaded')
    await click('默认')
    await click('打开三维重建')
    const converted=Date.now()
    await click('生成三维模型')
    await expect(page.locator('dialog .processModel')).toBeVisible()
    await expect(page.locator('dialog')).not.toContainText(/blender/i)
    await expect(page.locator('dialog .processModel progress')).toHaveCount(0)
    await expect(page.locator('dialog .processObject')).toHaveAttribute('src','/exhibit/studio-reconstruction.webp')
    await expect(page.locator('dialog .processObject')).toHaveCSS('animation-name','studioFloat')
    await delay(350)
    await page.screenshot({path:resolve(folder,'modelMotion.png')})
    await expect(page.locator('dialog canvas')).toBeVisible({timeout:90000})
    await expect(page.locator('dialog .processModel')).toHaveCount(0)
    await expect(page.locator('dialog .modelNotice')).toHaveCount(0)
    console.log('Blender request to displayed GLB (ms)',Date.now()-converted)
    await expect(page.locator('dialog .partDock')).toHaveCount(0)
    await drag('dialog canvas')
    await snap('reconstruction')
    await click('渲染预览')
    await expect(page.locator('.caseStudioRender img')).toBeVisible()
    expect(await page.locator('.caseStudioRender img').evaluate(async im=>{await im.decode();return im.naturalWidth})).toBe(640)
    await snap('caseRender')
    const renderPending=page.waitForEvent('download')
    await page.getByRole('link',{name:'下载渲染图'}).click()
    await (await renderPending).saveAs(resolve(folder,'study-render.png'))
    await click('交互模型')
    const pending=page.waitForEvent('download')
    await page.getByRole('link',{name:'下载三维模型'}).click()
    const download=await pending
    await download.saveAs(resolve(folder,'study.glb'))
    await click('关闭')
    await click('复核报告')
    await page.getByLabel('复核意见').fill('合成分叉体模。仅验证数据链路。')
    await click('保存复核版本')
    await expect(page.locator('.report')).toContainText('合成分叉体模')
    await snap('reviewed')
    await click('退出登录')
    expect(errors).toEqual([])
    console.log('PASS chapters, layers, keyboard, dynamic NIfTI upload, Blender download and report')
  }catch(e){
    console.log((await page.locator('body').innerText()).slice(-260))
    await snap('failed')
    throw e
  }finally{
    const video=page.video()
    await page.context().close()
    await video.saveAs(resolve(folder,'exhibit.webm'))
  }
}finally{
  await browser?.close()
  server.kill()
}
