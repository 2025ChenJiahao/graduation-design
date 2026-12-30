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
    busy: busy(row), stage: row.stage, progress: clamp(Math.round(row.progress), 100),
    evaluated,
    evaluation: evaluated ? '已评估' : '未评估',
    reportCount: (row.reports || []).length
  }
}

function filter(rows, keyword, status) {
  const query = keyword.trim().toLowerCase()
  return rows.filter(row => (!status || row.status === status) &&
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
  return {
    depth: meta.depth, center: clamp(center, meta.depth - 1),
    size: meta.width + ' × ' + meta.height, ratio: 100 * meta.height / meta.width,
    spacing: meta.spacing.map(n => Number(n.toFixed(3))).join(' × '),
    boxes, marked: Array.from(new Set(boxes.map(box => box.slice))).sort((a, b) => a - b)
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
