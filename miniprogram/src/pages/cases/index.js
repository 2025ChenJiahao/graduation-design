const api = require('../../lib/api')
const reader = require('../../lib/reader')
const { summary, filter, busy, statusNames } = require('../../lib/view')

Page({
  ...reader,
  data: {
    loading: true, error: '', loaded: false, username: '',
    keyword: '', status: '', rows: [], total: 0, pending: 0,
    filters: [{ key: '', label: '全部' }].concat(
      ['running', 'queued', 'ready', 'done', 'failed'].map(key => ({ key, label: statusNames[key] }))
    )
  },
  onLoad() {
    this.all = []
    const user = api.user()
    if (user) this.setData({ username: user.username })
  },
  read: api.cases,
  present(rows) {
    this.all = rows.map(summary)
    const pending = rows.filter(busy).length
    this.setData({ loaded: true, total: rows.length, pending })
    this.search()
    return pending > 0
  },
  clearContent() {
    this.all = []
    this.setData({ loaded: false, rows: [], total: 0, pending: 0 })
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
