import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowUpFromLine, ArrowUpRight, PanelLeftOpen, PanelLeftClose, ScanSearch, ScanLine, ChevronRight, CircleCheck, CirclePlay, ClipboardPenLine, Crosshair, FileText, FlaskConical, FolderOpen, History, Plus, Printer, Search } from 'lucide-react'
import { api, date, message, type Study } from './api'
import { Confirm, Modal, Refresh, Switcher } from './Controls'
import { Preview, Thumb, useMesh } from './Preview'
import Viewer from './Viewer'
import DoctorHub, { ModuleNav, type Module } from './DoctorHub'

const names = { ready:'待分析', queued:'排队中', running:'分析中', done:'已处理', failed:'失败' }
const running = (item: Study) => ['queued','running'].includes(item.status)

function ImportCase({ onClose, created }: { onClose:()=>void; created:(item:Study)=>void }) {
  const [busy, wait] = useState(false)
  const [error, warn] = useState('')
  async function upload(event?: FormEvent<HTMLFormElement>) {
    event?.preventDefault()
    wait(true)
    warn('')
    try {
      const result = event ? await api<Study>('/cases','POST',new FormData(event.currentTarget)) :
        await api<Study>('/demo','POST')
      created(result)
      onClose()
    } catch (err) { warn(message(err)) }
    finally { wait(false) }
  }
  return <Modal title="导入影像" close={onClose} busy={busy}>
    <form onSubmit={upload}>
      <label>脱敏病例编号<input name="name" placeholder="例如 CTA-001" required maxLength={128}/></label>
      <label>影像文件<input name="files" type="file" multiple required/></label>
      <small>单个 NIfTI 或同一序列的多张 DICOM，合计不超过 1 GiB。请提前移除身份信息。</small>
      <label className="row"><input type="checkbox" required/>影像已脱敏并获授权用于研究</label>
      {error && <div className="error">{error}</div>}
      <button disabled={busy} className="primary w-full"><ArrowUpFromLine/>{busy?'处理中…':'确认导入'}</button>
      <button className="outlineButton w-full mt-3" type="button" disabled={busy} onClick={()=>upload()}><FlaskConical/>创建合成演示病例</button>
    </form>
  </Modal>
}

function Reports({ item, update }: {item: Study; update:(item:Study)=>void}) {
  const [text, edit] = useState('')
  const [busy, wait] = useState(false)
  const [error, warn] = useState('')
  const [selected, choose] = useState(0)
  const versions = [...item.reports].sort((first,second)=>second.version-first.version)
  const current = versions.find(report=>report.version===selected)
  async function save() {
    wait(true)
    warn('')
    try {
      const result = await api<Study>('/cases/'+item.id+'/reports','POST',{content:text.trim()})
      update(result)
      choose(Math.max(...result.reports.map(report=>report.version)))
      edit('')
    } catch (err) {warn(message(err))}
    finally { wait(false) }
  }
  return <div className="review">
    <div className="row"><h3 className="grow">复核报告</h3>
      <button className="link" onClick={()=>choose(0)}><Plus/>新版本</button>
    </div>
    <div className="hint">{item.demo?'合成演示 · 仅供流程验证':item.meta?.evaluated?'研究用途 · 请人工复核':'斑块检测未评估'}</div>
    {current ? <article className="report" key={current.version}>
      <h3>{item.name} · V{current.version}</h3>
      <small>{new Date(current.created_at).toLocaleString('zh-CN')} · 仅供科研 · {item.demo?'合成演示':current.model || '未评估'}{!current.current && ' · 早期分析结果'}</small>
      <p>{current.content}</p>
      <button className="outlineButton w-full" onClick={()=>window.print()}><Printer/>打印 / 导出 PDF</button>
      <button className="link mt-3" onClick={()=>{edit(current.content);choose(0)}}>基于此版本编辑</button>
    </article> : <>
      <textarea aria-label="复核意见" maxLength={49000} value={text} onChange={event=>edit(event.target.value)}
        placeholder="记录影像所见、复核意见及分析局限…"/>
      {error && <div className="error">{error}</div>}
      <button className="primary w-full" onClick={save} disabled={busy||!text.trim()||item.status!=='done'}><CircleCheck/>保存复核版本</button>
    </>}
    <h4><History/>历史版本</h4>
    {!versions.length && <small>暂无已保存的报告</small>}
    {versions.map(report=><button className="result" aria-pressed={selected===report.version} key={report.version} onClick={()=>choose(report.version)}>
      <b>V{report.version}</b><span className="grow">{date(report.created_at)}</span><ChevronRight/>
    </button>)}
  </div>
}

function Workspace({ item, update, collapsed, toggle, initialReport=false }: {item:Study; update:(item:Study)=>void;collapsed:boolean; toggle:()=>void;initialReport?:boolean}) {
  const [view, switchView] = useState(0)
  const [index, jump] = useState<number|null>(null)
  const [reports, open] = useState(initialReport)
  const [busy, wait] = useState(false)
  const [confirm, ask] = useState(false)
  const [error, warn] = useState('')
  const panel=useRef<HTMLElement>(null)
  const info=useRef<HTMLDivElement>(null)
  const meta = item.meta
  const slice = index ?? meta?.center ?? 0
  const {mesh,error:meshError}=useMesh(item.id,!!meta)
  function focusPane(target:HTMLElement|null) {
    if(matchMedia('(max-width: 900px)').matches)
      target?.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
  }
  function resultView(mode:number,position?:number) {
    if(position!==undefined) jump(position)
    switchView(mode)
    focusPane(info.current)
  }
  function showReports(value:boolean) {
    open(value)
    panel.current?.scrollTo(0,0)
  }
  async function analyze() {
    ask(false)
    wait(true)
    warn('')
    try {
      const result = await api<Study>('/cases/'+item.id+'/analyze','POST')
      jump(null)
      switchView(0)
      showReports(false)
      update(result)
    } catch(err){ warn(message(err)) }
    finally {wait(false)}
  }
  return <div className="workspace">
    <div className="studyHead" ref={info}>
      <button className="iconBtn fold" title={collapsed?'展开病例库':'收起病例库'} onClick={toggle}>{collapsed?<PanelLeftOpen/>:<PanelLeftClose/>}</button>
      <div className="studyName"><small className="readerCrumb">影像阅片　 /　 当前病例</small>
        <div className="row"><h2 title={item.name} className="truncate">{item.name}</h2>{item.demo&&<em>合成演示</em>}</div>
        <small>CTA <i/>{date(item.created_at)} <i/>{item.id.slice(0,8)}</small>
      </div>
      {!item.demo && <button disabled={busy||running(item)} onClick={()=>item.status==='done'?ask(true):analyze()} className="outlineButton">
        <CirclePlay/>{running(item)?'处理中':item.status==='done'?'重新分析':'开始分析'}
      </button>}
      <button className="primary" onClick={()=>{showReports(!reports);focusPane(panel.current)}}>{reports?<><Crosshair/>分析结果</>:<><ClipboardPenLine/>复核报告</>}</button>
    </div>
    {error && <div className="error" role="alert">{error}</div>}
    <div className="reading">
      {meta ? <Viewer {...{id:item.id,meta,slice,jump,view,switchView,demo:item.demo,mesh,meshError}}/> :
        <div className="viewer placeholder">
          <div className={'targetIcon'+(running(item)?' pending':'')}><ScanLine size={38}/></div>
          <h2>{names[item.status]}</h2>
          <p>{item.error || item.stage || '点击开始分析以生成影像视图'}</p>
          {running(item) && <progress value={item.progress} max={100}/>}
        </div>}
      <aside className="panel" ref={panel}>
        <Switcher label="复核面板" choices={[{title:'分析结果',icon:Crosshair},{title:'报告',icon:FileText,count:item.reports.length}]} selected={Number(reports)} select={index=>showReports(!!index)}/>
        <div hidden={!reports}><Reports item={item} update={update}/></div>
        {!reports && <div className="review">
          <div className="row statusLine"><span className={'dot '+item.status}/><h3 className="grow">{item.status==='done'?'影像处理完成':names[item.status]}</h3><b>{item.progress}%</b></div>
          <progress aria-label="影像处理进度" value={item.progress} max={100}/>
          {!meta && <small>{item.stage}</small>}
          {item.error && <div className="error">{item.error}</div>}
          {meta && item.status==='failed' && <div className="error">当前显示上一次成功的分析，重试后请再次复核。</div>}
          {meta && <>
            <Preview {...{mesh,error:meshError,id:item.id,slice,volume:view===1,open:()=>resultView(view===1?0:1)}}/>
            <dl className="meta"><dt>影像层数</dt><dd>{meta.depth} 层</dd><dt>体素间距</dt><dd>{meta.spacing.map(value=>Number(value.toFixed(2))).join(' × ')} mm</dd>
            <dt>检测模型</dt><dd>{meta.model || '未启用'}</dd></dl>
            <h3 className="row"><ScanSearch/>{item.demo?'演示标记':'斑块候选'} <span className="count">{meta.boxes.length}</span></h3>
            <p className="hint">{item.demo?'合成体模与预设标记，仅演示定位流程。':meta.evaluated?'候选框为模型输出，请结合原图复核。':'斑块未评估，当前仅展示影像处理结果。'}</p>
            {!item.demo && <small>分割采用研究基线，需核对目标血管与中心线。</small>}
            {meta.boxes.map((box,position)=>
              <button className="result finding" key={position} aria-pressed={!view && slice===box.slice} onClick={()=>resultView(0,box.slice)}>
                <span className="number">{position+1}</span>
                <span className="grow"><b>{box.label}</b><small className="block">第 {box.slice+1} 层</small></span>
                {!item.demo && <b>{(box.confidence*100).toFixed(1)}%</b>}<ChevronRight/>
              </button>)}
            {meta.evaluated && !meta.boxes.length && <p>模型未输出候选框</p>}
          </>}
        </div>}
      </aside>
    </div>
    {confirm && <Confirm title="重新分析影像" action="确认分析" close={()=>ask(false)} accept={analyze}>重新分析将替换当前影像结果，保留已保存的报告。请先保存需要保留的复核意见。</Confirm>}
  </div>
}

export default function Doctor({studio}:{studio:()=>void}) {
  const [page, change] = useState<Module>('home')
  const [initialReport,setInitialReport] = useState(false)
  const [list, setList] = useState<Study[]>([])
  const [active, select] = useState('')
  const [search, filter] = useState('')
  const [status, byStatus] = useState(0)
  const [modal, show] = useState(false)
  const [collapsed, fold]=useState(false)
  const [error, warn] = useState('')
  const [loading, wait] = useState(true)
  const revision = useRef(0)
  const current = list.find(item=>item.id===active) ?? list[0]
  function update(result: Study) {
    revision.current++
    wait(false)
    setList(items=>items.some(item=>item.id===result.id) ? items.map(item=>item.id===result.id?result:item) : [result,...items])
  }
  async function load() {
    const version = ++revision.current
    try {
      const result = await api<Study[]>('/cases')
      if (version===revision.current) {setList(result); warn('')}
    } catch (err) {if(version===revision.current)warn(message(err))}
    finally {if(version===revision.current)wait(false)}
  }
  useEffect(()=>{void load()},[])
  const polling = list.some(running)
  useEffect(()=>{
    if(!polling) return
    const interval = window.setInterval(load,1800)
    return ()=>window.clearInterval(interval)
  },[polling])
  const results = list.filter(item=>(item.name+' '+item.id).toLowerCase().includes(search.trim().toLowerCase())
    && (!status || (status===1 ? item.status!=='done' : item.status==='done')))
  return <div className={page==='reader'?'readerShell':'hubShell'}><ModuleNav page={page} change={p=>{setInitialReport(false);change(p)}}/>
    {page !== 'reader'&&error&&<div className="hubAlert error" role="alert">{error}</div>}
    {page !== 'reader' ? <DoctorHub key={page} page={page} list={list} loading={loading} refresh={()=>{wait(true);void load()}} open={(id,report=false)=>{select(id);filter('');byStatus(0);setInitialReport(report);change('reader')}} create={()=>show(true)} change={change} studio={studio} report={item=><Reports key={item.id} item={item} update={update}/>}/> : <main className={'doctor'+(collapsed?' folded':'')}>
    <nav className="caseNav" aria-label="病例库">
      <div className="navTitle row"><h3 className="row grow"><FolderOpen/>病例库<span className="count">{list.length}</span></h3>
        <Refresh label="刷新病例" busy={loading} onClick={()=>{wait(true);void load()}}/>
        <button className="iconBtn add" title="导入影像" onClick={()=>show(true)}><Plus/></button>
      </div>
      <div className="field"><Search/><input placeholder="搜索病例或编号" type="search" aria-label="搜索病例" value={search} onChange={event=>filter(event.target.value)}/></div>
      <Switcher label="病例状态" choices={[{title:'全部'},{title:'未完成'},{title:'已处理'}]} selected={status} select={byStatus}/>
      {error && <div className="error">{error}</div>}
      <div className="caseList">
        {results.map(item=><button key={item.id} className="case" aria-pressed={item.id===current?.id} onClick={()=>select(item.id)}>
          <Thumb id={item.id} slice={item.meta?.center}/>
          <span className="caseInfo"><b title={item.name}>{item.name}</b>
          <small><i className={'dot '+item.status}/>{names[item.status]}<span>{item.meta?item.meta.depth+' 层':date(item.created_at)}</span></small></span>
        </button>)}
        {!results.length && !loading && <small>{list.length?'没有匹配病例':'暂无病例'}</small>}
      </div>
      <button className="studioTile" aria-label="心脏示意" onClick={studio}><span>心脏示意<ArrowUpRight/></span><small>交互式 3D 模型</small></button>
      <button className="outlineButton" onClick={()=>show(true)}><ArrowUpFromLine/>导入影像</button>
    </nav>
    {current ? <Workspace key={current.id} item={current} update={update} collapsed={collapsed} toggle={()=>fold(!collapsed)} initialReport={initialReport}/> :
      <div className="empty"><FolderOpen size={40}/>{loading?'载入病例中…':'请导入脱敏影像或创建演示病例'}</div>}
  </main>}
    {modal && <ImportCase onClose={()=>show(false)} created={item=>{update(item);select(item.id);filter('');byStatus(0);change('reader')}}/>}
  </div>
}


