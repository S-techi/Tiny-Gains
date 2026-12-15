// Turns any picture the person chooses into a small square JPEG, right in the browser,
// so only a few kilobytes are ever sent to the server.

const MAX_FILE_BYTES = 10 * 1024 * 1024 // refuse anything over 10 MB before even opening it

export async function squarePicture(file, size = 256) {
  if (!file || !file.type.startsWith('image/')) {
    throw new Error('Please choose a picture file, like a JPEG or PNG.')
  }
  if (file.size > MAX_FILE_BYTES) {
    throw new Error('That picture is too big. Please choose one under 10 MB.')
  }

  let bitmap
  try {
    bitmap = await createImageBitmap(file) // also turns photos the right way up
  } catch {
    throw new Error('We could not open that picture. Please try a JPEG or PNG.')
  }

  // Take the biggest square from the middle, then shrink it
  const side = Math.min(bitmap.width, bitmap.height)
  const canvas = document.createElement('canvas')
  canvas.width = size
  canvas.height = size
  const context = canvas.getContext('2d')
  context.fillStyle = '#ffffff' // a JPEG has no see-through parts, so transparent pictures get white
  context.fillRect(0, 0, size, size)
  context.drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, size, size)
  if (bitmap.close) bitmap.close()

  return canvas.toDataURL('image/jpeg', 0.85)
}