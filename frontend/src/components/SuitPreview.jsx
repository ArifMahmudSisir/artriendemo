import { useId } from 'react'
import { FabricPattern, shade } from './Fabric.jsx'

// Illustrated stand-in for the AI image. In production the API returns an
// OpenAI-generated photo; here we draw the selected garment so every choice
// is visible in the prototype.

const BREAK_Y = { sb1: 214, sb2: 200, sb3: 172, db6: 206 }
const MIRROR = 'translate(300 0) scale(-1 1)'

function lapelPath(style, by) {
  if (style === 'peak')
    return `M126 68 L150 ${by} L110 142 Q99 118 96 92 L114 101 L111 86 Q116 74 126 68 Z`
  if (style === 'shawl') return `M126 68 L150 ${by} Q110 152 106 112 Q106 80 126 68 Z`
  return `M126 68 L150 ${by} L112 140 Q104 120 104 104 L117 99 L110 86 Q116 74 126 68 Z`
}

function buttonPositions(style, by) {
  if (style === 'db6')
    return [[134, 224], [166, 224], [134, 258], [166, 258], [124, 192], [176, 192]]
  if (style === 'sb3') return [[150, 182], [150, 216], [150, 250]]
  if (style === 'sb2') return [[150, by + 8], [150, by + 46]]
  return [[150, by + 8]]
}

const LEG_L = 'M72 322 L149 322 L144 505 L92 505 Z'
const LEG_R = 'M151 322 L228 322 L208 505 L156 505 Z'
const TORSO = 'M126 68 L66 92 Q58 98 60 120 L64 332 Q150 344 236 332 L240 120 Q242 98 234 92 L174 68 Z'
const SLEEVE = 'M66 92 Q44 100 42 150 L34 318 L62 322 L72 180 Z'

export default function SuitPreview({
  fabric,
  category = 'two_piece',
  lapel = 'notch',
  buttons = 'sb2',
  finishColor = '#2b1d14',
  trousers = null,
  scene = { backdrop: '#e4e0d8', shirt: '#f4f4f2', tie: '#5b2333', square: true },
  photoUrl = null,
  className = '',
}) {
  const uid = useId().replace(/:/g, '')
  const fab = `fab-${uid}`
  if (!fabric) return null

  const by = BREAK_Y[buttons] ?? 200
  const edge = shade(fabric.color === '#6b6b6b' ? '#333333' : fabric.color, -0.45)
  const matching = category !== 'sport_jacket' || !trousers
  const trouserFill = matching ? `url(#${fab})` : trousers.color
  const isJeans = !matching && trousers.kind === 'jeans'
  const darkScene = parseInt(scene.backdrop.slice(1, 3), 16) < 80

  // Where the waistcoat opening meets the jacket opening.
  const vy = 100
  const vxl = 126 + (24 * (vy - 68)) / (by - 68)

  return (
    <svg className={`suit ${className}`} viewBox="0 0 300 540" role="img" aria-label="Suit preview">
      <defs>
        <FabricPattern id={fab} fabric={fabric} />
        <linearGradient id={`shade-${uid}`} x1="0" x2="1">
          <stop offset="0" stopColor="#fff" stopOpacity="0.1" />
          <stop offset="0.45" stopColor="#fff" stopOpacity="0" />
          <stop offset="1" stopColor="#000" stopOpacity="0.28" />
        </linearGradient>
        <radialGradient id={`bg-${uid}`} cx="0.5" cy="0.35" r="0.75">
          <stop offset="0" stopColor={shade(scene.backdrop, darkScene ? 0.12 : 0.18)} />
          <stop offset="1" stopColor={shade(scene.backdrop, -0.12)} />
        </radialGradient>
        <clipPath id={`head-${uid}`}>
          <circle cx="150" cy="36" r="31" />
        </clipPath>
      </defs>

      <rect width="300" height="540" fill={`url(#bg-${uid})`} />
      <ellipse cx="150" cy="516" rx="110" ry="12" fill="#000" opacity="0.18" />

      {/* head and neck */}
      <rect x="139" y="56" width="22" height="22" rx="6" fill="#c9ab8f" />
      {photoUrl ? (
        <g>
          <circle cx="150" cy="36" r="32" fill="#fff" opacity="0.8" />
          <image href={photoUrl} x="118" y="4" width="64" height="64" preserveAspectRatio="xMidYMid slice" clipPath={`url(#head-${uid})`} />
        </g>
      ) : (
        <ellipse cx="150" cy="34" rx="24" ry="29" fill="#d4c3b0" />
      )}

      {/* trousers and shoes */}
      <path d={LEG_L} fill={trouserFill} />
      <path d={LEG_R} fill={trouserFill} />
      <path d={LEG_L} fill={`url(#shade-${uid})`} />
      <path d={LEG_R} fill={`url(#shade-${uid})`} />
      {isJeans ? (
        <g stroke="#c98b3c" strokeWidth="0.8" strokeDasharray="2 2" fill="none" opacity="0.8">
          <path d="M76 330 L96 500" />
          <path d="M224 330 L204 500" />
        </g>
      ) : (
        <g stroke="#000" strokeOpacity="0.22" strokeWidth="0.8">
          <path d="M112 335 L118 503" />
          <path d="M188 335 L182 503" />
        </g>
      )}
      <ellipse cx="116" cy="509" rx="30" ry="9" fill="#2a1c14" />
      <ellipse cx="184" cy="509" rx="30" ry="9" fill="#2a1c14" />

      {/* back collar */}
      <path d="M126 68 L140 60 L160 60 L174 68 Z" fill={`url(#${fab})`} />

      {/* sleeves */}
      {[null, MIRROR].map((t) => (
        <g key={t ?? 'l'} transform={t ?? undefined}>
          <path d={SLEEVE} fill={`url(#${fab})`} />
          <path d={SLEEVE} fill="#000" opacity="0.14" />
          <path d="M42 302 L36 304" stroke={edge} strokeWidth="0.8" />
          <ellipse cx="48" cy="326" rx="11" ry="9" fill="#c9ab8f" />
        </g>
      ))}

      {/* torso */}
      <path d={TORSO} fill={`url(#${fab})`} />
      <path d={TORSO} fill={`url(#shade-${uid})`} />

      {/* shirt and tie */}
      <path d={`M126 68 L174 68 L150 ${by} Z`} fill={scene.shirt} />
      <path d="M150 72 L129 64 L137 92 Z" fill={shade(scene.shirt, -0.06)} />
      <path d="M150 72 L171 64 L163 92 Z" fill={shade(scene.shirt, -0.06)} />
      {scene.tie && (
        <g fill={scene.tie}>
          <path d="M145 73 L155 73 L153 86 L147 86 Z" />
          <path d={`M147 86 L153 86 L159 ${by} L141 ${by} Z`} />
        </g>
      )}

      {/* waistcoat */}
      {category === 'three_piece' && (
        <g>
          <path d={`M${vxl} ${vy} L150 136 L${300 - vxl} ${vy} L150 ${by} Z`} fill={`url(#${fab})`} />
          <path d={`M${vxl} ${vy} L150 136 L${300 - vxl} ${vy} L150 ${by} Z`} fill="#000" opacity="0.1" />
          {[148, 162, 176, 190].filter((y) => y < by - 4).map((y) => (
            <circle key={y} cx="150" cy={y} r="2" fill={finishColor} />
          ))}
        </g>
      )}

      {/* lapels */}
      {[null, MIRROR].map((t) => (
        <g key={t ?? 'l'} transform={t ?? undefined}>
          <path d={lapelPath(lapel, by)} fill={`url(#${fab})`} stroke={edge} strokeWidth="0.9" />
          <path d={lapelPath(lapel, by)} fill="#fff" opacity="0.05" />
        </g>
      ))}

      {/* front edges, pockets */}
      <g stroke={edge} strokeWidth="1.1" fill="none">
        {buttons === 'db6' ? (
          <path d={`M150 ${by} L176 ${by + 12} L176 336`} />
        ) : (
          <>
            <path d={`M150 ${by} L150 300 Q148 324 124 336`} />
            <path d={`M150 ${by} L150 300 Q152 324 176 336`} />
          </>
        )}
        <path d="M78 268 L122 266" />
        <path d="M178 266 L222 268" />
        <path d="M184 150 L214 146" />
        <path d="M100 120 L96 300" strokeOpacity="0.4" />
        <path d="M200 120 L204 300" strokeOpacity="0.4" />
      </g>
      <g fill={`url(#${fab})`} stroke={edge} strokeWidth="0.6">
        <path d="M78 268 L122 266 L122 279 L79 281 Z" />
        <path d="M178 266 L222 268 L221 281 L178 279 Z" />
      </g>
      {scene.square && <path d="M188 149 L196 138 L201 147 L207 137 L212 146 Z" fill={shade(scene.shirt, -0.08)} />}

      {/* buttons */}
      {buttonPositions(buttons, by).map(([x, y]) => (
        <g key={`${x}-${y}`}>
          <circle cx={x} cy={y} r="3.6" fill={finishColor} stroke="#000" strokeOpacity="0.35" strokeWidth="0.5" />
          <circle cx={x - 0.8} cy={y - 0.8} r="1" fill="#fff" opacity="0.35" />
        </g>
      ))}
    </svg>
  )
}
