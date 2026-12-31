import { memo, useEffect, useRef, useState, type FormEvent } from 'react'
import { Activity, ArrowUpRight, Boxes, Check, CircleAlert, CircleCheck, CircuitBoard, Clock3, FileCheck2, FolderOpen, ListChecks, LogIn, LogOut, Search, ShieldCheck, Stethoscope, UserPlus, Users, Workflow } from 'lucide-react'
import { api, date, message, type User } from './api'
import { Confirm, Modal, Refresh, useActiveNav } from './Controls'

type Stats = { cases:number; running:number; failed:number }
type Model = { name:string; active:boolean }
type Log = { created_at:string; username:string; action:string; detail:string }
type Operation = { kind:'user'; person:User } | { kind:'model'; name:string }

const tabs=[{title:'账号权限',icon:Users},{title:'模型管理',icon:CircuitBoard},{title:'操作日志',icon:ListChecks},{title:'任务监控',icon:Workflow}]
const actionTitles:Record<string,string>={
  'login':'登录系统', 'login.failed':'登录失败', 'logout':'退出系统', 'user.enable':'启用账号', 'user.disable':'停用账号', 'user.create':'创建账号',
  'model.select':'切换模型配置','report.save':'保存复核报告','case.upload':'导入影像','analysis.done':'完成影像分析',
  'analysis.failed':'影像分析失败','analysis.interrupted':'任务中断','analysis.queued':'提交分析任务',
  'demo.seed':'初始化演示病例','demo.create':'创建演示病例'
}

const Flow=memo(function Flow(){
  const paths=Array.from({length:46},(_,i)=>{
    const t=i/45
    return 'M-10 '+(155+54*t)+' C170 '+(168-240*t)+' 206 '+(308-135*t)+' 360 '+(140+37*t)+' S610 '+(-135+450*t)+' 835 '+(89-95*t)
  })
  return <svg aria-hidden="true" className="flow" viewBox="0 0 800 260" preserveAspectRatio="none" fill="none">
    <defs>
      <linearGradient id="current">
        <stop stopColor="#56e7d2" stopOpacity="0"/>
        <stop offset=".32" stopColor="#48dacf" stopOpacity=".72"/>
        <stop offset=".61" stopColor="#57caff"/>
        <stop offset=".89" stopColor="#7cf6df"/>
        <stop offset="1" stopColor="#3f9cdc" stopOpacity=".14"/>
      </linearGradient>
    </defs>
    {paths.map((d,i)=><path key={i} d={d} stroke="url(#current)" strokeOpacity={.22+.36*Math.abs(i-23)/23} strokeWidth=".82"/>)}
    {paths.filter((_,i)=>i%9===0).map((d,i)=><path key={i} className="current" d={d} pathLength={100} stroke={i===2?'#ffc47b':'#90ffea'} strokeWidth="1.6" strokeDasharray="3 97" style={{animationDelay:-i*1.53+'s'}}/>)}
  </svg>
})

function Overview({stats,enabled,time,refresh,busy,studio,tab}:{
  stats?:Stats;enabled:number;time:string;refresh:()=>void;busy:boolean;studio:()=>void;tab:number
}){
  const data=[
    {title:'病例总量',value:stats?.cases,icon:FolderOpen},
    {title:'处理中',value:stats?.running,icon:Workflow},
    {title:'处理失败',value:stats?.failed,icon:CircleAlert},
    {title:'启用账号',value:stats?enabled:undefined,icon:Users}
  ]
  return <section className="overview">
    <Flow/>
    <div className="adminStudioArt" aria-hidden="true"><img src={'/exhibit/studio-'+(['access','engine','audit','monitor'][tab])+'.webp'} alt=""/></div>
    <button className="adminStudioLink" title="心脏交互示意" onClick={studio}><Activity/>心脏示意 <ArrowUpRight/></button>
    <div className="row"><h1>运行概览</h1>
      <Refresh label="刷新" busy={busy} onClick={refresh}/>
      <small aria-live="polite">{busy?'正在更新…':time && '更新于 '+time}</small>
    </div>
    <dl className="metrics">{data.map(({title,value,icon:Icon})=><div key={title}>
      <dt><Icon/>{title}</dt><dd key={value}>{value??'—'}</dd>
    </div>)}</dl>
  </section>
}

function ActivityFeed({logs,open}:{logs:Log[];open:()=>void}){
  return <aside className="feed surface">
    <div className="row"><h3 className="row grow"><Activity/>近期操作</h3><button className="link" onClick={open}>查看全部<ArrowUpRight/></button></div>
    {!logs.length && <p className="blank">暂无操作记录</p>}
    <ol>{logs.slice(0,5).map((entry,index)=>{
      const Icon=entry.action==='login'?LogIn:entry.action==='logout'?LogOut:entry.action.startsWith('user.')?Users:entry.action.startsWith('model.')?CircuitBoard:entry.action==='report.save'?FileCheck2:Boxes
      return <li key={entry.created_at+index}>
        <span className={'eventIcon '+(entry.action==='logout'?'exit':'')}><Icon/></span>
        <div><b>{actionTitles[entry.action]??entry.action}</b><small>{entry.username}</small></div>
        <time title={new Date(entry.created_at).toLocaleString('zh-CN')}>{date(entry.created_at)}</time>
      </li>
    })}</ol>
  </aside>
}

function SearchField({value,set,placeholder}:{value:string;set:(v:string)=>void;placeholder:string}){
  return <div className="field"><Search/><input type="search" value={value} onChange={e=>set(e.target.value)} placeholder={placeholder} aria-label={placeholder}/></div>
}

function Accounts({users,me,add,change,busy}:{users:User[];me:number;add:()=>void;change:(person:User)=>void;busy:boolean}){
  const [query,search]=useState('')
  const [role,filter]=useState('')
  const filtered=users.filter(p=>p.username.toLowerCase().includes(query.trim().toLowerCase()) && (!role||p.role===role))
  return <>
    <div className="adminTools row">
      <SearchField value={query} set={search} placeholder="搜索账号"/>
      <select aria-label="筛选角色" value={role} onChange={e=>filter(e.target.value)}>
        <option value="">全部角色</option><option value="doctor">医生</option><option value="admin">管理员</option>
      </select>
      <button className="primary" disabled={busy} onClick={add}><UserPlus/>添加账号</button>
    </div>
    <table className="members">
      <thead><tr><th>账号</th><th>角色</th><th>状态</th><th>操作</th></tr></thead>
      <tbody>{filtered.map(person=><tr key={person.id}>
        <td><div className="row">
          <span className={'accountAvatar '+(person.role==='admin'?'adminRole':'')}>{person.role==='admin'?<ShieldCheck/>:<Stethoscope/>}</span>
          <b>{person.username}</b>
        </div></td>
        <td>{person.role==='doctor'?'医生':'管理员'}</td>
        <td><span className={'state '+(person.active?'on':'')}><i className={'dot '+(person.active?'enabled':'')}/>{person.active?'已启用':'已停用'}</span></td>
        <td>{me===person.id?<small>当前账号</small>:<button className="stateAction" disabled={busy} onClick={()=>change(person)}>{person.active?'停用':'启用'}</button>}</td>
      </tr>)}</tbody>
    </table>
    {!filtered.length && <p className="blank">{busy?'正在读取…':'没有匹配的账号'}</p>}
    <div className="tableFoot">{filtered.length} 个账号</div>
  </>
}

function Models({models,busy,change}:{models:Model[];busy:boolean;change:(name:string)=>void}){
  return <div className="modelList">
    <h3 className="row"><CircuitBoard/>斑块检测模型</h3>
    <p>切换配置只影响新分析。将可信的三分类 .pt 权重放入服务器的模型目录后，刷新即可选择。</p>
    {[{name:'',active:!models.some(m=>m.active)},...models].map(model=>
      <button key={model.name} disabled={busy||model.active} aria-pressed={model.active} className="modelRow" onClick={()=>change(model.name)}>
        <span className="modelIcon">{model.name?<Boxes/>:<Workflow/>}</span>
        <span className="grow"><b>{model.name||'仅处理影像'}</b><small>{model.name?'影像处理与斑块检测':'不运行斑块检测'}</small></span>
        {model.active?<><Check/>当前配置</>:'切换'}
      </button>)}
    {!models.length && <small>模型目录中暂无可用权重</small>}
  </div>
}

function Audit({logs}:{logs:Log[]}){
  const [q,setQuery]=useState('')
  const [actor,filter]=useState('')
  const [eventType,setType]=useState('')
  const [page,goto]=useState(0)
  const items=logs.filter(log=>(!eventType||log.action===eventType)&&(!actor || log.username===actor) &&
    [log.username,log.action,log.detail,actionTitles[log.action]].join(' ').toLowerCase().includes(q.trim().toLowerCase()))
  const pages=Math.max(1,Math.ceil(items.length/12))
  const current=Math.min(page,pages-1)
  return <>
    <div className="adminTools row">
      <SearchField value={q} set={v=>{setQuery(v);goto(0)}} placeholder="搜索操作、账号或详情"/>
      <select aria-label="筛选操作人" value={actor} onChange={event=>{filter(event.target.value);goto(0)}}>
        <option value="">全部账号</option>
        {[...new Set(logs.map(log=>log.username))].map(name=><option key={name}>{name}</option>)}
      </select>
      <select aria-label="筛选事件类型" value={eventType} onChange={e=>{setType(e.target.value);goto(0)}}>
        <option value="">全部操作</option>{[...new Set(logs.map(log=>log.action))].map(action=><option key={action} value={action}>{actionTitles[action]||action}</option>)}
      </select>
      <small><Clock3/>{items.length} / {logs.length}</small>
    </div>
    <table className="audit">
      <thead><tr><th>时间</th><th>账号</th><th>操作</th><th>记录</th></tr></thead>
      <tbody>{items.slice(current*12,current*12+12).map((log,index)=><tr key={log.created_at+index}>
        <td title={new Date(log.created_at).toLocaleString('zh-CN')}>{date(log.created_at)}</td><td>{log.username}</td>
        <td>{actionTitles[log.action]}<small>{log.action}</small></td><td>{log.detail||'—'}</td>
      </tr>)}</tbody>
    </table>
    {!items.length && <p className="blank">没有匹配的记录</p>}
    <div className="tableFoot row"><span className="grow">{items.length} 条记录</span>
      <button disabled={!current} onClick={()=>goto(current-1)}>上一页</button>{current+1} / {pages}<button disabled={current>=pages-1} onClick={()=>goto(current+1)}>下一页</button>
    </div>
  </>
}

export default function Admin({user,studio}:{user:User;studio:()=>void}) {
  const [users,setUsers]=useState<User[]>([])
  const [stats,setStats]=useState<Stats>()
  const [models,setModels]=useState<Model[]>([])
  const [logs,setLogs]=useState<Log[]>([])
  const [tab,select]=useState(0)
  const nav=useActiveNav(tab)
  const [busy,wait]=useState(false)
  const [time,synced]=useState('')
  const [error,warn]=useState('')
  const [adding,show]=useState(false)
  const [operation,ask]=useState<Operation|null>(null)
  const [success,notify]=useState('')
  const timer=useRef<number|undefined>(undefined)
  async function refresh(action?:()=>Promise<unknown>,response='') {
    wait(true)
    warn('')
    let applied=false
    try {
      if(action){
        await action()
        applied=true
        ask(null)
        show(false)
        window.clearTimeout(timer.current)
        notify(response)
        timer.current=window.setTimeout(()=>notify(''),3100)
      }
      const [people,counts,weights,history]=await Promise.all([
        api<User[]>('/admin/users'),api<Stats>('/admin/stats'),api<Model[]>('/admin/models'),api<Log[]>('/admin/logs')
      ])
      setUsers(people)
      setStats(counts)
      setModels(weights)
      setLogs(history)
      synced(new Date().toLocaleTimeString('zh-CN',{hour12:false}))
    } catch(err){warn((applied?'变更已保存，请刷新数据。':'')+message(err))}
    finally {wait(false)}
  }
  useEffect(()=>{
    void refresh()
    return ()=>window.clearTimeout(timer.current)
  },[])
  useEffect(()=>{
    if(tab!==3||busy||error)return
    const timer=window.setInterval(()=>{if(!document.hidden)void refresh()},15000)
    return ()=>window.clearInterval(timer)
  },[tab,busy,error])
  function create(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body=Object.fromEntries(new FormData(event.currentTarget))
    void refresh(()=>api('/admin/users','POST',body),'账号已添加')
  }
  function perform(){
    if(operation?.kind==='user'){
      const person=operation.person
      void refresh(()=>api('/admin/users/'+person.id,'PATCH',{active:!person.active}),person.active?'账号已停用':'账号已启用')
    }else if(operation?.kind==='model'){
      void refresh(()=>api('/admin/models','POST',{name:operation.name||null}),'模型配置已更新')
    }
  }
  const person=operation?.kind==='user'?operation.person:null
  const feedback=error && <div role="alert" className="error">{error}</div>
  return <main className="admin">
    <nav ref={nav} className="adminRail rail moduleNav" aria-label="管理模块"><small>系统管理</small>{[0,1,3,2].map(i=>{const {title,icon:Icon}=tabs[i];return <button key={i} aria-current={i===tab?'page':undefined} onClick={()=>select(i)}><Icon/>{title}</button>})}</nav>
    <div className="operations"><div className="crumb">系统管理　 /　 <strong>{tabs[tab].title}</strong></div>
    <Overview {...{stats,enabled:users.filter(person=>person.active).length,time,refresh:()=>refresh(),busy,studio,tab}}/>
    <div className="adminLedger"><h2>{tabs[tab].title}</h2><small>{!stats?(error?'同步失败':'正在同步…'):[users.filter(u=>u.active).length+' / '+users.length+' 个账号已启用',models.find(m=>m.active)?.name||'仅处理影像',logs.length+' 条近期记录',stats.running+' 个进行中 · '+stats.failed+' 个失败'][tab]}</small></div>
    {!adding && !operation && feedback}
    <div className={'controlGrid'+(tab>=2?' wide':'')}>
      <section className="surface adminPanel" key={tab} aria-label={tabs[tab].title}>
        {tab===0 && <Accounts users={users} me={user.id} busy={busy} add={()=>show(true)} change={person=>ask({kind:'user',person})}/>}
        {tab===1 && <Models models={models} busy={busy} change={name=>ask({kind:'model',name})}/>}
        {tab===2 && <Audit logs={logs}/>}
        {tab===3 && <section className='monitor'><h2>分析任务监控</h2><p>当前页面每 15 秒同步一次。色块表示最近 50 条以内的分析事件，按时间从新到旧排列。</p><div className='monitorGrid'><div>当前处理任务<b>{stats?.running??'—'}</b></div><div>处理失败<b>{stats?.failed??'—'}</b></div><div>已记录完成事件<b>{stats?logs.filter(x=>x.action==='analysis.done').length:'—'}</b></div></div><div className="eventTrack" aria-label="近期分析事件">{logs.filter(x=>x.action.startsWith('analysis.')).slice(0,50).map((x,i)=><i key={i} className={x.action.split('.')[1]} title={date(x.created_at)+' '+(actionTitles[x.action]||x.action)}/>)}</div><h3>近期任务事件</h3><Audit logs={logs.filter(entry=>entry.action.startsWith('analysis.'))}/></section>}
      </section>
      {tab<2 && <ActivityFeed logs={logs} open={()=>select(2)}/>}
    </div>
    {success && <div className="saved" role="status"><CircleCheck/>{success}</div>}
    {adding && <Modal title="添加账号" busy={busy} close={()=>{show(false);warn('')}}>
      <form onSubmit={create}>
        <label>账号<input name="username" autoComplete="off" autoFocus placeholder="用户名" required maxLength={64}/></label>
        <label>初始密码<input name="password" type="password" autoComplete="new-password" placeholder="至少 8 位密码" minLength={8} maxLength={256} required/></label>
        <label>角色<select name="role"><option value="doctor">医生</option><option value="admin">管理员</option></select></label>
        {feedback}
        <div className="sheetFooter row"><button className="outlineButton" type="button" disabled={busy} onClick={()=>{show(false);warn('')}}>取消</button>
          <button className="primary" disabled={busy}>{busy?'提交中…':'创建账号'}</button></div>
      </form>
    </Modal>}
    {operation && <Confirm title={person?(person.active?'停用账号':'启用账号'):'切换检测配置'}
      action={person?(person.active?'确认停用':'确认启用'):'确认切换'} danger={person?.active} accept={perform} busy={busy}
      close={()=>{ask(null);warn('')}}>
      {person?<><b>{person.username}</b>{person.active?' 将无法登录，现有会话会被注销。已保存的病例和报告将保留。':' 将可以使用原账号和密码重新登录。'}</>:
        operation.kind==='model' && <>新任务将使用「{operation.name||'仅处理影像'}」。已有报告与正在处理的任务不受影响。</>}
      {feedback}
    </Confirm>}
  </div></main>
}

