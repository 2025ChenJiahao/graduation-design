import { useEffect, useRef, useState } from 'react'
import '@kitware/vtk.js/Rendering/Profiles/Geometry'
import vtkGenericRenderWindow from '@kitware/vtk.js/Rendering/Misc/GenericRenderWindow'
import vtkMapper from '@kitware/vtk.js/Rendering/Core/Mapper'
import vtkActor from '@kitware/vtk.js/Rendering/Core/Actor'
import vtkPolyData from '@kitware/vtk.js/Common/DataModel/PolyData'
import { message } from './api'
import type { Mesh } from './Preview'
import { RotateCcw, Spline } from 'lucide-react'

function surface(mesh: Mesh, centerline: boolean) {
  const data = vtkPolyData.newInstance()
  const points = centerline ? mesh.line : mesh.points
  data.getPoints().setData(Float32Array.from(points), 3)
  if (centerline) {
    const count = points.length / 3
    data.getLines().setData(Uint32Array.from({ length: count + 1 }, (_, index) => index ? index - 1 : count))
  } else {
    const cells = new Uint32Array(mesh.faces.length / 3 * 4)
    for (let offset = 0; offset < mesh.faces.length; offset += 3) {
      const start = offset / 3 * 4
      cells[start] = 3
      cells.set(mesh.faces.slice(offset, offset + 3), start + 1)
    }
    data.getPolys().setData(cells)
  }
  const mapper = vtkMapper.newInstance()
  mapper.setInputData(data)
  const actor = vtkActor.newInstance()
  actor.setMapper(mapper)
  const material = actor.getProperty()
  material.setAmbient(0.25)
  material.setDiffuse(0.8)
  material.setSpecular(0.22)
  if (centerline) {
    material.setColor(1,0.58,0.18)
    material.setLineWidth(3)
  } else material.setColor(0.41,0.89,0.82)
  return { actor, dispose() { actor.delete(); mapper.delete(); data.delete() } }
}

export default function Volume({ mesh }: { mesh: Mesh }) {
  const ref = useRef<HTMLDivElement>(null)
  const [line, showLine] = useState(false)
  const [notice, setNotice] = useState('正在构建三维视图…')
  const controls = useRef<{ reset: () => void; update: (show: boolean) => void } | null>(null)
  useEffect(() => {
    const container = ref.current!
    let cleanup: (() => void) | undefined
    function load() {
      if (!document.createElement('canvas').getContext('webgl2')) throw new Error('当前浏览器未启用 WebGL 2，请开启硬件加速')
      const scene = vtkGenericRenderWindow.newInstance({ background: [0.015, 0.043, 0.07], listenWindowResize: false })
      scene.setContainer(container)
      const model = surface(mesh,false)
      const path = mesh.line?.length >= 6 ? surface(mesh,true) : null
      const renderer = scene.getRenderer()
      renderer.addActor(model.actor)
      if (path) renderer.addActor(path.actor)
      const render = () => scene.getRenderWindow().render()
      const observer = new ResizeObserver(()=> { scene.resize(); render() })
      cleanup = () => {
        observer.disconnect()
        scene.delete()
        path?.dispose()
        model.dispose()
        controls.current = null
      }
      const reset = () => {
        const camera = renderer.getActiveCamera()
        camera.setPosition(0,-1,0.4)
        camera.setFocalPoint(0,0,0)
        camera.setViewUp(0,0,1)
        renderer.resetCamera()
        render()
      }
      const update = (show: boolean) => {
        path?.actor.setVisibility(show)
        model.actor.getProperty().setOpacity(show && path ? 0.32 : 1)
        render()
      }
      scene.resize()
      observer.observe(container)
      controls.current = {reset,update}
      reset()
      update(false)
      setNotice('')
    }
    try { load() } catch(err) { setNotice(message(err)) }
    return () => cleanup?.()
  },[mesh])
  return <div className="volume">
    <div ref={ref} className="absolute inset-0"/>
    {notice ? <div className="centerNotice">{notice}</div> :
      <div className="floatBar">
        <button disabled={mesh.line.length<6} aria-pressed={line} onClick={() => {controls.current?.update(!line); showLine(!line)}}><Spline/>中心线</button>
        <button onClick={()=>controls.current?.reset()}><RotateCcw/>重置视角</button>
        <small>拖动旋转 · 滚轮缩放</small>
      </div>}
  </div>
}
