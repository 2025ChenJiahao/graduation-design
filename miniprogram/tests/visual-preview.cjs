// Offline layout evidence using compiled WXML output, not official-device behavior.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const compiler=require('miniprogram-compiler')
const { chromium }=require('../../web/node_modules/@playwright/test')
const src=path.resolve(__dirname,'../src'),out=path.resolve(__dirname,'../../.runtime/mini-mobile-preview')
const render=new Function('global','window',compiler.wxmlToJs(src))({},{})
const { sample }=require('../src/lib/teaching')
const { summary,layers,versions }=require('../src/lib/view')
const local=sample(),row=summary(local),volume=layers(local.meta)
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
function imageSource(s){
 if(!s || !s.startsWith('/'))return s||''
 const p=path.join(src,s),mime=s.endsWith('.png')?'png':s.endsWith('.webp')?'webp':'svg+xml'
 return 'data:image/'+mime+';base64,'+fs.readFileSync(p).toString('base64')
}
function html(n){
 if(!n)return ''
 if(typeof n!=='object')return escape(n)
 if(Array.isArray(n))return n.map(html).join('')
 const name=n.tag.replace(/^wx-/,'')
 if(name==='page')return html(n.children)
 const a=n.attr||{},children=html(n.children)
 const css=a.style||'',common=' class="'+escape(a.class||'')+'" style="'+escape(css)+'"'+(a.hidden?' hidden':'')+(a.disabled?' disabled':'')
 if(name==='image')return '<img class="'+escape(a.class||'')+'" src="'+escape(imageSource(a.src))+'" style="'+escape(css)+';object-fit:'+(a.mode==='aspectFit'?'contain':a.mode==='aspectFill'?'cover':'fill')+'"/>'
 if(name==='input')return '<input'+common+' placeholder="'+escape(a.placeholder||'')+'" value="'+escape(a.value||'')+'"/>'
 if(name==='textarea')return '<textarea'+common+' placeholder="'+escape(a.placeholder||'')+'">'+escape(a.value||'')+'</textarea>'
 if(name==='slider')return '<input type="range"'+common+' min="'+(a.min||0)+'" max="'+(a.max||100)+'" value="'+(a.value||0)+'"/>'
 if(name==='switch')return '<switch'+common+'><text>'+ (a.checked?'开':'关') +'</text></switch>'
 if(name==='button')return '<button'+common+'>'+children+'</button>'
 if(name==='label')return '<label'+common+'>'+children+'</label>'
 if(name==='text')return '<text'+common+'>'+children+'</text>'
 return '<'+name+common+'>'+children+'</'+name+'>'
}
const cleanCSS=raw=>raw.replace(/(-?\d+(?:\.\d+)?)rpx/g,(_,n)=>Number(n)*390/750+'px').replace(/(^|[\s,>])page(?=[\s,{:.#>])/g,'$1body').replace(/(^|[\s,>])image(?=[\s,{:.#>])/g,'$1img')
const get=(page,data)=>{let spec;global.Page=x=>spec=x;require(path.join(src,page+'.js'));return {...spec.data,...data}}
async function run(){
 fs.mkdirSync(out,{recursive:true})
 const browser=await chromium.launch({channel:'msedge',headless:true})
 try {
  const page=await browser.newPage({viewport:{width:390,height:844},deviceScaleFactor:1,reducedMotion:'reduce'})
  const spec=[
   ['pages/login/index','login',{}],
   ['pages/cases/index','cases',{loaded:true,loading:false,username:'离线教学',offline:true,total:1,pending:0,reportReady:1,rows:[row]}],
   ['pages/detail/index','detail',{row,volume,index:volume.center,frameLoaded:true,frames:[{ticket:1,src:'/teaching/section-'+volume.center+'.png'}],boxes:volume.boxes,report:versions(local)[0],captions:versions(local).map(r=>r.caption)}],
   ['pages/assistant/index','assistant',{offline:true,messages:[{role:'bot',text:'CTA 切片需要按空间位置和体素间距组成三维体数据。',source:'离线内置科研指南',key:'one'}]}]
  ]
  for(const [name,title,data] of spec){
    const css=cleanCSS(fs.readFileSync(path.join(src,'app.wxss'),'utf8')+'\n'+fs.readFileSync(path.join(src,name+'.wxss'),'utf8'))
    await page.setContent('<meta charset="utf-8"><style>html,body{margin:0;min-height:100%;}view,scroll-view,picker,block{display:block}text{display:inline}button,input,textarea{font:inherit;color:inherit;border:0}input,textarea{outline:0;min-width:0}input[type=range]{accent-color:#235b56;min-width:10px}scroll-view{overflow-x:auto;scrollbar-width:none}img{display:inline-block}switch{display:inline-block;border-radius:50px;background:#e5eee8;color:#235b56;padding:4px 10px}*[hidden]{display:none!important}'+css+'</style>'+html(render(name+'.wxml')(get(name,data))))
    await page.evaluate(()=>document.fonts.ready)
    const horizontal=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)
    assert.ok(horizontal,title+' has horizontal overflow')
    await page.screenshot({path:path.join(out,title+'.png'),fullPage:true})
   }
   console.log('PASS compiled WXML offline visual preview',out)
 } finally {await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
