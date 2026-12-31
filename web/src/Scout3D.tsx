import {useEffect,useRef,useState} from 'react'
import * as THREE from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'

export default function Scout3D({active=false,thinking=false,inspect=false}:{active?:boolean;thinking?:boolean;inspect?:boolean}){
 const host=useRef<HTMLSpanElement>(null)
 const state=useRef({active,thinking})
 state.current={active,thinking}
 const [ready,loaded]=useState(false)
 useEffect(()=>{
  const el=host.current!
  let renderer:THREE.WebGLRenderer
  try{renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'low-power'})}catch{return}
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.7))
  renderer.setClearColor(0xffffff,0)
  renderer.outputColorSpace=THREE.SRGBColorSpace
  renderer.toneMapping=THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure=1.38
  renderer.domElement.setAttribute('aria-hidden','true')
  el.appendChild(renderer.domElement)
  const scene=new THREE.Scene()
  const camera=new THREE.OrthographicCamera(-1.35,1.35,1.35,-1.35,.1,30)
  camera.position.set(.55,.24,5);camera.lookAt(0,0,0)
  scene.add(new THREE.HemisphereLight(0xfff8e9,0x819a83,2.25))
  const key=new THREE.DirectionalLight(0xfff2df,3.2);key.position.set(-3,4,5);scene.add(key)
  const fill=new THREE.DirectionalLight(0xd5f3e3,1.45);fill.position.set(3,1,2);scene.add(fill)
  const rim=new THREE.DirectionalLight(0xffffff,2.1);rim.position.set(1,3,-4);scene.add(rim)
  const rig=new THREE.Group();scene.add(rig)
  const reduced=matchMedia('(prefers-reduced-motion: reduce)')
  let disposed=false, visible=true,frame=0,last=0,t=0,base=2.65,turn=0,wasActive=false,waveStart=-10
  let arm:THREE.Object3D|undefined,rest:THREE.Object3D|undefined,eyes:THREE.Object3D[]=[]
  let eyeScale:THREE.Vector3[]=[]
  let armBase=0,restBase=0,dragX:number|null=null
  const fit=()=>{
   const w=el.clientWidth,h=el.clientHeight;if(!w||!h)return
   const aspect=w/h;camera.top=base/2;camera.bottom=-base/2;camera.left=-base/2*aspect;camera.right=base/2*aspect;camera.updateProjectionMatrix()
   renderer.setSize(w,h,false)
  }
  const resize=new ResizeObserver(fit);resize.observe(el);fit()
  const observe=new IntersectionObserver(entries=>{visible=entries[0]?.isIntersecting??true});observe.observe(el)
  const down=(e:PointerEvent)=>{if(!inspect)return;dragX=e.clientX;el.setPointerCapture(e.pointerId)}
  const up=()=>{dragX=null}
  const move=(e:PointerEvent)=>{
   if(inspect){if(dragX!==null){turn+=(e.clientX-dragX)*.014;dragX=e.clientX}return}
   if(e.pointerType==='touch'||reduced.matches)return
   const r=el.getBoundingClientRect();turn=((e.clientX-r.left)/r.width-.5)*.65
  }
  const leave=()=>{if(!inspect)turn=0}
  const handleKey=(e:KeyboardEvent)=>{if(!inspect||!['ArrowLeft','ArrowRight','Home'].includes(e.key))return;e.preventDefault();e.stopPropagation();turn=e.key==='Home'?0:turn+(e.key==='ArrowLeft'?-.45:.45)}
  el.addEventListener('pointermove',move);el.addEventListener('pointerleave',leave)
  el.addEventListener('pointerdown',down);el.addEventListener('pointerup',up);el.addEventListener('pointercancel',up);el.addEventListener('keydown',handleKey)
  const contextLost=(event:Event)=>{event.preventDefault();loaded(false)}
  renderer.domElement.addEventListener('webglcontextlost',contextLost)
  const disposeModel=(obj:THREE.Object3D)=>obj.traverse(n=>{
   if(n instanceof THREE.Mesh){n.geometry.dispose();const m=Array.isArray(n.material)?n.material:[n.material];m.forEach(x=>x.dispose())}
  })
  const animate=(now:number)=>{
   frame=requestAnimationFrame(animate)
   if(document.hidden||!visible||now-last<30)return
   const dt=last?Math.min(.07,(now-last)/1000):1/30;last=now;t+=dt
   const {active,thinking}=state.current
   if(active&&!wasActive)waveStart=t
   wasActive=active
   const low=reduced.matches,ease=low?1:1-Math.exp(-dt*7)
   rig.rotation.y+=((low?turn:turn+Math.sin(t*.7)*.045)-rig.rotation.y)*ease
   rig.rotation.z+=((low?0:thinking?-.055:0)-rig.rotation.z)*ease
   rig.position.y=low?0:Math.sin(t*1.15)*.017
   if(arm){const age=t-waveStart,wave=age>=0&&age<2.7?Math.sin(Math.PI*Math.min(age/2.7,1))*(.85+.18*Math.sin(age*13)):0
    arm.rotation.z+=((armBase+(low?0:wave)) - arm.rotation.z)*ease}
   if(rest)rest.rotation.z+=((restBase+(low?0:thinking?.10:0))-rest.rotation.z)*ease
   const cycle=t%(thinking?2.4:5.2),blink=low?1:cycle<.17?Math.max(.10,Math.abs(cycle-.085)/.085):1
   eyes.forEach((eye,i)=>{eye.scale.y=eyeScale[i].y*blink})
   renderer.render(scene,camera)
  }
  new GLTFLoader().load('/exhibit/xiaomai.glb',gltf=>{
   if(disposed){disposeModel(gltf.scene);return}
   const bounds=new THREE.Box3().setFromObject(gltf.scene),center=bounds.getCenter(new THREE.Vector3()),size=bounds.getSize(new THREE.Vector3())
   gltf.scene.position.sub(center);rig.add(gltf.scene);base=Math.max(size.y,size.x)*1.28;fit()
   arm=gltf.scene.getObjectByName('WavePivot');rest=gltf.scene.getObjectByName('RestPivot')
   armBase=arm?.rotation.z??0;restBase=rest?.rotation.z??0
   eyes=['Eye_L','Eye_R'].flatMap(name=>{const o=gltf.scene.getObjectByName(name);return o?[o]:[]})
   eyeScale=eyes.map(o=>o.scale.clone())
   renderer.render(scene,camera);loaded(true);frame=requestAnimationFrame(animate)
  },undefined,()=>loaded(false))
  return()=>{disposed=true;cancelAnimationFrame(frame);resize.disconnect();observe.disconnect();el.removeEventListener('pointermove',move);el.removeEventListener('pointerleave',leave);el.removeEventListener('pointerdown',down);el.removeEventListener('pointerup',up);el.removeEventListener('pointercancel',up);el.removeEventListener('keydown',handleKey);renderer.domElement.removeEventListener('webglcontextlost',contextLost);disposeModel(rig);renderer.dispose();renderer.domElement.remove()}
 },[inspect])
 return <span ref={host} className={'scout3d'+(ready?' scout3dReady':'')} data-ready={ready?'true':'false'} aria-hidden={inspect?undefined:true} role={inspect?'img':undefined} aria-label={inspect?'小脉三维形象，拖动或方向键旋转':undefined} tabIndex={inspect?0:undefined}><img src="/exhibit/xiaomai.png" alt="" className="scoutPoster"/></span>
}
