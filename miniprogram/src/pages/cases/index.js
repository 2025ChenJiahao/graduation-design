const api = require('../../lib/api')
const reader = require('../../lib/reader')
const { summary, filter, busy, statusNames } = require('../../lib/view')

Page({
  ...reader,
  data: {
    loading: true, error: '', loaded: false, username: '',
    keyword: '', status: '', rows: [], total: 0, pending: 0, reportReady: 0, offline: false,
    filters: [{ key: '', label: '全部' }].concat(
      [{key:'pending',label:'处理中'}, {key:'ready',label:'待分析'}, {key:'done',label:'已完成'}, {key:'failed',label:'失败'}, {key:'reports',label:'有报告'}]
    )
  },
  onLoad() {
    this.all = []
    const user = api.user()
    if (user) this.setData({ username: user.username, offline: user.role === 'demo' })
  },
  read: api.cases,
  present(rows) {
    this.all = rows.map(summary)
    const pending = rows.filter(busy).length
    this.setData({ loaded: true, total: rows.length, pending, reportReady: this.all.filter(row=>row.reportCount>0).length })
    this.search()
    return pending > 0
  },
  clearContent() {
    this.all = []
    this.setData({ loaded: false, rows: [], total: 0, pending: 0, reportReady: 0 })
  },
  search(keyword = this.data.keyword, status = this.data.status) {
    this.setData({ keyword, status, rows: filter(this.all, keyword, status) })
  },
  type(event) {
    this.search(event.detail.value)
  },
  changeStatus(event) {
    this.search(this.data.keyword, event.currentTarget.dataset.status)
  },
  clearQuery() { this.search('') },
  resetFilters() { this.search('', '') },
  assistant() { wx.navigateTo({ url: '/pages/assistant/index' }) },
  openCase(event) {
    api.select(event.currentTarget.dataset.id)
    wx.navigateTo({ url: '/pages/detail/index' })
  },
  signOut() {
    wx.showModal({
      title: '退出工作台？', content: (api.user() || {}).role === 'demo' ? '返回教学入口和登录页。' : '本机将清空当前会话，查看病例需重新登录。',
      confirmText: '退出', confirmColor: '#006b60',
      success: result => {
        if (result.confirm) {
          this.onHide()
          this.clearContent()
          api.logout()
        }
      }
    })
  }
})
