/** A finished model illustrates each operation; progress is always supplied by the backend. */
export default function ProcessVisual({mode='analysis',progress,stage,compact=false}:{mode?:'analysis'|'model'|'import';progress?:number;stage?:string;compact?:boolean}){
 const model=mode==='model', intake=mode==='import'
 const title=model?'正在构建三维模型':intake?'正在导入影像':'正在分析影像'
 const hasProgress=typeof progress==='number'&&Number.isFinite(progress)
 const value=hasProgress?Math.max(0,Math.min(100,Math.round(progress))):undefined
 const currentStage=(stage||(model?'正在建模与渲染…':intake?'正在读取影像…':'正在处理影像序列')).replace(/blender/gi,'三维建模')
 return <div className={'processVisual '+(model?'processModel':intake?'processImport':'processAnalysis')+(compact?' processCompact':'')} role="status" aria-label={title}>
  <div className="processCopy">
   <div className="processHeader"><span><i/>任务进行中</span><span>研究流程</span></div>
   <h3 className="processTitle">{title}</h3>
   <p className="processDescription">{model?'依据当前病例的分割表面生成可旋转模型。':intake?'正在读取所选影像，保存到研究病例档案。':'按既定流程处理冠脉影像，生成待复核结果。'}</p>
   <div className="processReadout"><span>{currentStage}</span>{hasProgress?<strong>{value}<small>%</small></strong>:<small className="processWaiting">等待响应</small>}</div>
   {hasProgress?<progress className="processProgress" aria-label="实际分析进度" max={100} value={value}/>:<div className="processIndeterminate" aria-hidden="true"><i/></div>}
   <div className="processFootnote">{hasProgress?'实时任务进度':'任务耗时因影像大小而异'}<span>·</span>仅供科研</div>
  </div>
  <div className="processDiagram processStudio" aria-hidden="true">
   <div className="processPlateId"><span>{model?'03':intake?'01':'02'}</span> / {model?'结构重建':intake?'影像导入':'影像处理'}</div>
   <span className="studioFrame"/><span className="studioGrid"/>
   <img className="processObject" src={model?'/exhibit/studio-reconstruction.webp':intake?'/exhibit/studio-intake.webp':'/exhibit/workspace-processing.webp'} alt=""/>
   <div className="studioSweep"><i/></div>
   <small className="processStill">流程示意 · 非患者影像</small>
  </div>
 </div>
}