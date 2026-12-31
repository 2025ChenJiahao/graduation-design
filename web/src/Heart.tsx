import { useEffect, useRef, useState } from 'react'
import { Pause, Play, RotateCcw, Scan } from 'lucide-react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

const loginPixelRatio=(element:HTMLElement)=>element.closest('.login')?1.35:1.6

const vertexShader = `
  varying vec3 normalView;
  varying vec3 locationView;
  varying vec3 source;
  uniform float beat;
  void main() {
    source=position;
    float weight=.16+.84*(1.-smoothstep(.0,1.34,position.y));
    vec3 deformed=position;
    deformed.xz*=1.-weight*beat*.070;
    deformed.y+=beat*.055*weight;
    vec4 view=modelViewMatrix*vec4(deformed,1.);
    normalView=normalize(normalMatrix*normal);
    locationView=view.xyz;
    gl_Position=projectionMatrix*view;
  }
`
const fragmentShader = `
  varying vec3 normalView;
  varying vec3 locationView;
  varying vec3 source;
  uniform float time;
  uniform int kind;
  uniform float reveal;
  void main() {
    vec3 normal=normalize(normalView);
    vec3 eye=normalize(-locationView);
    float facing=abs(dot(normal,eye));
    float edge=pow(max(0.,1.-facing),2.1);
    vec3 key=normalize(vec3(-.6,.9,.48));
    float diffuse=max(.0,dot(normal,key));
    float spec=pow(max(.0,dot(reflect(-eye,normal),key)),29.);
    float rim=pow(max(.0,dot(normal,normalize(vec3(.95,.12,.17)))),4.);
    float front=pow(max(.0,dot(normal,normalize(vec3(.12,1.,.2)))),3.);
    float crest=exp(-pow(abs(fract(time*.49+.24*source.y+.36)-.5)*11.,2.));
    float scan=sin((source.y+source.x*.14+source.z*.03)*236.);
    float grain=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.54);
    vec3 color;
    float opacity=1.;
    // Ceramic anatomical specimen lit by a broad softbox, with restrained rim light.
    if(kind==1) {
      color=vec3(.39,.11,.075)+vec3(.43,.24,.16)*(.27+diffuse*.92)
        +vec3(.25,.20,.16)*spec+vec3(.16,.10,.08)*edge;
    } else if(kind==2) {
      color=vec3(.23,.38,.31)+vec3(.33,.37,.26)*(.25+diffuse*.75)+vec3(.2,.16,.1)*spec;
      opacity=(.50+.18*edge)*reveal;
    } else if(kind==3) {
      color=vec3(.44,.28,.22)+vec3(.22,.15,.11)*diffuse;opacity=.19*reveal;
    } else {
      color=vec3(.36,.18,.15)+vec3(.47,.37,.31)*(.35+diffuse*.78)
        +vec3(.22,.17,.13)*spec+vec3(.12,.15,.10)*rim;
      opacity=clamp(.94+.06*diffuse+.05*edge,0.,1.)*reveal;
    }

    if(kind!=1 && grain>=reveal)discard;
    if(kind==0) {
      float fibre=sin(127.*source.y+46.*sin(source.x*1.9+source.z)+3.*sin(source.y*12.));
      color=vec3(.31,.105,.084)+vec3(.60,.40,.34)*(.21+diffuse*.82)
        +vec3(.31,.27,.21)*spec+vec3(.32,.34,.28)*rim+vec3(.08,.045,.03)*edge+.009*fibre;
    }
    if(kind==1)color+=vec3(.16,.089,.022);
    if(kind==2)color*=.77;
    gl_FragColor=vec4(color+.018*(grain-.5),1.);
  }
`

export default function Heart({studio=false,mini=false,detail=false}:{detail?:boolean;studio?:boolean;mini?:boolean}) {
  const holder = useRef<HTMLDivElement>(null)
  const [ready, loaded] = useState(false)
  const [shell, changeShell] = useState(100)
  const vessels = shell===0
  const [scale,zoom] = useState(100)
  const close=useRef(false)
  close.current=detail
  useEffect(()=>{holder.current?.dispatchEvent(new Event('redraw'))},[detail])
  const [paused, pause] = useState(()=>matchMedia('(prefers-reduced-motion: reduce)').matches)
  const animation = useRef({paused,shell,scale,rotation:-.28,pitch:.12})
  animation.current.paused = paused
  animation.current.shell = shell
  animation.current.scale = scale
  useEffect(()=>{
    const media=matchMedia('(prefers-reduced-motion: reduce)')
    const changed=()=>pause(media.matches)
    media.addEventListener('change',changed)
    return ()=>media.removeEventListener('change',changed)
  },[])
  useEffect(()=>{
    const element = holder.current!
    const motion = animation.current
    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'})
    } catch { return }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio,loginPixelRatio(element)))
    element.appendChild(renderer.domElement)
    const camera = new THREE.PerspectiveCamera(31,1,.1,30)
    const scene = new THREE.Scene()
    const target = new THREE.Group()
    target.position.y=-.17
    scene.add(target)
    const resize = () => {
      const {clientWidth:width,clientHeight:height}=element
      if(!width || !height) return
      camera.aspect=width/height
      camera.position.z=Math.max(7.05,5.62/camera.aspect)
      camera.updateProjectionMatrix()
      renderer.setSize(width,height)
    }
    const observer = new ResizeObserver(resize)
    observer.observe(element)
    resize()
    let disposed=false
    const login=element.closest<HTMLElement>('.login')
    const time={value:0},beat={value:0},reveal={value:1}
    const release = (root:THREE.Object3D) => root.traverse(mesh=>{
      if(mesh instanceof THREE.Mesh) {mesh.geometry.dispose();mesh.material.dispose()}
    })
    let frame=0
    let previous=0
    let focusSmooth=0
    let until=0
    const animate = (now:number)=>{
      frame=requestAnimationFrame(animate)
      if(document.hidden) return
      const delta=previous?Math.min(.064,(now-previous)/1000):1/60
      previous=now
      if(!motion.paused) time.value+=delta
      const period=login?.92:1.6
      const phase=(time.value+.12)%period
      beat.value=motion.paused?0:Math.exp(-(((phase-period*.25)*(login?16:12))**2))+.38*Math.exp(-(((phase-period*.43)*(login?18:13))**2))
      const ease=motion.paused?1:1-Math.exp(-delta*8)
      const focusGoal=login&&!motion.paused&&innerWidth>880&&login.scrollHeight>login.clientHeight?
        login.scrollTop/(login.scrollHeight-login.clientHeight):close.current?1:0
      focusSmooth+=(focusGoal-focusSmooth)*(motion.paused?1:1-Math.exp(-delta*11))
      const focus=focusSmooth*focusSmooth*(3-2*focusSmooth)
      const yaw=motion.rotation+.53*focus+.10*Math.sin(time.value*(login?.71:.43))*(1-.55*focus)
      target.rotation.y+=(yaw-target.rotation.y)*ease
      target.rotation.x+=(motion.pitch-target.rotation.x)*ease
      target.rotation.z=.07+.022*Math.sin(time.value*.82)
      reveal.value+=(motion.shell/100-reveal.value)*ease
      target.scale.setScalar(target.scale.x+(motion.scale/100*(1+.40*focus)*(1-(login?.012:0)*beat.value)-target.scale.x)*ease)
      target.position.y+=(-.17+.16*focus-target.position.y)*ease
      renderer.render(scene,camera)
      if(motion.paused || (mini && now>until)) cancelAnimationFrame(frame)
    }
    const wake=()=>{
      if(disposed || !target.children.length) return
      if(mini) until=performance.now()+2100
      cancelAnimationFrame(frame)
      frame=requestAnimationFrame(animate)
    }
    element.addEventListener('redraw',wake)
    const portal=mini?element.parentElement:null
    const tilt=(e:PointerEvent)=>{
      if(motion.paused || e.pointerType!=='mouse' || !portal) return
      const rect=portal.getBoundingClientRect()
      const reset=e.type==='pointerleave'
      motion.rotation=-.28+(reset?0:((e.clientX-rect.left)/rect.width-.5)*1.7)
      motion.pitch=.12+(reset?0:((e.clientY-rect.top)/rect.height-.5)*.56)
      wake()
    }
    portal?.addEventListener('pointermove',tilt)
    portal?.addEventListener('pointerleave',tilt)
    const onResize = new ResizeObserver(wake)
    onResize.observe(element)
    new GLTFLoader().load('/exhibit/heart.glb',gltf=>{
      if(disposed) { release(gltf.scene); return }
      gltf.scene.traverse(mesh=>{
        if(!(mesh instanceof THREE.Mesh)) return
        const kind=/^(Left|Right)_/.test(mesh.name)?1:/^(Venous|Pulmonary)_/.test(mesh.name)?2:mesh.name.startsWith('Fibres')?3:0
        mesh.material.dispose()
        mesh.material=new THREE.ShaderMaterial({vertexShader,fragmentShader,
          uniforms:{beat,time,reveal,kind:{value:kind}},transparent:false,depthWrite:true,
          side:kind===0?THREE.FrontSide:THREE.DoubleSide})
        mesh.renderOrder=kind===0?2:kind===1?1:3
      })
      target.add(gltf.scene)
      target.rotation.y=motion.rotation
      loaded(true)
      wake()
    },undefined,()=>loaded(false))
    return ()=>{
      disposed=true
      cancelAnimationFrame(frame)
      observer.disconnect()
      onResize.disconnect()
      element.removeEventListener('redraw',wake)
      portal?.removeEventListener('pointermove',tilt)
      portal?.removeEventListener('pointerleave',tilt)
      release(target)
      renderer.dispose()
      renderer.domElement.remove()
    }
  },[])
  function move(horizontal:number,vertical:number,reset=false) {
    const motion=animation.current
    motion.rotation=reset?-.28:motion.rotation+horizontal
    motion.pitch=reset?.12:Math.max(-1,Math.min(1,motion.pitch+vertical))
    holder.current?.dispatchEvent(new Event('redraw'))
  }
  useEffect(()=>{holder.current?.dispatchEvent(new Event('redraw'))},[paused,shell,scale])
  if(mini) return <div className={'miniHeart'+(ready?' live':'')} ref={holder} aria-hidden/>
  function pose(angle:number) {
    const state=animation.current
    move(Math.atan2(Math.sin(angle-state.rotation),Math.cos(angle-state.rotation)),.12-state.pitch)
  }
  return <>
    {studio && <section className="layers">
      <small>ARTERYLAB　 /　 3D</small>
      <h2>心脏与冠脉</h2>
      <p>独立艺术示意，与当前病例无关。<br/>病例重建请回到阅片区查看。</p>
      {ready && <>
        <div className="legend"><span>冠脉分支</span><span>心脏轮廓</span></div>
        <div className="poses">
          <button onClick={()=>pose(-.28)}>正面</button>
          <button onClick={()=>pose(1.35)}>侧面</button>
          <button onClick={()=>pose(2.86)}>背面</button>
        </div>
        <label>轮廓透明度 <output>{100-shell}%</output>
          <input type="range" aria-label="轮廓透明度" value={100-shell} onChange={e=>changeShell(100-Number(e.target.value))}/>
        </label>
        <label>缩放 <output>{scale}%</output>
          <input type="range" aria-label="模型缩放" min="65" max="160" value={scale} onChange={e=>zoom(Number(e.target.value))}/>
        </label>
        <p className="gesture">拖动模型或用方向键旋转</p>
      </>}
    </section>}
    <div className={'specimen'+(ready?' live':'')}>
    <div className="orbit"/>
    <div className="model" ref={holder} tabIndex={ready?0:-1} role="img" aria-label="心脏艺术模型，可拖动或使用方向键旋转"
      onKeyDown={event=>{
        if(!event.key.startsWith('Arrow')) return
        event.preventDefault()
        move(event.key==='ArrowRight'?.22:event.key==='ArrowLeft'?-.22:0,event.key==='ArrowDown'?.12:event.key==='ArrowUp'?-.12:0)
      }}
      onPointerDown={event=>event.currentTarget.setPointerCapture(event.pointerId)}
      onPointerMove={event=>{if(event.currentTarget.hasPointerCapture(event.pointerId)) move(event.movementX*.012,event.movementY*.008)}}/>
    {ready && <div className="modelControls">
      <button aria-pressed={vessels} onClick={()=>changeShell(vessels?100:0)}><Scan/>{vessels?'显示心脏':'突出冠脉'}</button>
      <button title="复位模型" onClick={()=>{zoom(100);changeShell(100);move(0,0,true)}}><RotateCcw/></button>
      <button title={paused?'播放动效':'暂停动效'} onClick={()=>pause(!paused)}>{paused?<Play/>:<Pause/>}</button>
    </div>}
  </div></>
}



