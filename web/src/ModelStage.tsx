import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RotateCcw } from 'lucide-react'

const labels:Record<string,string>={
  Wall:'心肌',Auricle:'心耳',Fibres:'表面纹理',Aorta:'主动脉',Venous:'静脉',Pulmonary:'肺动脉',
  Left:'左冠脉',Right:'右冠脉',Outer:'外膜',Media:'中膜',Intima:'内膜',Core:'斑块核心',Cap:'纤维帽',
  Mineral:'钙化示意',Plane:'切面',Contour:'截面轮廓',Surface:'连续表面'
}
type Settings={hidden:string[],spread:boolean,depth:number,focus:string,pose:number}
const initial:Settings={hidden:[],spread:false,depth:9,focus:'',pose:0}
type Props={source:string,lesson?:boolean,chapter?:number,poster?:string}
type Part={mesh:THREE.Mesh,key:string,origin:THREE.Vector3,offset:THREE.Vector3,opacity:number,goal:number,base:number,materials:THREE.Material[]}

export default function ModelStage({source,lesson=false,chapter,poster}:Props) {
  const node=useRef<HTMLDivElement>(null)
  const command=useRef<(state:Settings,frame:boolean)=>void>(()=>{})
  const [notice,show]=useState('正在载入三维模型…')
  const [layers,setLayers]=useState<string[]>([])
  const [state,update]=useState(initial)
  const story=chapter!==undefined
  const slices=layers.includes('Plane')
  const change=(s:Settings,frame=false)=>{update(s);command.current(s,frame)}
  const cue=useRef(chapter)
  cue.current=chapter
  useEffect(()=>{
    if(chapter!==undefined) command.current({...initial,pose:chapter,spread:false},true)
  },[chapter])
  useEffect(()=>{
    const holder=node.current!
    const reduced=matchMedia('(prefers-reduced-motion: reduce)')
    let renderer:THREE.WebGLRenderer
    try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true})}catch{show('此设备暂不支持 WebGL');return}
    const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(34,1,.015,100)
    const maxRatio=Math.min(story?1.25:1.8,devicePixelRatio)
    renderer.setPixelRatio(maxRatio)
    renderer.toneMapping=THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure=lesson?.96:1.14
    const pmrem=lesson?new THREE.PMREMGenerator(renderer):null
    const room=lesson?new RoomEnvironment():null
    const env=pmrem&&room?pmrem.fromScene(room,.04):null
    if(env){scene.environment=env.texture;scene.environmentIntensity=.42;room?.dispose();pmrem?.dispose()}
    holder.appendChild(renderer.domElement)
    scene.add(new THREE.HemisphereLight(0xfff7ed,0x637572,lesson?.88:1.57))
    const key=new THREE.DirectionalLight(0xffeddb,lesson?1.65:2.35);key.position.set(-4,6,5);scene.add(key)
    const rim=new THREE.DirectionalLight(0xdfffee,lesson?1.72:2.4);rim.position.set(4,2,-3);scene.add(rim)
    camera.position.set(0,0,6)
    const orbit=new OrbitControls(camera,renderer.domElement)
    orbit.minDistance=.6;orbit.maxDistance=17
    orbit.enabled=!story
    if(story)renderer.domElement.style.touchAction='pan-y'
    let disposed=false,frame=0,visible=true,moving=false
    let root:THREE.Object3D|undefined
    const parts:Part[]=[]
    const dest=new THREE.Vector3(),aim=new THREE.Vector3()
    let last=0,firstDraw=true
    const leftFocus=new THREE.Vector3(),vascularFocus=new THREE.Vector3()
    let activeFrames=0,frameSum=0,continuous=false,previousPending=false,lastRenderAverage=0
    const adaptiveRatio=()=>{
      if(!story||activeFrames<18)return
      const average=frameSum/activeFrames,ratio=renderer.getPixelRatio()
      lastRenderAverage=average
      if(average>22&&ratio>.75)renderer.setPixelRatio(Math.max(.75,ratio-.15))
      else if(average<16.9&&ratio<maxRatio)renderer.setPixelRatio(Math.min(maxRatio,ratio+.08))
      activeFrames=0;frameSum=0
    }
    function draw(){
      if(!frame&&!disposed&&visible)frame=requestAnimationFrame(tick)
    }
    function tick(now:number){
      frame=0
      if(!visible||!root||disposed)return
      const elapsed=last?now-last:16.7
      const t=reduced.matches?1:1-Math.exp(-Math.min(65,elapsed)/(story?86:130))
      last=now
      let pending=false
      if(story&&previousPending&&elapsed>0){activeFrames++;frameSum+=elapsed;adaptiveRatio()}
      for(const part of parts){
        const {mesh,offset,materials}=part
        const difference=part.goal-part.opacity
        if(Math.abs(difference)>.002){
          part.opacity+=difference*t
          if(Math.abs(part.goal-part.opacity)<.002)part.opacity=part.goal
          else pending=true
          for(const m of materials){
            const transparent=part.opacity<.995
            if(m.transparent!==transparent){m.transparent=transparent;m.needsUpdate=true}
            m.opacity=part.opacity;m.depthWrite=!transparent
            m.forceSinglePass=true
          }
          mesh.renderOrder=part.opacity<.995?1:0
        }
        mesh.position.lerp(offset,t)
        if(mesh.position.distanceToSquared(offset)>.000001)pending=true
      }
      if(moving){
        camera.position.lerp(dest,t)
        orbit.target.lerp(aim,t)
        moving=camera.position.distanceToSquared(dest)+orbit.target.distanceToSquared(aim)>.00002
        if(!moving){camera.position.copy(dest);orbit.target.copy(aim)}
        orbit.update()
      }
      renderer.render(scene,camera)
      previousPending=moving||pending
      if(previousPending){continuous=true;draw()}
      else if(continuous||lesson){
        continuous=false
        holder.dataset.cameraDistance=camera.position.distanceTo(orbit.target).toFixed(3)
        holder.dataset.detailOpacity=(parts.find(p=>p.key==='Wall')?.opacity??1).toFixed(3)
        holder.dataset.coronaryOpacity=(parts.find(p=>p.key==='Left')?.opacity??1).toFixed(3)
        holder.dataset.renderRatio=renderer.getPixelRatio().toFixed(2)
        if(lastRenderAverage)holder.dataset.frameMs=lastRenderAverage.toFixed(1)
        holder.dataset.triangles=String(renderer.info.render.triangles)
      }
    }
    orbit.addEventListener('start',()=>{moving=false})
    orbit.addEventListener('change',draw)
    let prevAspect=0
    const size=()=>{const w=holder.clientWidth,h=holder.clientHeight
      if(w&&h){renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()
        if(story&&prevAspect&&root)command.current({...initial,pose:cue.current??0,spread:false},true)
        prevAspect=w/h;draw()}}
    const ro=new ResizeObserver(size);ro.observe(holder);size()
    const io=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;draw()})
    io.observe(holder)
    const release=(object:THREE.Object3D)=>object.traverse(o=>{if(o instanceof THREE.Mesh){
      o.geometry.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach(m=>m.dispose())
    }})
    function rotate(e:KeyboardEvent){
      if(!e.key.startsWith('Arrow'))return
      e.preventDefault();moving=false
      const v=new THREE.Spherical().setFromVector3(camera.position.clone().sub(orbit.target))
      v.theta+=e.key==='ArrowLeft'?-.18:e.key==='ArrowRight'?.18:0
      v.phi+=e.key==='ArrowUp'?-.13:e.key==='ArrowDown'?.13:0
      camera.position.setFromSpherical(v.makeSafe()).add(orbit.target);orbit.update()
    }
    if(!story)holder.addEventListener('keydown',rotate)
    new GLTFLoader().load(source,gltf=>{
      if(disposed){release(gltf.scene);return}
      root=gltf.scene
      const box=new THREE.Box3().setFromObject(root),dim=box.getSize(new THREE.Vector3())
      const scale=2.65/Math.max(dim.x,dim.y,dim.z,.0001)
      const group=new THREE.Group()
      group.scale.setScalar(scale);root.position.sub(box.getCenter(new THREE.Vector3()))
      group.add(root);scene.add(group)
      const names:string[]=[]
      root.traverse(o=>{
        if(!(o instanceof THREE.Mesh))return
        const k=o.name.split('_')[0]
        if(lesson&&k==='Fibres'){for(const m of Array.isArray(o.material)?o.material:[o.material]){m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-2}}
        if(lesson&&labels[k]&&!names.includes(k))names.push(k)
        const materials=Array.isArray(o.material)?o.material:[o.material]
        const base=materials[0]?.opacity??1
        parts.push({mesh:o,key:k,origin:o.position.clone(),offset:o.position.clone(),opacity:base,goal:base,base,materials})
      })
      group.updateMatrixWorld(true)
      const leftBounds=new THREE.Box3(),vascularBounds=new THREE.Box3()
      for(const p of parts){
        if(p.key==='Left')leftBounds.union(new THREE.Box3().setFromObject(p.mesh))
        if(['Left','Right','Aorta','Pulmonary','Venous'].includes(p.key))vascularBounds.union(new THREE.Box3().setFromObject(p.mesh))
      }
      if(!leftBounds.isEmpty()){
        leftBounds.getCenter(leftFocus)
        leftFocus.z=THREE.MathUtils.lerp(leftFocus.z,leftBounds.max.z,.46)
      }
      if(!vascularBounds.isEmpty())vascularBounds.getCenter(vascularFocus)
      setLayers(names)
      const plaque=names.includes('Cap'),stack=names.includes('Plane')
      command.current=(s,frameView)=>{
        const focusBounds=new THREE.Box3()
        for(const part of parts){
          const {mesh,key:k,offset,origin}=part
          const idx=Number(mesh.name.split('_')[1])
          const plane=k==='Plane'||k==='Contour'
          mesh.visible=!lesson||(!s.hidden.includes(k)&&(!plane||idx<s.depth))
          offset.copy(origin)
          if(k==='Surface'&&stack){
            mesh.scale.y=s.spread?1+.095*8.8/2.78:1
          }
          if(story){
            const close=THREE.MathUtils.smoothstep(s.pose,0,1)
            const wide=THREE.MathUtils.smoothstep(s.pose,1,2)
            // Preserve anatomy in place; let the surrounding tissue recede instead of exploding.
            const nearAlpha=k==='Left'?1:k==='Wall'?.22:k==='Fibres'?.09:k==='Auricle'?.18:.16
            const wideAlpha=k==='Wall'?.12:k==='Fibres'?.05:k==='Auricle'?.14:1
            part.goal=THREE.MathUtils.lerp(THREE.MathUtils.lerp(1,nearAlpha,close),wideAlpha,wide)
          }else if(lesson){
            part.goal=part.base*(!s.focus||s.focus===k?1:(k==='Fibres'?.09:.16))
          }
          if(s.spread&&lesson){
            if(plane)offset.y+=(idx-4)*.095
            else if(plaque)offset.y+=({Outer:-.74,Media:-.43,Intima:-.16,Cap:.58,Mineral:.24,Core:.24} as Record<string,number>)[k]||0
            else offset.add(new THREE.Vector3(k==='Left'?.65:k==='Right'?-.65:0,k==='Aorta'?.68:k==='Pulmonary'?.32:0,k==='Venous'?-.6:0))
          }
          if(s.focus===k){
            const b=new THREE.Box3().setFromObject(mesh)
            focusBounds.union(b.translate(offset.clone().sub(mesh.position).multiplyScalar(scale)))
          }
        }
        if(frameView){
          const distance=(s.spread?6.65:5.46)*Math.max(1,.96/camera.aspect)
          aim.set(0,0,0)
          const direction=plaque?[.67,.75,1]:stack?[.45,.6,1]:lesson?[-.18,.16,1]:[.65,.43,1]
          dest.fromArray(direction).normalize().multiplyScalar(distance)
          if(story){
            const a=THREE.MathUtils.smoothstep(s.pose,0,1)
            const b=THREE.MathUtils.smoothstep(s.pose,1,2)
            const yaw=-.18+.50*a-.62*b
            const d=(5.65-2.0*a+1.44*b)*Math.max(1,.80/camera.aspect)
            aim.set(0,0,0).lerp(leftFocus,a).lerp(vascularFocus,b)
            const pitch=.10+.07*a-.02*b
            dest.set(Math.sin(yaw)*d,Math.sin(pitch)*d,Math.cos(yaw)*Math.cos(pitch)*d)
          }else if(!focusBounds.isEmpty()){
            focusBounds.getCenter(aim)
            dest.setLength(Math.max(1.4,Math.min(4.35,focusBounds.getSize(new THREE.Vector3()).length()*1.38)))
            if(plaque)dest.set(1,.35,3.45)
          }else if(s.pose===1){
            aim.set(.11,.07,.39);dest.set(.4,.45,3.6)
          }else if(s.pose===2)dest.set(-3,.7,5.96)
          else if(s.pose===3)dest.set(distance,1,.2)
          else if(s.pose===4)dest.set(-.2,.9,-distance)
          dest.add(aim)
          moving=true
          if(firstDraw){firstDraw=false;camera.position.copy(dest);orbit.target.copy(aim);orbit.update()}
        }
        draw()
      }
      const first=cue.current??0
      command.current({...initial,pose:first,spread:false},true)
      show('')
    },undefined,()=>{if(!disposed)show('模型载入失败，请重试')})
    return()=>{disposed=true;cancelAnimationFrame(frame);io.disconnect();ro.disconnect()
      holder.removeEventListener('keydown',rotate);orbit.dispose();command.current=()=>{}
      if(root)release(root)
      env?.dispose()
      renderer.dispose();renderer.domElement.remove()}
  },[source,lesson,story])
  return <div className={story?'modelStage storyStage':'modelStage'}>
    {notice&&poster&&<img className="fallbackArt" src={poster} alt={lesson?"教学示意预览":"当前模型渲染预览"}/>}
    <div ref={node} className="modelCanvas" tabIndex={story?-1:0} aria-label="三维视图，方向键旋转"/>
    {notice&&<p role="status" className="modelNotice">{notice}</p>}
    {!story&&<div className="modelFooter"><small>拖动或方向键旋转 · 双指或滚轮缩放</small><button className="outlineButton" onClick={()=>change(initial,true)}><RotateCcw/>重置视角</button></div>}
    {!story&&lesson&&!!layers.length&&<section className="partDock" aria-label="模型部件">
      <div>{['全貌','侧面','背面'].map((x,i)=><button key={x} onClick={()=>change({...state,focus:'',pose:i?i+2:0},true)}>{x}</button>)}
      <button aria-pressed={state.spread} onClick={()=>change({...state,spread:!state.spread},true)}>分层展开</button></div>
      {slices&&<label>切层 {state.depth} / 9 <input aria-label="切层数量" type="range" min={1} max={9} value={state.depth} onChange={e=>change({...state,depth:Number(e.target.value)})}/></label>}
      <div>{layers.map(k=><span key={k}><input type="checkbox" aria-label={'显示'+labels[k]} checked={!state.hidden.includes(k)} onChange={e=>change({...state,hidden:e.target.checked?state.hidden.filter(v=>v!==k):[...state.hidden,k]})}/>
      <button aria-pressed={state.focus===k} onClick={()=>change({...state,focus:state.focus===k?'':k,hidden:state.hidden.filter(v=>v!==k)},true)}>{labels[k]}</button></span>)}</div>
      <small>勾选显隐 · 点击名称聚焦／恢复全貌 · 教学示意</small>
    </section>}
  </div>
}


