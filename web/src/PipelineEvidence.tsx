import { useState } from 'react'
import { ChevronRight } from 'lucide-react'
import type { Meta } from './api'
import './pipeline-evidence.css'
const sources={dicom:'DICOM 序列',nifti:'NIfTI 体数据',synthetic:'合成体模'}
export default function PipelineEvidence({meta,slice,axial,jump}:{meta:Meta;slice:number;axial:boolean;jump:(slice:number)=>void}){
 const [expanded,setExpanded]=useState(false)
 const pipeline=meta.pipeline
 if(!pipeline)return null
 const candidates=meta.exploratory||[]
 const total=pipeline.exploratory_total??candidates.length
 return <section className="evidenceSection pipelineEvidence" aria-label="分析来源与候选证据">
  <div className="evidenceSubheading">处理来源 <small>PROVENANCE</small></div>
  <dl className="pipelineFacts"><dt>输入</dt><dd>{sources[pipeline.source]}</dd><dt>分割</dt><dd>{pipeline.segmentation==='synthetic'?'合成体模':'研究基线 · 未验证'}</dd>
   <dt>候选定位</dt><dd>{pipeline.detection==='yolo'?'已运行模型':pipeline.detection==='synthetic'?'预设演示':'规则检测 · 未验证'}</dd>
   <dt>分类</dt><dd>{pipeline.classification==='yolo'?'模型类别':pipeline.classification==='synthetic'?'演示类别':'密度信号类别'}</dd>
   <dt>候选掩膜体素</dt><dd>{pipeline.foreground_voxels.toLocaleString('zh-CN')}</dd></dl>
  {pipeline.detection==='exploratory'&&<>
   <div className="signalHeading"><h3>规则候选（切片级）</h3><span>{total}</span></div>
   <p className="signalCaution">未训练的密度信号，不是斑块识别结果，不具有诊断意义。R 标识对应虚线候选。</p>
   {!candidates.length&&<p className="signalCaution">未发现规则候选 ≠ 未发现斑块。</p>}
   {candidates.slice(0,expanded?candidates.length:8).map((candidate,index)=><button key={index} className="signalResult" aria-pressed={axial&&slice===candidate.slice} onClick={()=>jump(candidate.slice)}>
      <span className="signalBadge">R{index+1}</span><span><b>{candidate.label}</b><small>第 {candidate.slice+1} 层 · {Math.round(candidate.hu)} HU · {candidate.voxels} 体素</small></span><ChevronRight size={16}/>
   </button>)}
   {candidates.length>8&&<button className="hubLink signalMore" onClick={()=>setExpanded(!expanded)}>{expanded?'收起候选':'显示更多候选（'+candidates.length+'）'}</button>}
   {pipeline.exploratory_truncated&&<small className="signalCaution">仅列出前 {candidates.length} 个切片级规则信号；不是病灶总数。</small>}
  </>}
 </section>
}
