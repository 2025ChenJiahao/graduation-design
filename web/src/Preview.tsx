import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, Box, Layers3, ScanLine } from 'lucide-react'
import { filePath, message, request } from './api'

export type Mesh = {points:number[]; faces:number[]; line:number[]}

export function useMesh(id:string, enabled:boolean) {
  const [data,setData]=useState<{mesh?:Mesh; error?:string}>({})
  useEffect(()=>{
    setData({})
    if(!enabled) return
    const ctrl=new AbortController()
    request(filePath(id,'mesh.json'),'GET',undefined,ctrl.signal)
      .then(res=>res.json()).then((mesh:Mesh)=>{
        if(!mesh.faces?.length || !mesh.points?.length) throw Error('没有可显示的重建表面')
        if(!ctrl.signal.aborted) setData({mesh})
      }).catch(e=>{if(!ctrl.signal.aborted) setData({error:message(e)})})
    return ()=>ctrl.abort()
  },[id,enabled])
  return data
}

export function Thumb({id,slice}:{id:string;slice?:number}) {
  const node=useRef<HTMLCanvasElement>(null)
  const [shown,show]=useState(false)
  useEffect(()=>{
    show(false)
    const canvas=node.current!
    if(slice===undefined) return
    const ctrl=new AbortController()
    const observer=new IntersectionObserver(([entry])=>{
      if(!entry.isIntersecting) return
      observer.disconnect()
      request(filePath(id,'slice_'+slice+'.png'),'GET',undefined,ctrl.signal)
        .then(res=>res.blob()).then(blob=>createImageBitmap(blob))
        .then(img=>{
          if(!ctrl.signal.aborted){
            canvas.width=img.width
            canvas.height=img.height
            canvas.getContext('2d')?.drawImage(img,0,0)
            show(true)
          }
          img.close()
        }).catch(()=>{})
    })
    observer.observe(canvas)
    return ()=>{observer.disconnect();ctrl.abort()}
  },[id,slice])
  return <span className="thumb">{!shown && <Layers3/>}<canvas ref={node} aria-hidden style={{opacity:shown?1:0}}/></span>
}

function Cloud({mesh}:{mesh:Mesh}) {
  const ref=useRef<HTMLCanvasElement>(null)
  useEffect(()=>{
    const canvas=ref.current!
    const context=canvas.getContext('2d')
    if(!context) return
    const parent=canvas.parentElement!
    const pts=mesh.points
    const lo=[Infinity,Infinity,Infinity], hi=[-Infinity,-Infinity,-Infinity]
    for(let i=0;i<pts.length;i++){
      const axis=i%3
      lo[axis]=Math.min(lo[axis],pts[i])
      hi[axis]=Math.max(hi[axis],pts[i])
    }
    const mid=hi.map((v,i)=>(v+lo[i])/2)
    const size=Math.max(1,...hi.map((v,i)=>v-lo[i]))
    const k=canvas.height*.84/size
    const step=3*Math.max(1,Math.ceil(pts.length/240000))
    const positions=new Float32Array(Math.ceil(pts.length/step)*3)
    for(let i=0,j=0;i<pts.length;i+=step){
      for(let d=0;d<3;d++) positions[j++]=(pts[i+d]-mid[d])*k
    }
    let frame=0, yaw=-.16, target=yaw
    const paint=()=>{
      frame=0
      yaw+=(target-yaw)*.2
      context.clearRect(0,0,canvas.width,canvas.height)
      const c=Math.cos(yaw),s=Math.sin(yaw)
      context.globalCompositeOperation='lighter'
      context.fillStyle='#b1c9af'
      for(let i=0;i<positions.length;i+=3) {
        const x=positions[i],y=positions[i+1],z=positions[i+2]
        const depth=s*x+c*y
        context.globalAlpha=Math.max(.055,Math.min(.44,.24-depth/730+z/1900))
        context.fillRect(320+x*c-y*s,180-.92*z-.38*depth,2.5,2.5)
      }
      if(Math.abs(yaw-target)>.002) frame=requestAnimationFrame(paint)
    }
    const turn=(event:PointerEvent)=>{
      if(matchMedia('(prefers-reduced-motion: reduce)').matches || event.pointerType==='touch') return
      const rect=parent.getBoundingClientRect()
      target=event.type==='pointerleave'?-.16:(event.clientX-rect.left)/rect.width-.66
      if(!frame) frame=requestAnimationFrame(paint)
    }
    paint()
    parent.addEventListener('pointermove',turn)
    parent.addEventListener('pointerleave',turn)
    return ()=>{
      cancelAnimationFrame(frame)
      parent.removeEventListener('pointermove',turn)
      parent.removeEventListener('pointerleave',turn)
    }
  },[mesh])
  return <canvas ref={ref} width={640} height={360} aria-hidden/>
}

export function Preview({mesh,error,id,slice,volume,open}:{
  mesh?:Mesh;error?:string;id:string;slice:number;volume:boolean;open:()=>void
}) {
  return <button className="preview" onClick={open} aria-label={volume?'返回轴位切片':'打开三维重建'}>
    <span className="row">{volume?<ScanLine/>:<Box/>}{volume?'轴位 · 第 '+(slice+1)+' 层':'重建点云'}<ArrowUpRight/></span>
    {volume?<Thumb id={id} slice={slice}/>:mesh?<Cloud mesh={mesh}/>:<small>{error?'重建预览不可用':'正在生成预览…'}</small>}
  </button>
}

