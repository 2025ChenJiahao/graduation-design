import { chromium } from '@playwright/test'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({ channel: 'msedge', headless: true, args:['--enable-unsafe-swiftshader'] })
try {
  const page = await browser.newPage({ viewport: {width: 500, height: 500}, reducedMotion:'reduce' })
  await page.goto('http://127.0.0.1:8765/')
  await page.addStyleTag({content:`
    :root, body, .login, .cover {background:transparent!important}
    .access,.modelControls,.brand,.coverCaption,.login:before {display:none!important}
    .specimen.live {position:fixed;inset:0}
  `})
  await page.locator('.live canvas').waitFor()
  await page.waitForTimeout(750)
  await page.screenshot({omitBackground:true,path:fileURLToPath(new URL('../../miniprogram/src/assets/heart.png',import.meta.url))})
} finally {
  await browser.close()
}
