import { chromium, expect } from '@playwright/test'
import { spawn } from 'node:child_process'
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
const root=fileURLToPath(new URL('../../',import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder=mkdtempSync(resolve(root,'.runtime/atlas-film-'))
const env={...process.env,ARTERYLAB_RUNTIME:folder,ARTERYLAB_WEIGHTS:resolve(folder,'weights'),ARTERYLAB_SEED_DEMO:'1'}
delete env.DATABASE_URL
for(const k of Object.keys(env))if(/^ARTERYLAB_(DOCTOR|ADMIN)_/.test(k))delete env[k]
const server=spawn(resolve(root,'.venv/Scripts/python.exe'),['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','0','--no-access-log'],{cwd:root,env,windowsHide:true})
let browser
try{
 const url=await new Promise((ok,fail)=>{server.on('exit',fail);server.stderr.on('data',b=>{const r=b.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(r)ok(r[0])})})
 browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader']})
 const page=await browser.newPage({viewport:{width:1280,height:800},recordVideo:{dir:folder,size:{width:1280,height:800}}})
 const start=Date.now(),errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.goto(url)
 await expect(page.locator('.live canvas')).toBeVisible()
 await page.screenshot({path:resolve(folder,'login.png')})
 await page.getByRole('button',{name:'医生演示',exact:true}).click()
 await page.getByRole('button',{name:'解剖图谱',exact:true}).click()
 await expect(page.locator('.storyStage canvas')).toBeVisible()
 await expect(page.locator('.modelNotice')).toHaveCount(0)
 const canvas=await page.locator('.storyStage canvas').elementHandle()
 await page.getByRole('button',{name:'定位心脏的表面'}).click()
 await delay(900)
 const metrics=()=>page.locator('.storyStage .modelCanvas').evaluate(el=>({distance:Number(el.dataset.cameraDistance),wall:Number(el.dataset.detailOpacity),left:Number(el.dataset.coronaryOpacity),triangles:Number(el.dataset.triangles),ratio:Number(el.dataset.renderRatio),frameMs:Number(el.dataset.frameMs)}))
 await expect.poll(async()=> (await metrics()).distance).toBeGreaterThan(4.8)
 const overview=await metrics()
 expect(overview.wall).toBeGreaterThan(.95)
 expect(overview.triangles).toBeLessThan(200000)
 const samples=[overview]
 const from=(Date.now()-start)/1000
 await page.screenshot({path:resolve(folder,'chapter1.png')})
 await delay(500)
 // Real continuous scroll through the live model, not a pre-rendered slide sequence.
 for(const title of ['沿着前降支','分离血管与组织']){
   await page.getByRole('button',{name:'定位'+title}).click()
   await expect(page.locator('.chapters .lit h2')).toHaveText(title)
   if(title==='沿着前降支'){
     await expect.poll(async()=> (await metrics()).distance).toBeLessThan(overview.distance*.78)
     await expect.poll(async()=> (await metrics()).wall).toBeLessThan(.43)
     expect((await metrics()).left).toBeGreaterThan(.95)
   }else{
     await expect.poll(async()=> (await metrics()).distance).toBeGreaterThan(overview.distance*.82)
     await expect.poll(async()=> (await metrics()).wall).toBeLessThan(.25)
     expect((await metrics()).left).toBeGreaterThan(.95)
   }
   samples.push(await metrics())
   await delay(450)
   await page.screenshot({path:resolve(folder,title==='沿着前降支'?'chapter2.png':'chapter3.png')})
 }
 expect(await canvas.evaluate(el=>el===document.querySelector('.storyStage canvas'))).toBe(true)
 await delay(1100)
 const to=(Date.now()-start)/1000
 await page.getByRole('button',{name:'定位心脏的表面'}).click()
 await expect(page.locator('.chapters .lit h2')).toHaveText('心脏的表面')
 await expect.poll(async()=> (await metrics()).wall).toBeGreaterThan(.95)
 await page.emulateMedia({reducedMotion:'reduce'})
 await page.getByRole('button',{name:'定位分离血管与组织'}).click()
 await expect(page.locator('.chapters .lit h2')).toHaveText('分离血管与组织')
 await page.locator('.chapters .lit').getByRole('button',{name:'自由拆解'}).click()
 const dialog=page.getByRole('dialog',{name:'心脏与冠脉'})
 await expect(dialog.locator('.modelCanvas canvas')).toBeVisible()
 const focus=dialog.getByRole('button',{name:'左冠脉',exact:true})
 await focus.click()
 await expect(focus).toHaveAttribute('aria-pressed','true')
 await expect.poll(async()=>Number((await dialog.locator('.modelCanvas').getAttribute('data-detail-opacity'))??'NaN')).toBeLessThan(.23)
 await focus.click()
 await expect(focus).toHaveAttribute('aria-pressed','false')
 await expect.poll(async()=>Number((await dialog.locator('.modelCanvas').getAttribute('data-detail-opacity'))??'NaN')).toBeGreaterThan(.95)
 expect(errors).toEqual([])
 const video=page.video()
 await page.close()
 await video.saveAs(resolve(folder,'atlas-live.webm'))
 writeFileSync(resolve(folder,'timing.json'),JSON.stringify({from,to,samples},null,2))
 console.log('PASS continuous canvas, all chapter navigation, reverse and reduced motion',folder,from,to,JSON.stringify(samples))
}finally{await browser?.close();server.kill()}
