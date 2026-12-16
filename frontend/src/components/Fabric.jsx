// Shared SVG fabric patterns, used by swatches and the suit preview.

export function shade(hex, amt) {
  const n = parseInt(hex.slice(1), 16)
  let r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255
  const t = amt < 0 ? 0 : 255
  const p = Math.abs(amt)
  r = Math.round((t - r) * p + r)
  g = Math.round((t - g) * p + g)
  b = Math.round((t - b) * p + b)
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1)}`
}

const isLight = (hex) => {
  const n = parseInt(hex.slice(1), 16)
  return ((n >> 16) & 255) * 0.3 + ((n >> 8) & 255) * 0.59 + (n & 255) * 0.11 > 150
}

export function FabricPattern({ id, fabric, scale = 1 }) {
  const c = fabric.color
  const line = isLight(c) ? shade(c, -0.25) : shade(c, 0.35)
  const dark = shade(c, -0.3)
  const s = scale

  switch (fabric.pattern) {
    case 'image':
      return (
        <pattern id={id} width={90 * s} height={90 * s} patternUnits="userSpaceOnUse">
          <image href={fabric.image_url} width={90 * s} height={90 * s} preserveAspectRatio="xMidYMid slice" />
        </pattern>
      )
    case 'pinstripe':
      return (
        <pattern id={id} width={9 * s} height={10} patternUnits="userSpaceOnUse">
          <rect width={9 * s} height={10} fill={c} />
          <line x1={4.5 * s} y1="0" x2={4.5 * s} y2="10" stroke={line} strokeWidth={0.5 * s} />
        </pattern>
      )
    case 'chalkstripe':
      return (
        <pattern id={id} width={14 * s} height={10} patternUnits="userSpaceOnUse">
          <rect width={14 * s} height={10} fill={c} />
          <line x1={7 * s} y1="0" x2={7 * s} y2="10" stroke={line} strokeWidth={1.3 * s} strokeOpacity="0.55" />
        </pattern>
      )
    case 'windowpane':
      return (
        <pattern id={id} width={34 * s} height={34 * s} patternUnits="userSpaceOnUse">
          <rect width={34 * s} height={34 * s} fill={c} />
          <path d={`M0 ${17 * s}H${34 * s}M${17 * s} 0V${34 * s}`} stroke={line} strokeWidth={1 * s} />
        </pattern>
      )
    case 'birdseye':
      return (
        <pattern id={id} width={5 * s} height={5 * s} patternUnits="userSpaceOnUse">
          <rect width={5 * s} height={5 * s} fill={c} />
          <circle cx={2.5 * s} cy={2.5 * s} r={0.7 * s} fill={line} fillOpacity="0.7" />
        </pattern>
      )
    case 'herringbone':
      return (
        <pattern id={id} width={10 * s} height={10 * s} patternUnits="userSpaceOnUse">
          <rect width={10 * s} height={10 * s} fill={c} />
          <path d={`M0 0L${5 * s} ${5 * s}L0 ${10 * s}`} fill="none" stroke={line} strokeWidth={1.6 * s} strokeOpacity="0.35" />
          <path d={`M${5 * s} 0L${10 * s} ${5 * s}L${5 * s} ${10 * s}`} fill="none" stroke={dark} strokeWidth={1.6 * s} strokeOpacity="0.5" />
        </pattern>
      )
    case 'glencheck': {
      const w = 28 * s
      const thin = [2, 4, 6, 8].map((v) => v * s)
      const band = [16, 18, 20, 22, 24].map((v) => v * s)
      return (
        <pattern id={id} width={w} height={w} patternUnits="userSpaceOnUse">
          <rect width={w} height={w} fill={c} />
          {thin.map((v) => (
            <g key={v} stroke={line} strokeWidth={0.6 * s} strokeOpacity="0.6">
              <line x1={v} y1="0" x2={v} y2={w} />
              <line x1="0" y1={v} x2={w} y2={v} />
            </g>
          ))}
          {band.map((v) => (
            <g key={v} stroke={dark} strokeWidth={0.9 * s} strokeOpacity="0.45">
              <line x1={v} y1="0" x2={v} y2={w} />
              <line x1="0" y1={v} x2={w} y2={v} />
            </g>
          ))}
          <line x1={12 * s} y1="0" x2={12 * s} y2={w} stroke="#6e8bb3" strokeWidth={0.5 * s} strokeOpacity="0.5" />
        </pattern>
      )
    }
    default:
      return (
        <pattern id={id} width="10" height="10" patternUnits="userSpaceOnUse">
          <rect width="10" height="10" fill={c} />
        </pattern>
      )
  }
}

// Pinking-shear edge, like a cut cloth sample. Used only on swatches.
function pinkedPoints(size = 64, tooth = 4, depth = 2) {
  const pts = []
  for (let x = 0; x <= size; x += tooth / 2) pts.push([x, (x / (tooth / 2)) % 2 ? depth : 0])
  for (let y = 0; y <= size; y += tooth / 2) pts.push([(y / (tooth / 2)) % 2 ? size - depth : size, y])
  for (let x = size; x >= 0; x -= tooth / 2) pts.push([x, (x / (tooth / 2)) % 2 ? size - depth : size])
  for (let y = size; y >= 0; y -= tooth / 2) pts.push([(y / (tooth / 2)) % 2 ? depth : 0, y])
  return pts
}
const PINKED = pinkedPoints()
const PINKED_SVG = PINKED.map((p) => p.join(',')).join(' ')
export const PINKED_CSS = `polygon(${PINKED.map(([x, y]) => `${(x / 64) * 100}% ${(y / 64) * 100}%`).join(', ')})`

export function Swatch({ fabric, size = 64 }) {
  const id = `sw-${fabric.id}`
  return (
    <svg className="swatch-svg" viewBox="0 0 64 64" width={size} height={size} aria-hidden="true">
      <defs>
        <FabricPattern id={id} fabric={fabric} scale={0.8} />
        <linearGradient id={`${id}-sheen`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity="0.14" />
          <stop offset="1" stopColor="#000" stopOpacity="0.18" />
        </linearGradient>
      </defs>
      <polygon points={PINKED_SVG} fill={`url(#${id})`} />
      <polygon points={PINKED_SVG} fill={`url(#${id}-sheen)`} />
    </svg>
  )
}
