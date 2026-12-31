import { chromium, expect } from '@playwright/test'
import { spawn, execFileSync } from 'node:child_process'
import { mkdirSync, mkdtempSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'

const root = fileURLToPath(new URL('../../', import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder=mkdtempSync(resolve(root,'.runtime/process-layout-'))
const env={...process.env,ARTERYLAB_RUNTIME:folder,ARTERYLAB_WEIGHTS:resolve(folder,'weights'),ARTERYLAB_SEED_DEMO:'1'}
delete env.DATABASE_URL
for(const key of Object.keys(env))if(/^ARTERYLAB_(DOCTOR|ADMIN)_/.test(key))delete env[key]
const server=spawn(resolve(root,'.venv/Scripts/python.exe'),['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','0','--no-access-log'],{cwd:root,env,windowsHide:true})
let browser
try{
 const url=await new Promise((ready,fail)=>{
  server.on('exit',code=>fail(Error('exit '+code)))
  server.stderr.on('data',buffer=>{const address=buffer.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(address)ready(address[0])})
 })
 browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader']})
 const page=await browser.newPage({viewport:{width:390,height:850}})
 page.setDefaultTimeout(20000)
 const errors=[]
 page.on('pageerror',error=>errors.push(error.message))
 const click=name=>page.getByRole('button',{name,exact:true}).first().click()
 const assertFit=async()=>{
  expect(await page.locator('dialog[open]').evaluate(dialog=>{
   const r=dialog.getBoundingClientRect()
   return r.left>=0&&r.right<=innerWidth+.5&&r.top>=0&&r.bottom<=innerHeight+.5&&dialog.scrollWidth<=dialog.clientWidth+1
  })).toBe(true)
 }
 await page.goto(url)
 await expect(page.locator('.brandMark')).toBeVisible()
 await click('医生演示')
 await click('导入影像')
 await assertFit()
 await page.screenshot({path:resolve(folder,'import390.png')})
 await page.setViewportSize({width:320,height:660})
 await assertFit()
 await page.screenshot({path:resolve(folder,'import320.png')})
 await page.setViewportSize({width:390,height:850})
 const testFile=resolve(folder,'study.nii')
 execFileSync(resolve(root,'.venv/Scripts/python.exe'),['-c',`
import numpy as np,nibabel as nib,sys
x,y,z=np.indices((80,80,70))
base=(x-39-8*np.sin(z/14))**2+(y-39-7*np.cos(z/11))**2
hu=np.where((base<21)&(z>2)&(z<67),380,-100).astype('<i2')
nib.save(nib.Nifti1Image(hu,np.diag([.65,.65,.8,1])),sys.argv[1])`,testFile],{windowsHide:true})
 await page.locator('input[name=name]').fill('移动端处理布局测试')
 await page.locator('input[type=file]').setInputFiles(testFile)
 await page.getByRole('checkbox').check()
 await click('确认导入')
 await expect(page.locator('dialog')).toHaveCount(0)
 // Hold the real POST response for visual checks without fabricating progress.
 await page.route('**/api/cases/*/analyze',async route=>{
  const response=await route.fetch()
  await delay(2600)
  await route.fulfill({response})
 })
 await click('开始分析')
 await expect(page.locator('dialog .processVisual')).toBeVisible()
 await delay(330)
 await assertFit()
 await page.screenshot({path:resolve(folder,'processing390.png')})
 await page.setViewportSize({width:320,height:660})
 await delay(100)
 await assertFit()
 await page.screenshot({path:resolve(folder,'processing320.png')})
 await page.setViewportSize({width:1440,height:900})
 await delay(100)
 await assertFit()
 await page.screenshot({path:resolve(folder,'processing1440.png')})
 await expect(page.locator('dialog')).not.toContainText(/blender/i)
 await page.getByRole('button',{name:'转到后台处理'}).click()
 await expect(page.locator('dialog')).toHaveCount(0)
 await expect(page.locator('.plate canvas')).toBeVisible({timeout:45000})
 expect(errors).toEqual([])
 console.log('PASS mobile 320/390 import and processing, desktop dialog, background continuation',folder)
}finally{await browser?.close();server.kill()}