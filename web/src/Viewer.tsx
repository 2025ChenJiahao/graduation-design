import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Box as Cube, ChevronLeft, ChevronRight, Contrast, Layers3, Maximize2, Minimize2, RotateCcw, ScanLine, Spline, ZoomIn, ZoomOut } from 'lucide-react'
import { type Meta, filePath, request, message } from './api'

import { Switcher, Modal } from './Controls'
import ProcessVisual from './ProcessVisual'
import { Thumb, type Mesh } from './Preview'

const Volume = lazy(()=>import('./Volume'))
const ModelStage=lazy(()=>import('./ModelStage'))

async function bitmap(id:string, name:string, signal:AbortSignal) {
  const response = await request(filePath(id,name),'GET',undefined,signal)
  return createImageBitmap(await response.blob())
}

function Slice({id,meta,slice,mask,cpr,zoom,contrast,ww,wl,signals}:{
  id:string; meta:Meta; slice:number; mask:boolean; cpr:boolean; zoom:number; contrast:number; ww:number; wl:number; signals:boolean
}) {
  const pixels=useRef<{base:ImageData,labels?:Uint8ClampedArray}|null>(null)
  const ref = useRef<HTMLCanvasElement>(null)
  const [error, warn] = useState('')
  const [ready, setReady] = useState(false)
  const [pan,setPan] = useState([0,0])
  const [ratio, setRatio] = useState(1)
  const [displayed,display]=useState(-1)
  useEffect(()=>{
    const controller = new AbortController()
    const signal = controller.signal
    async function load() {
      const image = await bitmap(id,cpr?'cpr.png':'slice_'+slice+'.png',signal)
      try {
        const output = cpr ? image : await (await import('./render')).axial(image)
        if(signal.aborted) return
        const canvas = ref.current!
        canvas.width = image.width
        canvas.height = image.height
        const context = canvas.getContext('2d')!
        context.drawImage(output,0,0)
        const base=context.getImageData(0,0,image.width,image.height)
        let labels:Uint8ClampedArray|undefined
        if(mask&&!cpr){
          const segment=await bitmap(id,'mask_'+slice+'.png',signal)
          if(signal.aborted){segment.close();return}
          context.clearRect(0,0,image.width,image.height)
          context.drawImage(segment,0,0)
          segment.close()
          labels=context.getImageData(0,0,image.width,image.height).data
        }
        pixels.current={base,labels}
        setRatio(image.width / image.height * (cpr ? 1 : meta.spacing[0]/meta.spacing[1]))
        display(slice)
        setReady(true)
      } finally { image.close() }
    }
    setReady(false)
    warn('')
    load().catch(err=>{ if(!signal.aborted) warn(message(err)) })
    return ()=>controller.abort()
  },[id,meta.spacing[0],meta.spacing[1],slice,mask,cpr])
  useEffect(()=>{
    const ctx=ref.current?.getContext('2d')
    if(!ready||!ctx||!pixels.current||displayed!==slice)return
    // The server has clipped the PNG to [-200,700]. Window only this available range.
    const {base,labels}=pixels.current
    const out=ctx.createImageData(base.width,base.height)
    const lut=Uint8ClampedArray.from({length:256},(_,i)=>((i*900/255-200-wl)/ww+.5)*255)
    for(let p=0;p<out.data.length;p+=4){
      const x=lut[base.data[p]]
      const label=labels&&labels[p]&&labels[p+3]
      out.data[p]=label?x*.32:x
      out.data[p+1]=label?231:x
      out.data[p+2]=label?198:x
      out.data[p+3]=255
    }
    ctx.putImageData(out,0,0)
  },[ready,displayed,slice,ww,wl,mask])
  useEffect(()=>{ if (zoom===1) setPan([0,0]) },[zoom])
  return <>
    {(!ready || displayed!==slice) && <div className={'centerNotice'+(error?'':' loading')}>{error || '正在加载影像…'}</div>}
    <div className="plate" style={{width:'min(96cqw, '+(ratio*91)+'cqh)', aspectRatio:ratio,
      transform:'translate('+pan[0]+'px,'+pan[1]+'px) scale('+zoom+')', visibility:ready && displayed===slice?'visible':'hidden'}}
      onDoubleClick={()=>setPan([0,0])}
      onPointerDown={event=>event.currentTarget.setPointerCapture(event.pointerId)}
      onPointerMove={event=>{
        if (event.currentTarget.hasPointerCapture(event.pointerId)) {
          setPan(([left,top])=>[left+event.movementX,top+event.movementY])
        }
      }}>
      <canvas ref={ref} style={{filter:'contrast('+contrast+'%)'}}/>
      {!cpr && meta.boxes.map((box,index)=>box.slice===slice &&
        <span key={index} className="mark" style={{left:box.x*100+'%',top:box.y*100+'%',width:box.w*100+'%',height:box.h*100+'%'}}>
          <b>{index+1}</b>
        </span>)}
      {!cpr && signals && meta.exploratory?.map((candidate,index)=>candidate.slice===slice &&
        <span key={'signal-'+index} className="mark exploratoryMark" title={candidate.label+' · 未验证规则信号'} style={{left:candidate.x*100+'%',top:candidate.y*100+'%',width:candidate.w*100+'%',height:candidate.h*100+'%'}}>
          <b>R{index+1}</b>
        </span>)}
    </div>
  </>
}

const modes=[{title:'轴位切片',icon:ScanLine},{title:'三维重建',icon:Cube},{title:'冠脉拉直',icon:Spline}]

function Ruler({slice,meta,jump,id,signals}:{slice:number;meta:Meta;jump:(value:number)=>void;id:string;signals:boolean}){
  const [hover,setHover]=useState<number|null>(null)
  const [preview,show]=useState<number|null>(null)
  useEffect(()=>{
    if(hover===null){show(null);return}
    const timer=window.setTimeout(()=>show(hover),160)
    return ()=>window.clearTimeout(timer)
  },[hover])
  const end=meta.depth-1
  const percent=(value:number)=>value/Math.max(end,1)*100+'%'
  const detectionMarkers=new Set(meta.boxes.map(box=>box.slice))
  const markers=[...new Set([...detectionMarkers,...(signals?(meta.exploratory||[]).map(candidate=>candidate.slice):[])])]
  return <div className="slider sliceNavigator" role="group" aria-label="切片定位">
    <div className="sliceReadout"><span className="sliceLabel">切片定位</span><output className="sliceCounter" aria-live="polite"><span className="sliceCurrent">{slice+1}</span><span className="sliceDivider">/</span><span className="sliceTotal">{meta.depth} 层</span></output></div>
    <div className="sliceNavigation">
    <button className="sliceStep" title="上一层" disabled={!slice} onClick={()=>jump(slice-1)}><ChevronLeft/></button>
    <div className="ruler" onPointerMove={e=>{
      if(e.pointerType==='touch') return
      const r=e.currentTarget.getBoundingClientRect()
      setHover(Math.max(0,Math.min(end,Math.round((e.clientX-r.left)/r.width*end))))
    }} onPointerLeave={()=>setHover(null)}>
      <div className="sliceTrack" aria-hidden="true"><i style={{width:percent(slice)}}/></div>
      <input aria-label="切片序号" aria-valuetext={'第 '+(slice+1)+' 层'} type="range" min={0} max={end} value={slice} onChange={e=>jump(+e.target.value)}/>
      {markers.map(value=><button key={value} className={detectionMarkers.has(value)?undefined:"ruleMarker"} title={'定位第 '+(value+1)+' 层标记'} style={{left:percent(value)}} onClick={()=>jump(value)}/>)}
      {hover!==null && <small aria-hidden className="sliceTooltip" style={{left:'clamp(55px, '+percent(hover)+', calc(100% - 55px))'}}>{preview===hover && <Thumb id={id} key={preview} slice={preview}/>}第 {hover+1} 层</small>}
    </div>
    <button className="sliceStep" title="下一层" disabled={slice===end} onClick={()=>jump(slice+1)}><ChevronRight/></button>
    </div>
  </div>
}

export default function Viewer({ id, meta, slice, jump, view, switchView, demo, mesh, meshError }: {
  id:string; meta:Meta; slice:number; jump:(index:number)=>void; view:number; switchView:(view:number)=>void; demo:boolean
  mesh?:Mesh;meshError?:string
}) {
  const [modelOpen,setModelOpen]=useState(false)
  const [modelUrl,setModelUrl]=useState('')
  const [modelError,setModelError]=useState('')
  const [modelBusy,setModelBusy]=useState(false)
  const [renderUrl,setRenderUrl]=useState('')
  const [renderView,setRenderView]=useState(false)
  const [renderError,setRenderError]=useState(false)
  useEffect(()=>()=>{if(modelUrl)URL.revokeObjectURL(modelUrl)},[modelUrl])
  useEffect(()=>()=>{if(renderUrl)URL.revokeObjectURL(renderUrl)},[renderUrl])
  async function generate(){setModelOpen(true);if(modelUrl)return;setModelBusy(true);setModelError('');setRenderError(false);try{const res=await request('/cases/'+id+'/model','POST');setModelUrl(URL.createObjectURL(await res.blob()));try{const still=await request(filePath(id,'reconstruction.png'));setRenderUrl(URL.createObjectURL(await still.blob()))}catch{setRenderError(true)}}catch(err){setModelError(message(err))}finally{setModelBusy(false)}}
  const [zoom, scale] = useState(1)
  const [mask, overlay] = useState(false)
  const [signals,setSignals]=useState(true)
  const [ww,width]=useState(900)
  const [wl,level]=useState(250)
  const [contrast, adjust] = useState(100)
  const [full, expand] = useState(false)
  const [reset, refresh] = useState(0)
  const frame = useRef<HTMLElement>(null)
  const change = (delta:number)=>jump(Math.min(meta.depth-1,Math.max(0,slice+delta)))
  function resize(delta:number) {scale(v=>Math.max(.5,Math.min(4,v+delta)))}
  function restore(){scale(1);adjust(100);width(900);level(250);refresh(v=>v+1);overlay(false)}
  useEffect(()=>{scale(1);adjust(100);width(900);level(250)},[view])
  useEffect(()=>{
    const onKey = (event:KeyboardEvent)=>{
      if(event.altKey || event.ctrlKey || event.metaKey || document.querySelector('dialog[open]')) return
      if(event.key==='Escape'){expand(false);return}
      if(event.target instanceof HTMLElement && event.target.closest('input,textarea,select,[contenteditable]')) return
      const key=event.key.toLowerCase()
      if(key==='f') expand(v=>!v)
      else if(['1','2','3'].includes(key)) switchView(Number(key)-1)
      else if(!view && key==='arrowleft') change(-1)
      else if(!view && key==='arrowright') change(1)
      else if(!view && key==='s') overlay(m=>!m)
      else if(view!==1 && key==='r') restore()
      else if(view!==1 && (key==='+' || key==='=')) resize(.25)
      else if(view!==1 && key==='-') resize(-.25)
      else return
      event.preventDefault()
    }
    const stage=frame.current?.querySelector<HTMLElement>('.stage')
    const wheel=(event:WheelEvent)=>{
      if(view===0 && !event.ctrlKey && event.deltaY!==0){
        event.preventDefault()
        change(Math.sign(event.deltaY))
      }
    }
    stage?.addEventListener('wheel',wheel,{passive:false})
    window.addEventListener('keydown',onKey)
    return ()=>{
      stage?.removeEventListener('wheel',wheel)
      window.removeEventListener('keydown',onKey)
    }
  })
  useEffect(()=>{
    if(!full) return
    const node=frame.current!
    const others:HTMLElement[]=[]
    for(let current:HTMLElement|null=node;current && current.id!=='root';current=current.parentElement){
      for(const el of Array.from(current.parentElement?.children??[]))
        if(el!==current && el instanceof HTMLElement && !el.inert){el.inert=true;others.push(el)}
    }
    node.focus({preventScroll:true})
    return ()=>{others.forEach(el=>{el.inert=false})}
  },[full])
  return <section className={'viewer'+(full?' expanded':'')} ref={frame} tabIndex={-1}>
    <div className="viewportHead"><div className="viewportTitle"><span className="viewportIndicator" aria-hidden="true"/><strong>{['轴位影像','三维结构','曲面重建'][view]}</strong><small>{view===0?'AXIAL':view===1?'VOLUME':'CPR'}</small></div><span className="viewportIndex">{view===0?'SLICE  '+String(slice+1).padStart(3,'0')+' / '+String(meta.depth).padStart(3,'0'):'CTA'}</span></div>
    <div className="modeBar row">
      <Switcher choices={modes} label="影像视图" selected={view} select={switchView}/>
      <button className="iconBtn" title={full?'还原':'放大阅片区'} onClick={()=>expand(!full)}>{full?<Minimize2/>:<Maximize2/>}</button>
    </div>
    <div className="stage" key={view} tabIndex={0}>
      {view===1?<Suspense fallback={<div className="centerNotice">加载三维引擎…</div>}>
        {mesh?<Volume mesh={mesh}/>:<div className="centerNotice">{meshError||'加载三维数据…'}</div>}</Suspense>:
        <Slice key={view+'-'+reset} id={id} meta={meta} slice={slice} cpr={view===2} mask={mask} zoom={zoom} contrast={contrast} ww={ww} wl={wl} signals={signals}/>}
      <div className="overlay topLeft">{demo?'合成体模 · 仅演示':'科研影像 · 待复核'}</div>
      {!view && <><div className="overlay topRight">{meta.width} × {meta.height}</div>
        <div className="overlay bottomLeft">层间距 {Number(meta.spacing[2].toFixed(3))} mm</div>
        {(mask || (signals&&!!meta.exploratory?.length)) && <div className="overlay bottomRight">{mask?'分割叠加':''}{mask&&signals&&meta.exploratory?.length?' · ':''}{signals&&!!meta.exploratory?.length?'虚线：规则信号（未验证）':''}</div>}</>}
    </div>
    {view===1 && <div className='tools'><button className='outlineButton' onClick={()=>void generate()}><Cube/>生成三维模型</button><small>由当前病例网格转换</small></div>}
    {modelOpen&&<Modal wide title='病例三维模型' close={()=>setModelOpen(false)} busy={modelBusy}><p>根据当前影像分割表面转换，科研用途，未独立验证。</p>{modelBusy?<ProcessVisual mode='model' stage='正在建模与渲染…'/>:modelError?<p role='alert'>{modelError}</p>:modelUrl&&<Suspense fallback={<p>正在载入…</p>}><>{renderUrl&&<div className='caseRenderModes'><button aria-pressed={!renderView} onClick={()=>setRenderView(false)}>交互模型</button><button aria-pressed={renderView} onClick={()=>setRenderView(true)}>渲染预览</button></div>}{renderView&&renderUrl?<div className='caseStudioRender'><img src={renderUrl} alt='当前病例三维模型渲染预览'/><small>当前重建网格 · 棚拍灯光渲染 · 仅供科研</small></div>:<ModelStage source={modelUrl} poster={renderUrl||undefined}/>}</></Suspense>}{modelUrl&&<div className='caseRenderDownloads'><a className='link' href={modelUrl} download='reconstruction.glb'>下载三维模型</a>{renderUrl&&<a className='link' href={renderUrl} download='reconstruction.png'>下载渲染图</a>}{renderError&&<small>渲染图暂不可用，交互模型仍可使用。</small>}</div>}</Modal>}
    {view===0 && <div className="windowBar" title="基于 8 位预览，近似窗值，原始范围 −200 到 700">
      <span>预览窗</span>
      <label>WW {ww}<input aria-label="预览窗宽" type="range" min="100" max="900" step="10" value={ww} onChange={e=>{
        const w=Number(e.target.value);width(w);level(Math.max(-200+w/2,Math.min(wl,700-w/2)))
      }}/></label>
      <label>WL {wl}<input aria-label="预览窗位" type="range" min={-200+ww/2} max={700-ww/2} step="5" value={wl} disabled={ww===900} onChange={e=>level(Number(e.target.value))}/></label>
      <button onClick={()=>{width(500);level(200)}}>窄窗</button>
      <button onClick={()=>{width(900);level(250)}}>默认</button>
    </div>}
    {view===0 && <Ruler {...{id,slice,meta,jump,signals}}/>}
    {view!==1 && <div className="tools bottomTools" role="group" aria-label="影像显示工具">
      {!view && <><button aria-pressed={mask} onClick={()=>overlay(!mask)}><Layers3/>分割</button>{!!meta.exploratory?.length&&<button className="signalToggle" aria-pressed={signals} onClick={()=>setSignals(!signals)}><ScanLine/>规则候选</button>}<i/></>}
      <button title="缩小" disabled={zoom===.5} onClick={()=>resize(-.25)}><ZoomOut/></button><span>{zoom*100}%</span>
      <button title="放大" disabled={zoom===4} onClick={()=>resize(.25)}><ZoomIn/></button><i/>
      <Contrast/><input aria-label="对比度" type="range" min={50} max={220} value={contrast} onChange={e=>adjust(+e.target.value)}/>
      <span>{contrast}%</span><i/>
      <button title="重置" onClick={restore}><RotateCcw/></button>
    </div>}
  </section>
}

