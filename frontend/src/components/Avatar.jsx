// The person's picture, or their initials when they have not chosen one.
function initialsOf(name) {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  const first = parts[0][0]
  const last = parts.length > 1 ? parts[parts.length - 1][0] : ''
  return (first + last).toUpperCase()
}

function Avatar({ user, size = 32 }) {
  const style = { width: size, height: size, fontSize: Math.round(size * 0.4) }

  if (user && user.avatar) {
    // The name is always shown beside it, so the picture itself is decoration
    return <img className="tg-avatar" style={style} src={user.avatar} alt="" />
  }
  return (
    <span className="tg-avatar tg-avatar-initials" style={style} aria-hidden="true">
      {initialsOf(user && user.name)}
    </span>
  )
}

export default Avatar