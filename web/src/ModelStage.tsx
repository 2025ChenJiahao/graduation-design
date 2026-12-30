import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RotateCcw } from 'lucide-react'

export default function ModelStage({source}:{source:string}) {
  const node=useRef<HTMLDivElement>(null)
  const controls=useRef<OrbitControls|null>(null)
  const [notice,show]=useState('正在载入三维模型…')
  useEffect(()=>{
    const holder=node.current!;let renderer:THREE.WebGLRenderer
    try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true})}catch{show('此设备暂不支持 WebGL');return}
    const scene=new THREE.Scene();const camera=new THREE.PerspectiveCamera(35,1,.001,100)
    renderer.setPixelRatio(Math.min(2,devicePixelRatio));renderer.outputColorSpace=THREE.SRGBColorSpace
    renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.95
    holder.appendChild(renderer.domElement)
    const ambient=new THREE.HemisphereLight(0xffffff,0x506059,1.4);scene.add(ambient)
    const key=new THREE.DirectionalLight(0xfff2e6,1.8);key.position.set(4,6,6);scene.add(key)
    const rim=new THREE.DirectionalLight(0xdce8df,1.0);rim.position.set(-4,1,-3);scene.add(rim)
    const orbit=new OrbitControls(camera,renderer.domElement);controls.current=orbit;orbit.enableDamping=true
    const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;orbit.autoRotate=!reduced;orbit.autoRotateSpeed=.65
    const stop=()=>{orbit.autoRotate=false};orbit.addEventListener('start',stop)
    let disposed=false;let frame=0;let root:THREE.Object3D|undefined
    const release=(object:THREE.Object3D)=>object.traverse(o=>{if(o instanceof THREE.Mesh){o.geometry.dispose();(Array.isArray(o.material)?o.material:[o.material]).forEach(m=>m.dispose())}})
    const resize=()=>{const w=holder.clientWidth,h=holder.clientHeight;if(w&&h){renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix()}}
    const ro=new ResizeObserver(resize);ro.observe(holder);resize()
    new GLTFLoader().load(source,gltf=>{
      if(disposed){release(gltf.scene);return}
      root=gltf.scene;const bounds=new THREE.Box3().setFromObject(root);const center=bounds.getCenter(new THREE.Vector3());const size=bounds.getSize(new THREE.Vector3());const scale=2.6/Math.max(size.x,size.y,size.z,.0001)
      const group=new THREE.Group();group.scale.setScalar(scale);root.position.sub(center);group.add(root);scene.add(group)
      camera.position.set(3.2,2.1,4.9);orbit.target.set(0,0,0);orbit.update();orbit.saveState();show('')
    },undefined,()=>{if(!disposed)show('模型载入失败，请重试')})
    const tick=()=>{frame=requestAnimationFrame(tick);if(!document.hidden){orbit.update();renderer.render(scene,camera)}};tick()
    return()=>{disposed=true;cancelAnimationFrame(frame);ro.disconnect();orbit.removeEventListener('start',stop);orbit.dispose();controls.current=null;if(root)release(root);renderer.dispose();renderer.domElement.remove()}
  },[source])
  return <div className="modelStage"><div ref={node} className="modelCanvas"/>{notice&&<p role="status" className="modelNotice">{notice}</p>}<div className="modelFooter"><small>拖动旋转 · 滚轮缩放</small><button className="outlineButton" onClick={()=>controls.current?.reset()}><RotateCcw/>重置视角</button></div></div>
}


