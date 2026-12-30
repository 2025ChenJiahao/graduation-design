const api = require('../../lib/api')

Page({
  data: { busy: false, error: '', username: '', password: '', visible: false },
  onLoad(options) {
    wx.hideShareMenu()
    if (options.expired) this.setData({ error: '登录已过期，请重新登录' })
  },
  input(event) {
    this.setData({ [event.currentTarget.dataset.field]: event.detail.value, error: '' })
  },
  toggle() {
    this.setData({ visible: !this.data.visible })
  },
  offline() {
    if (this.data.busy) return
    this.setData({ busy: true, password: '', username: '', error: '', visible: false })
    try {
      api.startTeaching()
      wx.reLaunch({ url: '/pages/cases/index', fail: () => api.logout() })
    } catch (err) {
      this.setData({ busy: false, error: err.message })
    }
  },
  async submit() {
    const { username, password, busy } = this.data
    if (busy) return
    if (!username.trim() || !password) {
      this.setData({ error: '请填写账号和密码' })
      return
    }
    this.setData({ busy: true, error: '', visible: false })
    try {
      await api.login(username.trim(), password)
      this.setData({ password: '' })
      wx.reLaunch({
        url: '/pages/cases/index',
        fail: () => this.setData({ busy: false, error: '工作台打开失败，请重试' })
      })
    } catch (err) {
      this.setData({ error: err.message, busy: false, password: '' })
    }
  }
})
