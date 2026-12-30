// 本地联调用合成病例。真机请改为受信任的 HTTPS 服务，保留 /api。
module.exports = {
  baseUrl: 'http://127.0.0.1:8765/api',
  pollMs: 4000,
  sliceFile: index => 'slice_' + index + '.png'
}
