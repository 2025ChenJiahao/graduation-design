import { chromium, expect } from '@playwright/test'
import { spawn,execFileSync } from 'node:child_process'
import { mkdirSync,mkdtempSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
const root=fileURLToPath(new URL('../../',import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder=mkdtempSync(resolve(root,'.runtime/pipeline-web-'))
const env={...process.env,ARTERYLAB_RUNTIME:folder,ARTERYLAB_WEIGHTS:resolve(folder,'weights'),ARTERYLAB_SEED_DEMO:'0'}
delete env.DATABASE_URL
for(const key of Object.keys(env))if(/^ARTERYLAB_(DOCTOR|ADMIN)_/.test(key))delete env[key]
const fixture=resolve(folder,'synthetic-signal-tube.nii')
execFileSync(resolve(root,'.venv/Scripts/python.exe'),['-c',`from backend.tests.test_cta_baseline import signal_tube
import nibabel as nib,numpy as np,sys
nib.save(nib.Nifti1Image(signal_tube().transpose(2,1,0),np.diag([-.7,-.7,1.2,1.])),sys.argv[1])`,fixture],{cwd:root,windowsHide:true})
const server=spawn(resolve(root,'.venv/Scripts/python.exe'),['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','0','--no-access-log'],{cwd:root,env,windowsHide:true})
let browser
try{
 const url=await new Promise((done,fail)=>{server.on('exit',fail);server.stderr.on('data',b=>{const a=b.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(a)done(a[0])})})
 browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader']})
 const page=await browser.newPage({viewport:{width:1440,height:900}})
 page.setDefaultTimeout(20000);const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 const click=async name=>page.getByRole('button',{name,exact:true}).first().click()
 await page.goto(url)
 await click('医生演示')
 await click('导入影像')
 await page.locator('input[name=name]').fill('合成体模 · 三种密度信号')
 await page.locator('input[type=file]').setInputFiles(fixture)
 await page.getByRole('checkbox').check()
 await click('确认导入')
 await click('开始分析')
 await expect(page.locator('.pipelineEvidence')).toBeVisible({timeout:45000})
 await expect(page.locator('.pipelineEvidence')).toContainText('NIfTI 体数据')
 await expect(page.locator('.pipelineEvidence')).toContainText('规则检测 · 未验证')
 await expect(page.locator('.pipelineEvidence')).toContainText('不是斑块识别结果')
 await expect(page.locator('.review:visible')).toContainText('训练模型尚未运行')
 await expect(page.locator('.signalResult').first()).toBeVisible()
 const more=page.locator('.signalMore')
 if(await more.count())await more.click()
 for(const label of ['高密度信号','中密度信号','低密度信号'])await expect(page.locator('.signalResult').filter({hasText:label}).first()).toBeVisible()
 await page.locator('.signalResult').first().click()
 await expect(page.locator('.plate .exploratoryMark').first()).toBeVisible()
 await expect(page.locator('.plate .mark:not(.exploratoryMark)')).toHaveCount(0)
 await page.locator('.signalToggle').click()
 await expect(page.locator('.exploratoryMark')).toHaveCount(0)
 await page.locator('.signalToggle').click()
 await expect(page.locator('.plate .exploratoryMark').first()).toBeVisible()
 await page.screenshot({path:resolve(folder,'pipeline-desktop.png')})
 await page.setViewportSize({width:390,height:850})
 await page.locator('.signalResult').first().scrollIntoViewIfNeeded()
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
 await page.screenshot({path:resolve(folder,'pipeline-mobile.png')})
 expect(errors).toEqual([])
 console.log('PASS actual synthetic NIfTI pipeline: all three density labels; marked separately from YOLO; toggle and mobile',folder)
}finally{await browser?.close();server.kill()}
