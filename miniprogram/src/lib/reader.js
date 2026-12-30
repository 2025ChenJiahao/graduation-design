const api = require('./api')
const { pollMs } = require('../config')

// 每次展示、手动重试或刷新都让前一次请求失效。只有可见页面可以续订轮询。
function stop() {
  this.visible = false
  this.generation++
  clearTimeout(this.timer)
  if (this.stopPreview) this.stopPreview()
}

module.exports = {
  onShow() {
    wx.hideShareMenu()
    if (!api.user()) {
      wx.reLaunch({ url: '/pages/login/index' })
      return
    }
    this.visible = true
    this.generation = this.generation || 0
    this.refresh()
  },
  onHide: stop,
  onUnload: stop,
  onPullDownRefresh() {
    this.refresh()
  },
  async refresh() {
    if (!this.visible) return
    clearTimeout(this.timer)
    const ticket = ++this.generation
    const owner = api.user()
    const active = () => this.visible && ticket === this.generation && owner === api.user()
    this.setData({ loading: true, error: '' })
    try {
      const row = await this.read()
      if (!active()) return
      if (this.present(row)) this.timer = setTimeout(() => this.refresh(), pollMs)
    } catch (err) {
      if (!active()) return
      if (err.code === 403 || err.code === 404) this.clearContent()
      this.setData({ error: err.message })
    } finally {
      if (active()) {
        this.setData({ loading: false })
        wx.stopPullDownRefresh()
      }
    }
  }
}
