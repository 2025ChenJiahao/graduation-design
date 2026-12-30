// No login, token or network calls. Only the bundled analytical phantom is accessible.
const meta = require('../teaching/meta')

function sample() {
  const created = new Date().toISOString()
  return {
    id: 'DEMO-CTA', name: '离线教学 · 冠脉体模', created_at: created,
    demo: true, offline: true, status: 'done', progress: 100,
    stage: '内置合成切片 · 未连接服务器', meta, model: null, error: null,
    reports: [
      {version: 1, created_at: created, current: false,
        content: '教学示例 1　沿层观察\n\n从第一层开始滑动。留意相邻层面中高亮结构的位置和大小如何变化。'},
      {version: 2, created_at: created, current: true,
        content: '教学示例 2　标记定位\n\n选择第 7 层，切换示例框并对比前后切片。标记来自合成体模的预设坐标，不是检测结果或诊断。'}
    ]
  }
}

module.exports = { sample }
