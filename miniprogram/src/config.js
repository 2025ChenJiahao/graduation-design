// 本地源码默认只使用模拟器；正式 HTTPS 地址由 prepare-preview.cjs --production 注入。
module.exports = {
  mode: 'local',
  baseUrl: 'http://127.0.0.1:8765/api',
  pollMs: 4000,
  sliceFile: index => 'slice_' + index + '.png'
}
