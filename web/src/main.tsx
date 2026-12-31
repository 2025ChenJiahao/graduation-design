import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, Eye, EyeOff, LockKeyhole, LogOut, ShieldCheck, Stethoscope, UserRound, Orbit, X, Keyboard, FlaskConical } from 'lucide-react'
import { Modal } from './Controls'
import { api, message, token, type User } from './api'
import Doctor from './Doctor'
import Admin from './Admin'
import './style.css'
import './studio.css'
import './workspace.css'
import './admin.css'
import './type/typography.css'
import './product.css'
import './edition.css'
import './precision.css'
import './palette.css'
import './rendered-studio.css'
import './atlas-studio.css'
import './interface-design.css'

const Heart = lazy(()=>import('./Heart'))

function Brand() {
  return <div className="brand"><img className="brandMark" src="/brand/arterylab-mark.svg" alt="" width={36} height={36}/><b>脉图</b><span>ArteryLab</span></div>
}

function Login({ enter, notice }: { enter: (user: User) => void; notice: string }) {
  const [visible, show] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, warn] = useState(notice)
  const local = ['127.0.0.1', 'localhost'].includes(location.hostname)
  async function authenticate(username: string, password: string) {
    setBusy(true)
    warn('')
    try {
      const result = await api<{ user: User; token: string }>('/login', 'POST', { username, password })
      sessionStorage.setItem('arterylab', result.token)
      enter(result.user)
    } catch (err) { warn(message(err)) }
    finally { setBusy(false) }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    void authenticate(String(data.get('username')).trim(), String(data.get('password')))
  }
  const [detail,closeUp]=useState(false)
  const portal=useRef<HTMLElement>(null)
  function chapter(){
    const el=portal.current!
    if(innerWidth<=880||el.scrollHeight<=el.clientHeight){el.style.setProperty('--tour',detail?'0':'1');closeUp(!detail);return}
    el.scrollTo({top:detail?0:el.scrollHeight,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
  }
  return <main className={'login'+(detail?' closeUp':'')} ref={portal} onScroll={e=>{
    const el=e.currentTarget
    if(el.scrollHeight>el.clientHeight&&innerWidth>880){
      const t=el.scrollTop/(el.scrollHeight-el.clientHeight)
      el.style.setProperty('--tour',String(t))
      closeUp(t>.52)
    }
  }}>
    <section className="cover">
      <div className="atlasScenery" aria-hidden="true"><div className="atlasEtching"/><div className="atlasSculpture"/><div className="atlasGrain"/><div className="atlasLight"/></div>
      <Brand/><small className="plateIndex">CARDIAC ATLAS　 /　0{detail?2:1}</small>
      <Suspense fallback={<div className="specimen"/>}><Heart detail={detail}/></Suspense>
      <div className="coverCaption">
        <small>冠状动脉 CTA　 /　科研教学</small>
        <div className="atlasCaptionStack">
          <div className="atlasCaptionWhole" aria-hidden={detail}><h1>冠脉斑块影像工作站</h1><p>从断层影像，到三维结构与斑块复核。</p></div>
          <div className="atlasCaptionDetail" aria-hidden={!detail}><h1>冠脉近观</h1><p>观察前降支与回旋支的走行。</p></div>
        </div>
        <button className="tourLink" onClick={chapter}>{detail?'返回全貌':'近看冠脉'}<ArrowRight/></button>
      </div>
    </section>
    <section className="access">
      <div className="accessSculpture" aria-hidden="true"/>
      <form onSubmit={submit}>
        <div className="deskLabel">ARTERYLAB　 /　 ACCESS</div><h2>登录脉图</h2><p>使用医生或管理员账号进入工作站</p>
        <label>账号<div className="field"><UserRound/><input name="username" placeholder="请输入账号" autoComplete="username" required/></div></label>
        <label>密码<div className="field"><LockKeyhole/><input name="password" placeholder="请输入密码" autoComplete="current-password" required type={visible?'text':'password'}/>
          <button type="button" aria-label={visible?'隐藏密码':'显示密码'} onClick={()=>show(!visible)}>{visible?<EyeOff/>:<Eye/>}</button></div></label>
        {error && <div className="error" role="alert">{error}</div>}
        <button className="primary enter" disabled={busy}>{busy?'登录中…':'进入工作站'}<ArrowRight/></button>
        {local && <><div className="rule">本机演示入口</div>
        <div className="demo">
          <button disabled={busy} type="button" onClick={()=>authenticate('doctor','ArteryDemo1!')}><Stethoscope/>医生演示</button>
          <button disabled={busy} type="button" onClick={()=>authenticate('admin','ArteryAdmin1!')}><ShieldCheck/>管理员演示</button>
        </div></>}
      </form>
      <footer>仅供科研与教学使用，禁止用于临床诊断</footer>
    </section>
  </main>
}

function Studio({close}:{close:()=>void}) {
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{ref.current?.showModal()},[])
  return <dialog className="studio" ref={ref} onClose={close} aria-label="心脏交互示意">
    <button className="dismiss" aria-label="关闭示意" onClick={()=>ref.current?.close()}><X/></button>
    <Suspense fallback={<div className="empty">加载心脏模型…</div>}><Heart studio/></Suspense>
  </dialog>
}

function App() {
  const [studio, openStudio]=useState(false)
  const [help, showHelp]=useState(false)
  const [user, setUser] = useState<User | null>(null)
  const [checking, check] = useState(!!token())
  const [notice, notify] = useState('')
  function clear() {
    openStudio(false)
    showHelp(false)
    sessionStorage.removeItem('arterylab')
    setUser(null)
  }
  useEffect(()=>{
    const expire = () => { clear(); notify('会话已失效，请重新登录') }
    window.addEventListener('expired',expire)
    if (token()) api<User>('/me').then(setUser).catch(expire).finally(()=>check(false))
    return ()=>window.removeEventListener('expired',expire)
  },[])
  async function logout() {
    try { await api('/logout','POST'); notify('') }
    catch { notify('已清除本地登录信息，服务器会话注销未确认') }
    finally { clear() }
  }
  if (checking) return <div className="empty">正在恢复会话…</div>
  if (!user) return <Login enter={setUser} notice={notice}/>
  const doctor=user.role==='doctor'
  return <div className={'shell '+(doctor?'clinical':'management')}>
    <header><Brand/><strong>{doctor?'影像工作站':'系统管理'}</strong>
      <div className="grow"/>
      <small className="lab"><FlaskConical/>仅供科研教学</small>
      {doctor && <button className="keyHelp" onClick={()=>showHelp(true)}><Keyboard/>快捷键</button>}
      <button className="studioLink" aria-label="心脏示意" onClick={()=>openStudio(true)}><Orbit/>心脏示意</button>
      <div className="identity"><span>{doctor?<Stethoscope/>:<ShieldCheck/>}</span>
        <div><b title={user.username}>{user.username}</b><small>{doctor?'医生':'管理员'}</small></div>
      </div>
      <button className="iconBtn" title="退出登录" aria-label="退出登录" onClick={logout}><LogOut/></button>
    </header>
    {doctor?<Doctor studio={()=>openStudio(true)}/>:<Admin user={user} studio={()=>openStudio(true)}/>}
    {help && <Modal title="阅片快捷键" close={()=>showHelp(false)}>
      <dl className="shortcuts">{[['切换影像视图','1','2','3'],['上一层 / 下一层','←','→'],['放大 / 缩小','+','−'],['切换分割','S'],['重置二维视图','R'],['放大阅片区','F'],['退出放大模式','Esc']].map(([label,...keys])=>
        <div className="row" key={label}><dt className="grow">{label}</dt><dd>{keys.map(key=><kbd key={key}>{key}</kbd>)}</dd></div>)}</dl>
      <p>滚轮可在轴位视图翻层，在三维视图缩放。输入文字或打开弹窗时暂停快捷键。</p>
    </Modal>}
    {studio && <Studio close={()=>openStudio(false)}/>}
  </div>
}
createRoot(document.getElementById('root')!).render(<App/>)

