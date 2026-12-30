const api = require('../../lib/api')
const reader = require('../../lib/reader')
const { summary, layers, versions } = require('../../lib/view')

Page({
  ...reader,
  data: {
    row: null, error: '', loading: true, tab: 'image',
    volume: null, index: 0, showBoxes: true, frames: [], boxes: [],
    frameLoaded: false, imageError: '',
    captions: [], report: null, reportIndex: 0
  },
  onLoad() {
    this.caseId = api.selection()
    this.sequence = 0
  },
  read() {
    return api.detail(this.caseId)
  },
  present(item) {
    const row = summary(item)
    row.error = item.error
    row.model = item.meta && item.meta.model
    const volume = layers(item.meta)
    this.annotations = volume ? volume.boxes : []
    if (volume) delete volume.boxes
    // 保留当前阅览位置，避免刷新时误把历史版本替换为最新报告。
    const prev = this.data.report
    this.reports = versions(item)
    const reportIndex = Math.max(0, prev ? this.reports.findIndex(r => r.version === prev.version) : 0)
    const index = volume && this.data.volume && this.data.index < volume.depth
      ? this.data.index : volume ? volume.center : 0
    this.stopPreview()
    this.setData({
      row, volume, index, frames: [], boxes: [], imageError: '', frameLoaded: false,
      captions: this.reports.map(r => r.caption), reportIndex,
      report: this.reports[reportIndex] || null
    })
    if (volume && this.data.tab === 'image') this.loadSlice(index)
    return row.busy
  },
  clearContent() {
    this.stopPreview()
    this.reports = []
    this.annotations = []
    this.setData({ row: null, volume: null, frames: [], boxes: [], report: null, captions: [] })
  },
  showTab(event) {
    const tab = event.currentTarget.dataset.tab
    if (tab === this.data.tab) return
    this.setData({ tab })
    if (tab === 'image' && this.data.volume && !this.data.frames.length) this.retrySlice()
  },
  chooseReport(event) {
    const reportIndex = Number(event.detail.value)
    if (this.reports[reportIndex]) this.setData({ reportIndex, report: this.reports[reportIndex] })
  },
  toggleBoxes(event) {
    this.setData({ showBoxes: event.detail.value })
  },
  step(event) {
    this.loadSlice(this.data.index + Number(event.currentTarget.dataset.step), 100)
  },
  slide(event) {
    this.loadSlice(Number(event.detail.value))
  },
  jump(event) {
    this.loadSlice(Number(event.currentTarget.dataset.index))
  },
  retrySlice() {
    this.loadSlice(this.data.index)
  },
  stopPreview() {
    this.sequence++
    clearTimeout(this.debounce)
  },
  loadSlice(index, delay = 0) {
    const { volume } = this.data
    if (!volume || !Number.isInteger(index) || index < 0 || index >= volume.depth) return
    this.stopPreview()
    const ticket = this.sequence
    this.setData({
      index, frames: [], imageError: '', frameLoaded: false,
      boxes: this.annotations.filter(box => box.slice === index)
    })
    const owner = api.user()
    const active = () => this.visible && ticket === this.sequence && owner === api.user()
    this.debounce = setTimeout(async () => {
      try {
        const src = await api.slice(this.caseId, index)
        if (active()) this.setData({ frames: [{ ticket, src }] })
      } catch (err) {
        if (!active()) return
        if (err.code === 403) {
          this.clearContent()
          this.setData({ error: err.message })
        } else {
          this.setData({ imageError: err.message })
        }
      }
    }, delay)
  },
  decoded(event) {
    if (Number(event.currentTarget.dataset.ticket) !== this.sequence) return
    const { width, height } = event.detail
    if (!(width > 0 && height > 0)) return this.decodeFailed(event)
    this.setData({ frameLoaded: true, 'volume.ratio': 100 * height / width })
  },
  decodeFailed(event) {
    if (Number(event.currentTarget.dataset.ticket) !== this.sequence) return
    this.setData({ frames: [], frameLoaded: false, imageError: '无法显示此切片' })
  }
})
