import { lazy, Suspense, useState } from 'react'
import { ArrowRight, BookOpen, Box, ClipboardCheck, Clock3, FolderOpen, Layers3, LayoutDashboard, ScanLine, Search, Workflow } from 'lucide-react'
import { date, type Study } from './api'
import { Refresh, Modal } from './Controls'
const ModelStage=lazy(()=>import('./ModelStage'))

export const modules = [
  {id:'home', label:'工作总览', icon:LayoutDashboard},
  {id:'reader', label:'影像阅片', icon:ScanLine},

  {id:'library', label:'病例档案', icon:FolderOpen},
  {id:'tasks', label:'分析任务', icon:Workflow},
  {id:'reports', label:'报告中心', icon:ClipboardCheck},
  {id:'atlas', label:'解剖图谱', icon:BookOpen},
] as const
export type Module = typeof modules[number]['id']
export const stateNames = {ready:'待分析', queued:'排队中', running:'分析中', done:'已处理', failed:'失败'}
const atlas = [
  {name:'冠状动脉', en:'Coronary branches', description:'以独立的血管树示意分支和管径的变化。', file:'coronary'},
  {name:'血管与斑块', en:'Vessel cross-section', description:'剖开血管壁，观察管腔与示意斑块的空间关系。', file:'plaque'},
  {name:'CTA 影像切层', en:'Volumetric slices', description:'展示三维体数据与轴位切面的对应关系。', file:'slices'},
]
export function ModuleNav({page,change}:{page:Module;change:(p:Module)=>void}) {
  return <nav className="moduleNav" aria-label="工作模块">{modules.map(({id,label,icon:Icon})=><button key={id} aria-current={page===id?'page':undefined} onClick={()=>change(id)}><Icon/>{label}</button>)}</nav>
}
function State({item}:{item:Study}) {return <span className={'hubState '+item.status}><i/>{stateNames[item.status]}</span>}
type Props={page:Module;list:Study[];loading:boolean;refresh:()=>void;open:(id:string,report?:boolean)=>void;create:()=>void;change:(p:Module)=>void;studio:()=>void;report:(item:Study)=>React.ReactNode}
export default function DoctorHub({page,list,loading,refresh,open,create,change,studio,report}:Props) {
  const [selectedModel,setModel]=useState<(typeof atlas)[number] | null>(null)
  const [query,search]=useState('')
  const [status,filter]=useState('')
  const [order,setOrder]=useState('new')
  const [selected,select]=useState('')
  const displayed=list.filter(x=>(x.name+' '+x.id).toLowerCase().includes(query.trim().toLowerCase())&&(!status||x.status===status)).sort((a,b)=>order==='old'?a.created_at.localeCompare(b.created_at):b.created_at.localeCompare(a.created_at))
  const active=list.filter(x=>x.status==='running'||x.status==='queued')
  const reports=list.filter(x=>x.reports.length)
  const current=list.find(x=>x.id===selected)||reports[0]||list[0]
  const titles={reader:'影像阅片',home:'工作总览',library:'病例档案',tasks:'分析任务',reports:'报告中心',atlas:'解剖图谱'}
  const desc={reader:'',home:'从脱敏影像到科研复核，查看当前工作进度。',library:'查找、筛选并进入已导入的研究病例。',tasks:'查看现有分析任务的实际状态与处理进度。',reports:'管理病例的复核报告与历史版本。',atlas:'可交互的教学示意模型，不代表真实患者或检测结果。'}
  const table=(items:Study[],task=false)=><div className="hubTableWrap"><table className="hubTable"><thead><tr><th>病例</th><th>状态</th><th>{task?'处理进度':'导入时间'}</th><th>{task?'处理阶段':'影像层数'}</th><th>操作</th></tr></thead><tbody>{items.map(item=><tr key={item.id}><td><b>{item.name}</b>{item.demo&&<small>合成演示</small>}</td><td><State item={item}/></td><td>{task?<><progress max={100} value={item.progress}/><small>{item.progress}%</small></>:date(item.created_at)}</td><td>{task?<span title={item.error||''}>{item.stage||stateNames[item.status]}{item.error&&<small className="taskError">{item.error}</small>}</span>:item.meta?.depth??'—'}</td><td><button className="hubLink" onClick={()=>open(item.id)}>{task?'查看任务':'打开阅片'}<ArrowRight/></button></td></tr>)}</tbody></table>{!items.length&&<p className="hubBlank">{loading?'正在载入…':'暂无符合条件的病例'}</p>}</div>
  return <main className="hub">
    <div className="hubHeading"><div><h1>{titles[page]}</h1><p>{desc[page]}</p></div><div className="row"><Refresh label="刷新数据" busy={loading} onClick={refresh}/>{(page==='library'||page==='home')&&<button className="primary" onClick={create}>导入影像<ArrowRight/></button>}</div></div>
    {page==='home'&&<>
      <section className="hubHero"><div><p className="hubKicker">ArteryLab / Research workspace</p><h2>看见结构。<br/>理解影像。</h2><p>在统一工作流中浏览 CTA、检查体数据并记录研究复核意见。</p><button className="hubHeroButton" onClick={()=>change('reader')}>进入阅片工作台<ArrowRight/></button></div><button className="atlasHero" onPointerMove={e=>{if(e.pointerType!=="mouse"||matchMedia("(prefers-reduced-motion: reduce)").matches)return;const r=e.currentTarget.getBoundingClientRect();e.currentTarget.style.setProperty("--tilt-x",((.5-(e.clientY-r.top)/r.height)*7)+"deg");e.currentTarget.style.setProperty("--tilt-y",(((e.clientX-r.left)/r.width-.5)*9)+"deg")}} onPointerLeave={e=>{e.currentTarget.style.removeProperty("--tilt-x");e.currentTarget.style.removeProperty("--tilt-y")}} onClick={()=>change('atlas')}><img src="/atlas/coronary.webp" alt="冠脉分支三维教学示意"/><span>探索解剖图谱 <ArrowRight/></span></button></section>
      <section className="hubMetrics" aria-label="研究工作统计">{[{label:'病例总量',value:list.length,to:'library'},{label:'正在处理',value:active.length,to:'tasks'},{label:'已完成影像',value:list.filter(x=>x.status==='done').length,to:'tasks'},{label:'已有报告',value:reports.length,to:'reports'}].map(({label,value,to})=><button key={label} onClick={()=>change(to as Module)}><span>{label}<ArrowRight/></span><b>{loading?'—':value}</b></button>)}</section>
      <section className="hubSection"><div className="row"><h2 className="grow">最近的病例</h2><button className="hubLink" onClick={()=>change('library')}>查看病例档案<ArrowRight/></button></div>{table([...list].sort((a,b)=>b.created_at.localeCompare(a.created_at)).slice(0,5))}</section>
    </>}
    {(page==='library'||page==='tasks')&&<section className="hubSection">
      <div className="hubFilters"><div className="field"><Search/><input aria-label="筛选档案" placeholder="搜索病例或编号" value={query} onChange={e=>search(e.target.value)}/></div><select aria-label="筛选病例状态" value={status} onChange={e=>filter(e.target.value)}><option value="">全部状态</option>{Object.entries(stateNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select><select aria-label="排序方式" value={order} onChange={e=>setOrder(e.target.value)}><option value="new">最新导入</option><option value="old">最早导入</option></select><small>{displayed.length} 项</small></div>
      {page==='tasks'&&<div className="hubTaskSummary"><Clock3/> 当前有 {active.length} 个排队或处理中任务。正在处理时自动刷新。</div>}
      {table(displayed,page==='tasks')}
    </section>}
    {page==='reports'&&<section className="hubReportLayout"><div className="hubSection hubReportList"><h2>病例报告</h2>{list.map(item=><button key={item.id} className="hubReportItem" aria-pressed={item.id===current?.id} onClick={()=>select(item.id)}><span><b>{item.name}</b><small>{item.reports.length} 个版本 · {item.demo?'合成演示':'研究病例'}</small></span><ArrowRight/></button>)}{!list.length&&<p>还没有病例。</p>}</div><div className="hubSection hubReportDetail">{current?<><div className="row"><h2 className="grow">{current.name}</h2><button className="hubLink" onClick={()=>open(current.id,true)}>进入阅片复核<ArrowRight/></button></div>{report(current)}</>:<p>选择或导入一个病例后，可编写复核报告。</p>}</div></section>}
    {page==='atlas'&&<><section className="atlasIntro"><div><h2>心脏与冠脉结构</h2><p>旋转心脏，调整外部组织的可见范围，独立观察血管网络。</p><button className="primary" onClick={studio}>打开交互心脏模型<Box/></button></div><img src="/atlas/heart.webp" alt="三维心脏示意"/></section><section className="atlasGrid">{atlas.map(x=><article key={x.file}><img src={'/atlas/'+x.file+'.webp'} alt={x.name+'教学模型'}/><div><small>{x.en}</small><h2>{x.name}</h2><p>{x.description}</p><a className="hubLink" href={'/atlas/'+x.file+'.glb'} download>下载模型 <Layers3/></a><button className='hubLink' onClick={()=>setModel(x)}>交互查看<Box/></button></div></article>)}</section></>}
    {selectedModel&&<Modal title={selectedModel.name} close={()=>setModel(null)}><Suspense fallback={<p>载入交互引擎…</p>}><ModelStage source={"/atlas/"+selectedModel.file+".glb"}/></Suspense><p>原创教学示意，不代表真实病例。</p></Modal>}<footer className="hubFooter">ArteryLab · 科研与教学用途 · 非临床诊断工具</footer>
  </main>
}




