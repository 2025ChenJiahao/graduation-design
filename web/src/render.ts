import { cache, imageLoader, utilities } from '@cornerstonejs/core'

let nextId = 0
export async function axial(bitmap: ImageBitmap) {
  const canvas = document.createElement('canvas')
  canvas.width = bitmap.width
  canvas.height = bitmap.height
  const context = canvas.getContext('2d')!
  context.drawImage(bitmap,0,0)
  const rgba = context.getImageData(0,0,bitmap.width,bitmap.height).data
  const pixels = new Uint8Array(bitmap.width * bitmap.height)
  for (let index = 0; index < pixels.length; index++) pixels[index] = rgba[index * 4]
  const id = 'local:cta-' + nextId++
  const image = imageLoader.createAndCacheLocalImage(id, {
    dimensions: [bitmap.width,bitmap.height], scalarData: pixels, spacing: [1,1]
  })
  try {
    Object.assign(image,{ windowCenter: 128, windowWidth: 256, slope: 1, intercept: 0, minPixelValue: 0, maxPixelValue: 255 })
    await utilities.renderToCanvasCPU(canvas,image,'CT')
    return canvas
  } finally { cache.removeImageLoadObject(id) }
}
