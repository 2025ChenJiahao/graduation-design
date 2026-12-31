import { useEffect, useRef, useState, type ReactNode } from 'react'
import { RefreshCw, X, type LucideIcon } from 'lucide-react'

export type Choice = {title:string; icon?:LucideIcon; count?:number}

export function Switcher({choices, selected, select, label}:{
  choices:Choice[]; selected:number; select:(n:number)=>void; label:string
}) {
  return <div className="switcher" role="group" aria-label={label}>
    <i aria-hidden style={{width:(100/choices.length)+'%',transform:'translateX('+selected*100+'%)'}}/>
    {choices.map(({title,icon:Icon,count},index)=>
      <button key={title} aria-pressed={index===selected} onClick={()=>select(index)}>
        {Icon && <Icon/>}{title}{count!==undefined && <small>{count}</small>}
      </button>)}
  </div>
}

export function Refresh({busy,onClick,label}:{busy:boolean;onClick:()=>void;label:string}) {
  return <button className="iconBtn refreshBtn" disabled={busy} aria-label={label} title={label}
    onClick={e=>{
      if(!matchMedia('(prefers-reduced-motion: reduce)').matches)
        e.currentTarget.querySelector('svg')?.animate({transform:['rotate(0deg)','rotate(360deg)']},{duration:600,easing:'ease-out'})
      onClick()
    }}><RefreshCw/></button>
}

export function Modal({title,children,close,busy=false,wide=false}:{title:string;children:ReactNode;close:()=>void;busy?:boolean;wide?:boolean}) {
  const el=useRef<HTMLDialogElement>(null)
  const [closing,setClosing]=useState(false)
  const timer=useRef<number|undefined>(undefined)
  const dismiss=()=>{
    if(busy||closing)return
    if(matchMedia('(prefers-reduced-motion: reduce)').matches){close();return}
    setClosing(true)
    timer.current=window.setTimeout(close,160)
  }
  useEffect(()=>{
    const dialog=el.current!
    dialog.showModal()
    return ()=>{clearTimeout(timer.current);dialog.close()}
  },[])
  return <dialog className={'sheet'+(wide?' processSheet':'')+(closing?' sheetClosing':'')} aria-label={title} ref={el} onCancel={event=>{event.preventDefault();dismiss()}}>
    <div className="row sheetHead">{wide&&<img src="/brand/arterylab-mark.svg" width={30} height={30} alt=""/>}<h2 className="grow">{title}</h2><button className="iconBtn" disabled={busy||closing} aria-label="关闭" onClick={dismiss}><X/></button></div>
    {children}
  </dialog>
}

export function Confirm({title,action,children,close,accept,danger=false,busy=false}:{
  title:string;action:string;children:ReactNode;close:()=>void;accept:()=>void;danger?:boolean;busy?:boolean
}) {
  return <Modal title={title} close={close} busy={busy}>
    <div className="confirmBody">{children}</div>
    <div className="row sheetFooter">
      <button className="outlineButton" disabled={busy} onClick={close}>取消</button>
      <button className={danger?'danger':'primary'} disabled={busy} onClick={accept}>{busy?'提交中…':action}</button>
    </div>
  </Modal>
}
export function useActiveNav(value:string|number){
  const ref=useRef<HTMLElement>(null)
  useEffect(()=>{
    const rail=ref.current
    if(!rail)return
    const align=()=>{
      const active=rail.querySelector<HTMLElement>('button[aria-current]')
      if(!active||rail.scrollWidth<=rail.clientWidth)return
      const item=active.getBoundingClientRect(),box=rail.getBoundingClientRect()
      rail.scrollBy({left:item.left-box.left+(item.width-box.width)/2,behavior:'instant'})
    }
    const observer=new ResizeObserver(align)
    observer.observe(rail)
    align()
    return ()=>observer.disconnect()
  },[value])
  return ref
}
