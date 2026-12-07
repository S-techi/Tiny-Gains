function ComingSoon({ title, icon = 'bi-flower1', message }) {
  return (
    <div className="tg-card tg-empty">
      <i className={`bi ${icon}`} aria-hidden="true"></i>
      <h2>{title}</h2>
      <p>{message || 'This page is being built. It will be ready soon.'}</p>
    </div>
  )
}

export default ComingSoon