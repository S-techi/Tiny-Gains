// Browser side of push notifications. Nothing here talks to our server; see api/reminders.js.

export function pushSupported() {
  return (
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  )
}

export function permissionState() {
  return typeof Notification === 'undefined' ? 'unsupported' : Notification.permission
}

// The public key arrives as url-safe base64. The browser wants raw bytes.
function keyToBytes(base64) {
  const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4)
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(raw, (char) => char.charCodeAt(0))
}

function sameBytes(buffer, bytes) {
  if (!buffer) return false
  const a = new Uint8Array(buffer)
  return a.length === bytes.length && a.every((value, index) => value === bytes[index])
}

// The push subscription of this browser, or null if there is none
export async function getThisDeviceSubscription() {
  if (!pushSupported()) return null
  const registration = await navigator.serviceWorker.getRegistration()
  return registration ? registration.pushManager.getSubscription() : null
}

// Asks permission (only call this from a button press), then subscribes this browser.
// Returns { ok: true, subscription } or { ok: false, reason: 'denied' | 'default' }.
export async function subscribeThisDevice(publicKey) {
  const permission = await Notification.requestPermission()
  if (permission !== 'granted') return { ok: false, reason: permission }

  await navigator.serviceWorker.register('/sw.js')
  const registration = await navigator.serviceWorker.ready
  const key = keyToBytes(publicKey)

  let subscription = await registration.pushManager.getSubscription()
  // If the server's key ever changes, an old subscription would stop working: start fresh.
  if (subscription && !sameBytes(subscription.options && subscription.options.applicationServerKey, key)) {
    await subscription.unsubscribe()
    subscription = null
  }
  if (!subscription) {
    subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: key,
    })
  }
  return { ok: true, subscription: subscription.toJSON() }
}

// Stops notifications on this browser. Returns the old endpoint so the server can forget it.
export async function unsubscribeThisDevice() {
  const subscription = await getThisDeviceSubscription()
  if (!subscription) return null
  const endpoint = subscription.endpoint
  await subscription.unsubscribe()
  return endpoint
}