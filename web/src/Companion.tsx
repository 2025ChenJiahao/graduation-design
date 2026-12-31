import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react'
const Scout3D=lazy(()=>import('./Scout3D'))
import { BookOpen, ChevronDown, ChevronUp, Expand, Layers3, ListChecks, ScanLine, Send, Settings2, Sparkles } from 'lucide-react'
import { request, type Study } from './api'
import { Modal } from './Controls'
import './companion.css'

type Entry = { role:'guide'|'user'; text:string; source?:string }
type Skill='auto'|'workflow'|'imaging'|'research'|'review'
type Provider='builtin'|'local'|'custom'
type Custom={endpoint:string;model:string;key:string;consent:boolean}
type Config={provider:Provider;custom:Custom}
const defaultConfig=():Config=>({provider:'builtin',custom:{endpoint:'',model:'',key:'',consent:false}})
const welcome:Entry={role:'guide',text:'你好，我是小脉。阅片时有操作疑问，或者想了解当前病例资料、研究方法，都可以问我。\n我的内置技能不需要配置接口。',source:'小脉 · 冠脉科研观察员'}
const skillCards=[
 {id:'auto' as const,name:'自动选择',short:'自动匹配',icon:Sparkles,desc:'按问题自动调用合适的科研知识与工作站指南。',questions:['当前病例怎么样？','怎样看三维重建？','怎么调窗宽窗位？']},
 {id:'workflow' as const,name:'流程导航',short:'流程导航',icon:ListChecks,desc:'CTA 序列导入、分析任务、切片定位、常用快捷键。',questions:['CTA 完整处理流程？','如何导入 DICOM？','有哪些阅片快捷键？']},
 {id:'imaging' as const,name:'影像探索',short:'影像探索',icon:ScanLine,desc:'窗宽窗位、分割与检测、三维重建、冠脉拉直。',questions:['分割与检测有什么区别？','怎么调窗宽窗位？','冠脉拉直如何复核？']},
 {id:'research' as const,name:'研究方法',short:'研究方法',icon:Layers3,desc:'患者级划分、三类标注、实验复现、评价指标与局限。',questions:['如何复现论文实验？','三类斑块标签是什么？','怎样计算评价指标？']},
 {id:'review' as const,name:'复核记录',short:'复核记录',icon:BookOpen,desc:'检查当前研究状态、证据局限及报告版本。',questions:['当前病例怎么样？','报告怎样保存？','候选框可以直接视为结论吗？']},
]
const providers:{id:Provider;name:string;desc:string}[]=[
 {id:'builtin',name:'内置指南',desc:'默认推荐 · 快速响应，无需密钥，已知工作站问题有依据。'},
 {id:'local',name:'本机问答',desc:'已知问题优先内置；其它问题尝试本机模型，超时即回退。'},
 {id:'custom',name:'自定义接口',desc:'已知问题优先内置；其它通用问题可使用你配置的兼容接口。'},
]
const status={ready:'待分析',queued:'正在排队',running:'正在分析',done:'影像处理完成',failed:'处理失败'}
const unavailable='暂时无法连接小脉服务：先确认工作站后台正在运行。你可以在阅片区检查轴位、分割及候选框，使用解剖图谱了解教学结构；报告应由人工复核后保存。'

/** Case information never leaves the current browser context. */
function currentCaseAnswer(q:string,item?:Study):string|null {
 if(/诊断|确诊|用药|药物|治疗|病情|有没有病|严重吗|有没有斑块|是否.*病|是不是.*病|心梗|狭窄程度/.test(q))
  return '我不能从这张图判断疾病、严重程度或提供治疗建议。现有结果仅供科研教学；候选框需要人工结合原始影像复核。'
 const aboutCase=/当前(病例|影像|病历|数据|任务)|这个(病例|影像|病历)|本(病例|影像)|多少层|多少切片|当前.*间距|这张图/.test(q)
 if(!aboutCase)return null
 if(!item)return '还没有选择病例。可以从病例库选择已有记录，或者导入一个已脱敏的 CTA 序列。'
 const meta=item.meta
 const facts=meta?meta.depth+' 层，层间距 '+Number(meta.spacing[2].toFixed(2))+' mm':'暂时没有可读取的影像元数据'
 const pipeline=meta?.pipeline
 const detection=meta?(item.demo||pipeline?.detection==='synthetic'?meta.boxes.length+' 个合成演示标记':
  pipeline?.detection==='exploratory'?String(pipeline.exploratory_total??meta.exploratory?.length??0)+' 个切片级规则密度信号（高/中/低密度；未验证、无置信度，不是病变数量或斑块类别）'+(pipeline.exploratory_truncated?'，列表仅显示部分信号':'')+'。尚未运行检测权重':
  meta.evaluated?meta.boxes.length+' 个检测候选框，权重已运行但不代表独立真实验证':'未运行适配检测权重，不等同于阴性'):'尚无检测结果'
 const segmentation=pipeline?.segmentation==='heuristic'?'规则分割（未独立验证）':pipeline?.segmentation==='synthetic'?'合成体模分割':'暂无明确分割流程信息'
 return '当前病例：'+status[item.status]+'（'+item.progress+'%）。\n影像：'+facts+'。\n分割：'+segmentation+'。\n检测：'+detection+'。\n'+
  (item.demo?'这是合成体模，仅用于验证流程。': '请结合原始切片核对分割和候选结果。当前系统仅供科研教学。')
}

export default function Companion({item}:{item?:Study}){
 const [open,setOpen]=useState(false)
 const [pane,setPane]=useState<'profile'|'model'|'chat'|null>(null)
 const [skill,setSkill]=useState<Skill>('auto')
 const [config,setConfig]=useState<Config>(defaultConfig)
 const [draft,setDraft]=useState<Config>(defaultConfig)
 const [configError,configWarn]=useState('')
 const [entries,setEntries]=useState<Entry[]>([welcome])
 const [question,edit]=useState('')
 const [busy,wait]=useState(false)
 const scroll=useRef<HTMLDivElement>(null)
 const requestId=useRef(0)
 const controller=useRef<AbortController|null>(null)
 const activeSkill=skillCards.find(s=>s.id===skill)!
 const provider=providers.find(p=>p.id===config.provider)!
 useEffect(()=>{if(open||pane==='chat')scroll.current?.scrollTo({top:scroll.current.scrollHeight,behavior:'instant'})},[entries,busy,open,pane])
 useEffect(()=>{requestId.current++;controller.current?.abort();setEntries([welcome]);wait(false);edit('')},[item?.id])
 useEffect(()=>()=>{requestId.current++;controller.current?.abort()},[])
 function showProfile(){
  setDraft({provider:config.provider,custom:{...config.custom}})
  configWarn('');setPane('profile')
 }
 function apply(e:FormEvent){
  e.preventDefault()
  if(draft.provider==='custom'){
   if(!window.isSecureContext){configWarn('仅本机或 HTTPS 安全页面可使用自定义接口。');return}
   const {endpoint,model,key,consent}=draft.custom
   try{
    const u=new URL(endpoint.trim())
    if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash||(u.port&&u.port!=='443'))throw Error()
   }catch{configWarn('请输入公开 HTTPS 接口地址，不含查询参数或登录信息。');return}
   if(!model.trim()||!key.trim()||!consent){configWarn('请填写模型、密钥并确认仅发送通用文本。');return}
   setConfig({provider:'custom',custom:{endpoint:endpoint.trim(),model:model.trim(),key,consent}})
  } else setConfig({provider:draft.provider,custom:defaultConfig().custom})
  setDraft(defaultConfig());configWarn('');setPane(null)
 }
 async function ask(text:string){
  const q=text.trim().slice(0,500)
  if(!q||busy)return
  edit('');setEntries(old=>[...old.slice(-18),{role:'user',text:q}])
  const answer=currentCaseAnswer(q,item)
  if(answer){setEntries(old=>[...old,{role:'guide',text:answer,source:'当前阅片界面 · 本地'}]);return}
  const id=++requestId.current;wait(true)
  controller.current?.abort()
  const ctrl=new AbortController()
  controller.current=ctrl
  const timeout=window.setTimeout(()=>ctrl.abort(),10000)
  const body={question:q,skill,provider:config.provider,...(config.provider==='custom'?{
   custom:{endpoint:config.custom.endpoint,model:config.custom.model,key:config.custom.key},consent:config.custom.consent
  }:{})}
  try{
   const response=await request('/companion/chat','POST',body,ctrl.signal)
   const reply=await response.json() as {answer:string;source:string}
   if(id===requestId.current)setEntries(old=>[...old,{role:'guide',text:reply.answer,source:reply.source}])
  }catch{
   if(id===requestId.current)setEntries(old=>[...old,{role:'guide',text:unavailable,source:'工作站内置提示'}])
  }finally{
   window.clearTimeout(timeout)
   if(id===requestId.current){wait(false);controller.current=null}
  }
 }
 function submit(e:FormEvent){e.preventDefault();void ask(question)}
 const chat=<>
   <div className="companionMode"><span className="companionModeTag"><i/>{provider.name}</span><span>{activeSkill.short}</span><button type="button" className="companionTool" aria-label="小脉角色卡与接口设置" onClick={showProfile}><Settings2/></button>{pane!=='chat'&&<button type="button" className="companionTool" aria-label="展开对话" onClick={()=>setPane('chat')}><Expand/></button>}</div>
   <div className="companionMessages" ref={scroll} role="log" aria-live="polite" aria-label="小脉对话">
    {entries.map((entry,i)=><div key={i} className={'companionMessage '+entry.role}><p>{entry.text}</p>{entry.source&&<small>{entry.source}</small>}</div>)}
    {busy&&<div className="companionMessage guide" role="status">正在查找依据…</div>}
   </div>
   <div className="companionSuggestions">{activeSkill.questions.map(q=><button key={q} disabled={busy} onClick={()=>void ask(q)}><Sparkles/>{q}</button>)}</div>
   <form className="companionForm" onSubmit={submit}><input aria-label="向小脉提问" placeholder="问问小脉…" maxLength={500} value={question} onChange={e=>edit(e.target.value)}/><button disabled={busy||!question.trim()} aria-label="发送给小脉"><Send/></button></form>
   <div className="companionNotice">科研与工作站帮助，不用于医学诊断；模型回答可能有误。<button type="button" className="scoutInspectLink" onClick={()=>setPane('model')}>角色形象</button></div>
  </>
 return <section className={'companion'+(open?' companionOpen':'')} aria-label="小脉陪伴助手">
  <button className="companionLauncher" onClick={()=>setOpen(x=>!x)} aria-expanded={open} aria-controls="pulse-companion-chat">
   <Suspense fallback={<span className="scout3d"><img src="/exhibit/xiaomai.png" className="scoutPoster" alt=""/></span>}><Scout3D active={open} thinking={busy}/></Suspense><span className="companionLabel"><strong>小脉</strong><small>{open?'冠脉科研观察员':'阅片陪伴 · 点我问问'}</small></span>{open?<ChevronDown/>:<ChevronUp/>}
  </button>
  {open&&pane!=='chat'&&<div className="companionChat" id="pulse-companion-chat">{chat}</div>}
  {pane==='chat'&&<Modal title="与小脉对话" close={()=>setPane(null)} wide><div className="companionExpanded" id="pulse-companion-chat">{chat}</div></Modal>}
  {pane==='profile'&&<Modal title="小脉 · 角色与技能" close={()=>{setDraft(defaultConfig());setPane(null)}} wide>
   <div className="companionCard">
    <div className="companionBio"><img src="/exhibit/xiaomai.png" alt="小脉科教助手形象"/><div><p className="companionEyebrow">ARTERYLAB / RESEARCH SCOUT</p><h3>小脉 · 冠脉科研观察员</h3><p>友好、可靠、有依据。擅长解释实际操作与研究方法，不作患者诊断，不编造病例结果。</p><span>角色约束：真实 · 脱敏 · 可复核</span></div></div>
    <h4>技能卡 <small>选择后会更新常用问题与问答方向</small></h4>
    <div className="companionSkills" role="group" aria-label="选择小脉技能">{skillCards.map(({id,name,icon:Icon,desc})=><button key={id} type="button" aria-pressed={skill===id} onClick={()=>setSkill(id)}><Icon/><span><strong>{name}</strong><small>{desc}</small></span>{skill===id&&<i aria-label="已启用"/>}</button>)}</div>
    <form onSubmit={apply} className="companionSettings">
     <h4>回答来源 <small>仅影响内置指南未覆盖的问题</small></h4>
     <div role="radiogroup" aria-label="回答来源" className="companionProviders">{providers.map(p=><label key={p.id} className={draft.provider===p.id?'selected':''}><input type="radio" name="provider" value={p.id} checked={draft.provider===p.id} onChange={()=>{setDraft(d=>({...d,provider:p.id}));configWarn('')}}/><span><strong>{p.name}</strong><small>{p.desc}</small></span></label>)}</div>
     {draft.provider==='custom'&&<div className="companionCustom">
       <p>支持公开 HTTPS 的 OpenAI 兼容对话接口。不会自动发送病例资料、原始影像、报告或聊天历史。</p>
       <label>接口地址<input value={draft.custom.endpoint} onChange={e=>setDraft(d=>({...d,custom:{...d.custom,endpoint:e.target.value}}))} placeholder="https://api.example.com/v1" type="url" name="companion-endpoint" aria-label="自定义接口地址" autoComplete="off" maxLength={300}/></label>
       <label>模型名称<input value={draft.custom.model} onChange={e=>setDraft(d=>({...d,custom:{...d.custom,model:e.target.value}}))} placeholder="输入提供商的模型名称" aria-label="自定义模型名称" autoComplete="off" maxLength={150}/></label>
       <label>API 密钥<input value={draft.custom.key} onChange={e=>setDraft(d=>({...d,custom:{...d.custom,key:e.target.value}}))} placeholder="输入你的接口密钥" type="password" aria-label="自定义 API 密钥" autoComplete="new-password" maxLength={2048}/></label>
       <label className="companionConsent"><input type="checkbox" checked={draft.custom.consent} onChange={e=>setDraft(d=>({...d,custom:{...d.custom,consent:e.target.checked}}))}/><span>我同意将手动输入的通用问题发送到上述接口，不输入姓名、病历编号、身份信息、病例内容或其它密钥。设置仅在当前阅片页面内存中有效，不保存密钥。</span></label>
      </div>}
     {configError&&<p className="error" role="alert">{configError}</p>}
     <div className="companionSettingsActions"><button type="button" className="outlineButton" onClick={()=>{setConfig(defaultConfig());setDraft(defaultConfig());configWarn('')}}>恢复默认</button><button className="primary" type="submit">应用设置</button></div>
    </form>
   </div>
  </Modal>}
  {pane==='model'&&<Modal title="小脉 · 冠脉观察员" close={()=>setPane(null)}><div className="scoutShowcase"><Suspense fallback={<img src="/exhibit/xiaomai.png" alt="小脉的三维形象"/>}><Scout3D active inspect/></Suspense><div className="scoutShowcaseCaption"><strong>陶瓷冠脉观察员</strong><small>拖动旋转模型 · 方向键可旋转 · Home 复位</small></div></div></Modal>}
 </section>
}
