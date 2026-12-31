const statusNames = {
  ready: '待分析', queued: '排队中', running: '分析中', done: '已完成', failed: '失败'
}
const busy = row => row.status === 'queued' || row.status === 'running'
const clamp = (n, max) => Math.max(0, Math.min(max, n))
const pad = n => ('0' + n).slice(-2)

function dateText(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '时间未知'
  return d.getFullYear() + '.' + pad(d.getMonth() + 1) + '.' + pad(d.getDate()) +
    '  ' + pad(d.getHours()) + ':' + pad(d.getMinutes())
}

function summary(row) {
  const meta = row.meta
  const evaluated = !!meta && meta.evaluated === true
  return {
    id: row.id, name: row.name, demo: row.demo, offline: !!row.offline, date: row.offline ? '内置合成体模' : dateText(row.created_at),
    status: row.status, statusName: statusNames[row.status] || '状态未知',
    busy: busy(row), stage: row.stage, progress: clamp(Math.round(Number(row.progress) || 0), 100),
    evaluated,
    evaluation: evaluated ? '已评估' : '未评估',
    reportCount: (row.reports || []).length,
    candidateCount: meta && Array.isArray(meta.exploratory) ? (meta.pipeline && Number.isInteger(meta.pipeline.exploratory_total) ? meta.pipeline.exploratory_total : meta.exploratory.length) : null,
    candidateListed: meta && Array.isArray(meta.exploratory) ? meta.exploratory.length : 0,
    candidateTruncated: !!(meta && meta.pipeline && meta.pipeline.exploratory_truncated),
    pipeline: meta && meta.pipeline ? {
      source: ({dicom:'DICOM 序列',nifti:'NIfTI 体数据',synthetic:'合成体模'})[meta.pipeline.source] || '影像资料',
      segmentation: ({heuristic:'基础分割 · 未验证',synthetic:'预设示例'})[meta.pipeline.segmentation] || '状态未记录',
      detection: ({exploratory:'启发式候选 · 未验证',yolo:'模型输出 · 待独立验证',synthetic:'预设示例'})[meta.pipeline.detection] || '状态未记录',
      classification: ({density:'密度信号分组 · 非斑块分类',yolo:'模型类别 · 待独立验证',synthetic:'预设示例'})[meta.pipeline.classification] || '状态未记录'
    } : null
  }
}

function filter(rows, keyword, status) {
  const query = keyword.trim().toLowerCase()
  return rows.filter(row => (!status || (status === 'pending' ? row.busy : status === 'reports' ? row.reportCount > 0 : row.status === status)) &&
    (!query || [row.name, row.id].some(value => value.toLowerCase().includes(query))))
}

function layers(meta) {
  if (!meta || !Number.isInteger(meta.depth) || meta.depth < 1 ||
      !(meta.width > 0 && meta.height > 0)) return null
  const center = Number.isInteger(meta.center) ? meta.center : Math.floor(meta.depth / 2)
  const boxes = (meta.boxes || []).filter(box =>
    Number.isInteger(box.slice) && box.slice >= 0 && box.slice < meta.depth &&
    [box.x, box.y, box.w, box.h, box.confidence].every(Number.isFinite) &&
    box.w > 0 && box.h > 0 && box.x < 1 && box.y < 1 && box.x + box.w > 0 && box.y + box.h > 0
  ).map((box, i) => {
    const x = clamp(box.x, 1)
    const y = clamp(box.y, 1)
    return {
      key: i, slice: box.slice, label: box.label,
      confidence: Math.round(clamp(box.confidence, 1) * 100) + '%',
      style: 'left:' + x * 100 + '%;top:' + y * 100 + '%;width:' +
        (clamp(box.x + box.w, 1) - x) * 100 + '%;height:' +
        (clamp(box.y + box.h, 1) - y) * 100 + '%'
    }
  })
  const exploratory = (Array.isArray(meta.exploratory) ? meta.exploratory : []).filter(box =>
    Number.isInteger(box.slice) && box.slice >= 0 && box.slice < meta.depth &&
    [box.x, box.y, box.w, box.h, box.hu].every(Number.isFinite) &&
    box.w > 0 && box.h > 0 && box.x < 1 && box.y < 1 && box.x + box.w > 0 && box.y + box.h > 0
  ).map((box,i) => {
    const x=clamp(box.x,1), y=clamp(box.y,1)
    return {key:'c'+i, slice:box.slice,label:box.label,hu:Math.round(box.hu),
      style:'left:'+x*100+'%;top:'+y*100+'%;width:'+(clamp(box.x+box.w,1)-x)*100+'%;height:'+(clamp(box.y+box.h,1)-y)*100+'%'}
  })
  return {
    depth: meta.depth, center: clamp(center, meta.depth - 1),
    size: meta.width + ' × ' + meta.height, ratio: 100 * meta.height / meta.width,
    spacing: Array.isArray(meta.spacing) ? meta.spacing.map(n => Number(n.toFixed(3))).join(' × ') : '未记录',
    exploratory, candidateMarked: Array.from(new Set(exploratory.map(box => box.slice))).sort((a,b)=>a-b), boxes, marked: Array.from(new Set(boxes.map(box => box.slice))).sort((a, b) => a - b)
  }
}

function versions(row) {
  return (row.reports || []).slice().sort((a, b) => b.version - a.version)
    .map(report => ({
      version: report.version, content: report.content,
      caption: row.offline ? '教学示例 V' + report.version : 'V' + report.version + '   ' + dateText(report.created_at) + (report.current === false ? ' · 早期结果' : '')
    }))
}

module.exports = { busy, summary, filter, layers, versions, statusNames }
