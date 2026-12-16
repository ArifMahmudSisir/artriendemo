import SuitPreview from '../components/SuitPreview.jsx'

const HERO = [
  {
    fabric: { id: 'h1', color: '#1f2a44', pattern: 'solid' },
    props: { category: 'two_piece', lapel: 'notch', buttons: 'sb2' },
    scene: { backdrop: '#d9d6d0', shirt: '#f4f4f2', tie: '#5b2333', square: true },
  },
  {
    fabric: { id: 'h2', color: '#8a8678', pattern: 'glencheck' },
    props: { category: 'three_piece', lapel: 'peak', buttons: 'sb1', finishColor: '#9a7148' },
    scene: { backdrop: '#c9a27a', shirt: '#dfe8f2', tie: '#1f3350', square: false },
  },
  {
    fabric: { id: 'h3', color: '#7a5a3a', pattern: 'herringbone' },
    props: { category: 'sport_jacket', lapel: 'notch', buttons: 'sb2', trousers: { color: '#2c3e5c', kind: 'jeans' } },
    scene: { backdrop: '#a9b79a', shirt: '#f7f3ea', tie: null, square: true },
  },
]

const STEPS = [
  ['Choose the garment', 'Sport jacket, two-piece or three-piece suit'],
  ['Pick a cloth', 'Browse the collection or upload a photo of your own fabric'],
  ['Shape the details', 'Lapels, buttons, finishes, and trousers or jeans'],
  ['See it on you', 'Upload a photo and get four AI previews for $1, credited back when you order'],
]

export default function Landing() {
  return (
    <div className="landing">
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">Made to measure</p>
          <h1>See your suit before a single stitch is cut</h1>
          <p className="lede">
            Choose from our cloths or bring your own, set every detail, and preview the finished garment on your own
            photo.
          </p>
          <div className="hero-actions">
            <a className="btn primary" href="#/design">
              Start designing
            </a>
            <a className="btn ghost" href="#/admin">
              View admin panel
            </a>
          </div>
        </div>
        <div className="hero-figures">
          {HERO.map((h) => (
            <SuitPreview key={h.fabric.id} fabric={h.fabric} scene={h.scene} {...h.props} />
          ))}
        </div>
      </section>
      <section className="how">
        {STEPS.map(([title, text], i) => (
          <div key={title} className="how-step">
            <span className="how-num">{String(i + 1).padStart(2, '0')}</span>
            <h3>{title}</h3>
            <p>{text}</p>
          </div>
        ))}
      </section>
    </div>
  )
}
