import { chromium, expect } from '@playwright/test'
import { spawn } from 'node:child_process'
import { mkdirSync, mkdtempSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'node:net'
import { setTimeout as delay } from 'node:timers/promises'
const root=fileURLToPath(new URL('../../',import.meta.url))
mkdirSync(resolve(root,'.runtime'),{recursive:true})
const folder=mkdtempSync(resolve(root,'.runtime/companion-test-'))
const env={...process.env,ARTERYLAB_RUNTIME:folder,ARTERYLAB_WEIGHTS:resolve(folder,'weights'),ARTERYLAB_SEED_DEMO:'1'}
delete env.DATABASE_URL
for(const k of Object.keys(env))if(/^ARTERYLAB_(DOCTOR|ADMIN)_/.test(k))delete env[k]
const backend=spawn(resolve(root,'.venv/Scripts/python.exe'),['-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','0','--no-access-log'],{cwd:root,env,windowsHide:true})
let browser,vite
try{
 const apiUrl=await new Promise((ok,fail)=>{backend.on('exit',c=>fail(Error('backend exited '+c)));backend.stderr.on('data',b=>{const m=b.toString().match(/http:\/\/127\.0\.0\.1:\d+/);if(m)ok(m[0])})})
 // Dev entry-point avoids racing an integrated build in another task, with isolated backend.
 const free=createServer()
 await new Promise(ok=>free.listen(0,'127.0.0.1',ok))
 const port=free.address().port
 await new Promise(ok=>free.close(ok))
 vite=spawn(process.execPath,[resolve(root,'web/node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port',String(port),'--strictPort'],{cwd:resolve(root,'web'),env,windowsHide:true})
 const url='http://127.0.0.1:'+port
 for(let i=0;i<70;i++){
   if(vite.exitCode!==null)throw Error('Vite exited')
   if(await fetch(url).then(r=>r.ok).catch(()=>false))break
   if(i===69)throw Error('Vite timeout')
   await delay(200)
 }
 browser=await chromium.launch({channel:'msedge',headless:true,args:['--enable-unsafe-swiftshader']})
 const page=await browser.newPage({viewport:{width:1440,height:900}})
 page.setDefaultTimeout(15000)
 const errors=[],chatCalls=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.route('**/api/**',async route=>{
   const req=route.request()
   if(req.url().includes('/api/companion/chat')){
     const body=req.postDataJSON()
     chatCalls.push(body)
     if(body.provider==='custom'){
       return route.fulfill({json:{answer:'模拟自定义提供商回答：仅收到通用文本。',source:'自定义问答 · 待核实'}})
     }
   }
   return route.fulfill({response:await route.fetch({url:apiUrl+new URL(req.url()).pathname+new URL(req.url()).search})})
 })
 await page.goto(url)
 await page.getByRole('button',{name:'医生演示',exact:true}).click()
 await page.getByRole('button',{name:'影像阅片',exact:true}).click()
 await expect(page.locator('.plate canvas')).toBeVisible()
 await page.locator('.companionLauncher').click()
 await expect(page.locator('.companionModeTag')).toContainText('内置指南')
 await page.getByRole('button',{name:'当前病例怎么样？',exact:true}).click()
 await expect(page.getByRole('log')).toContainText('160 层')
 expect(chatCalls.length).toBe(0)
 await page.getByLabel('向小脉提问').fill('怎么调窗宽窗位？')
 await page.getByRole('button',{name:'发送给小脉'}).click()
 await expect(page.getByRole('log')).toContainText('WW（窗宽）')
 expect(chatCalls.at(-1).provider).toBe('builtin')
 await page.getByLabel('小脉角色卡与接口设置').click()
 await expect(page.getByRole('dialog')).toBeVisible()
 await page.getByRole('button',{name:/研究方法/}).click()
 await expect(page.getByRole('button',{name:/研究方法/})).toHaveAttribute('aria-pressed','true')
 await delay(360)
 await page.locator('dialog').evaluate(el=>el.scrollTo(0,0))
 await page.screenshot({path:resolve(folder,'role-card.png')})
 expect(await page.locator('.companionProviders input[type=radio]').first().evaluate(el=>el.clientWidth)).toBeLessThan(20)
 await page.getByRole('radio',{name:/自定义接口/}).check()
 await page.getByLabel('自定义接口地址').fill('https://api.example.com/v1')
 await page.getByLabel('自定义模型名称').fill('mock-research')
 await page.getByLabel('自定义 API 密钥').fill('private-test-only')
 await page.getByRole('button',{name:'应用设置',exact:true}).click()
 await expect(page.getByRole('alert')).toContainText('确认')
 await page.locator('.companionConsent input').check()
 await page.getByRole('button',{name:'应用设置',exact:true}).click()
 await expect(page.getByRole('dialog')).toHaveCount(0)
 await expect(page.locator('.companionModeTag')).toContainText('自定义接口')
 await expect(page.locator('.companionMode')).toContainText('研究方法')
 const prior=chatCalls.length
 await page.getByLabel('向小脉提问').fill('当前病例怎么样？')
 await page.getByRole('button',{name:'发送给小脉'}).click()
 await expect(page.getByRole('log')).toContainText('160 层')
 expect(chatCalls.length).toBe(prior)
 await page.getByLabel('向小脉提问').fill('请解释自回归机制')
 await page.getByRole('button',{name:'发送给小脉'}).click()
 await expect(page.getByRole('log')).toContainText('仅收到通用文本')
 const sent=chatCalls.at(-1)
 expect(Object.keys(sent).sort()).toEqual(['consent','custom','provider','question','skill'])
 expect(sent).toMatchObject({question:'请解释自回归机制',provider:'custom',skill:'research',consent:true,custom:{endpoint:'https://api.example.com/v1',model:'mock-research',key:'private-test-only'}})
 expect(await page.evaluate(()=>JSON.stringify(localStorage)+JSON.stringify(sessionStorage))).not.toContain('private-test-only')
 await page.getByLabel('展开对话').click()
 await expect(page.getByRole('dialog')).toContainText('仅收到通用文本')
 await delay(360)
 await page.screenshot({path:resolve(folder,'expanded-chat.png')})
 await page.keyboard.press('Escape')
 await page.getByLabel('小脉角色卡与接口设置').click()
 await page.getByRole('button',{name:'恢复默认',exact:true}).click()
 await page.getByRole('button',{name:'应用设置',exact:true}).click()
 await expect(page.locator('.companionModeTag')).toContainText('内置指南')
 await page.getByLabel('小脉角色卡与接口设置').click()
 await page.setViewportSize({width:390,height:850})
 await delay(360)
 await page.locator('dialog').evaluate(el=>el.scrollTo(0,0))
 await page.screenshot({path:resolve(folder,'role-mobile.png')})
 expect(await page.locator('dialog').evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBeTruthy()
 expect(errors).toEqual([])
 console.log('PASS default chat, local case metadata, skills, explicit custom consent, privacy, expanded chat, mobile card',folder)
}finally{await browser?.close();vite?.kill();backend.kill()}
