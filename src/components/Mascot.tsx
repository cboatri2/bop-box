import { useId, type ReactNode } from 'react'
import { useSeason, type Hat } from '../lib/season'
import type { Accessory } from '../lib/store'

export type Mood = 'happy' | 'singing' | 'sleepy' | 'wow'

type Props = {
  size?: number
  mood?: Mood
  accessory?: Accessory
  bop?: boolean // dance to the music
  notes?: boolean // float music notes
  className?: string
  /** Wear today's holiday hat (off for the accessory picker, so kids see what they're choosing). */
  seasonal?: boolean
}

const INK = '#3A2648'
const CREAM = '#FFF6EE'
const LINE = { stroke: INK, strokeWidth: 3.5, strokeLinejoin: 'round', strokeLinecap: 'round' } as const

// Mochi is drawn on a 200-wide canvas. The box the component sizes (`size` × `size`) shows x 20..180, y 56..216:
// the body, arms, feet and shadow. The svg reaches past it (hats, ears, z's) so nothing is clipped on iPhone,
// where overflow outside an <svg> isn't reliably painted.
const BOX = { x: 20, y: 56, w: 160 }
const VIEW = { x: -12, w: 224, y: -24, h: 250 }
const BODY = 'M100 66c48 0 72 36 72 74 0 36-30 56-72 56s-72-20-72-56c0-38 24-74 72-74z'
/** Hats and the bow and crown are drawn for the old 120-box head (brim centred on 60, 41); this places them on Mochi. */
const ON_HEAD = 'translate(18.4 38.2) scale(1.36)'
/** The Santa hat is pulled down over the head, so it sits a little higher to keep the brim clear of the eyes. */
const SANTA_ON_HEAD = 'translate(18.4 30.4) scale(1.36)'
/** The beanie is pulled over the whole top of Mochi's wide head. */
const BEANIE_ON_HEAD = 'translate(4 31) scale(1.6)'
const hatPlace = (hat: Hat) => (hat === 'santa' ? SANTA_ON_HEAD : hat === 'beanie' ? BEANIE_ON_HEAD : ON_HEAD)

/** "Mochi", the little music buddy: a soft dumpling in a cozy sweater that follows the kid's theme color. */
export function Mascot({ size = 96, mood = 'happy', accessory = 'headphones', bop, notes, className = '', seasonal = true }: Props) {
  const season = useSeason()
  const clip = useId()
  const hat = seasonal ? season?.hat : undefined
  // A holiday hat takes the place of a bow, crown or kitty ears. Headphones stay on, except under the Santa hat,
  // which is pulled down over Mochi's whole head.
  if (hat && (accessory !== 'headphones' || hat === 'santa')) accessory = 'none' as Accessory
  const k = size / BOX.w
  const big = mood === 'wow'
  return (
    <span
      className={`mascot ${bop ? 'is-bopping' : mood === 'sleepy' ? 'is-sleepy' : 'is-idle'} ${className}`}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      {notes && (
        <span className="mascot-notes">
          <i>♪</i>
          <i>♫</i>
          <i>♪</i>
        </span>
      )}
      <svg
        viewBox={`${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`}
        width={VIEW.w * k}
        height={VIEW.h * k}
        style={{ position: 'absolute', left: (VIEW.x - BOX.x) * k, top: (VIEW.y - BOX.y) * k }}
      >
        <defs>
          <clipPath id={clip}>
            <path d={BODY} />
          </clipPath>
        </defs>
        <ellipse className="mascot-shadow" cx="100" cy="206" rx="52" ry="6" fill={INK} fillOpacity=".13" />
        <g className="mascot-foot mascot-footL">
          <ellipse cx="80" cy="198" rx="14" ry="8.5" fill={CREAM} {...LINE} />
        </g>
        <g className="mascot-foot mascot-footR">
          <ellipse cx="120" cy="198" rx="14" ry="8.5" fill={CREAM} {...LINE} />
        </g>
        <g className="mascot-body">
          {/* sweater sleeves and mittens */}
          <g className="mascot-arm mascot-armL">{ARM}</g>
          <g className="mascot-arm mascot-armR">
            <g transform="translate(200 0) scale(-1 1)">{ARM}</g>
          </g>
          {accessory === 'ears' && (
            <g {...LINE}>
              <path d="M50 98C47 80 50 62 56 48C67 55 79 65 88 76Z" fill={CREAM} />
              <path d="M150 98C153 80 150 62 144 48C133 55 121 65 112 76Z" fill={CREAM} />
              <path d="M58 84C57 74 58 66 61 59C67 63 73 68 78 74Z" fill="#FFB3CF" stroke="none" />
              <path d="M142 84C143 74 142 66 139 59C133 63 127 68 122 74Z" fill="#FFB3CF" stroke="none" />
            </g>
          )}
          {/* the dumpling, its sweater, and one outline over both */}
          <path d={BODY} fill={CREAM} />
          <g clipPath={`url(#${clip})`}>
            <rect x="20" y="140" width="160" height="70" fill="var(--accent)" />
            {[44, 60, 76, 92, 108, 124, 140, 156].map((x) => (
              <path key={x} d={`M${x} 150v46`} stroke="#fff" strokeWidth="2" opacity=".18" />
            ))}
            <path d="M20 140h160v12H20z" fill="var(--accent-deep)" />
            <path d="M20 152c20 4 40-4 60 0s40-4 60 0 40-4 60 0" stroke="#fff" strokeWidth="2.5" fill="none" opacity=".5" />
          </g>
          <path d={BODY} fill="none" {...LINE} />
          <path d="M94 168c-6-7 2-14 6-8 4-6 12 1 6 8l-6 6z" fill="#fff" opacity=".85" />
          <ellipse cx="70" cy="90" rx="12" ry="6" fill="#fff" opacity=".8" transform="rotate(-28 70 90)" />

          {/* eyes */}
          {mood === 'sleepy' ? (
            <g stroke={INK} strokeWidth="3.4" strokeLinecap="round" fill="none">
              <path d="M76 112q6 5 12 0" />
              <path d="M112 112q6 5 12 0" />
            </g>
          ) : (
            <g className="mascot-look">
              <g className="mascot-eyes">
                <ellipse cx="82" cy="112" rx={big ? 6.5 : 5} ry={big ? 8.5 : 6.5} fill={INK} />
                <ellipse cx="118" cy="112" rx={big ? 6.5 : 5} ry={big ? 8.5 : 6.5} fill={INK} />
                <circle cx={big ? 84.6 : 84.1} cy={big ? 108.4 : 109.3} r={big ? 2.6 : 2.1} fill="#fff" />
                <circle cx={big ? 120.6 : 120.1} cy={big ? 108.4 : 109.3} r={big ? 2.6 : 2.1} fill="#fff" />
              </g>
            </g>
          )}

          {/* cheeks */}
          <g className="mascot-cheeks">
            <ellipse cx="66" cy="124" rx="11" ry="6.5" fill="#F0367A" opacity=".4" />
            <ellipse cx="134" cy="124" rx="11" ry="6.5" fill="#F0367A" opacity=".4" />
          </g>

          {/* mouth */}
          {mood === 'singing' ? (
            <g className="mascot-mouth-sing">
              <ellipse cx="100" cy="125" rx="5" ry="6.5" fill={INK} />
              <ellipse cx="100" cy="128.5" rx="3" ry="2" fill="#FF7FA8" />
            </g>
          ) : mood === 'wow' ? (
            <ellipse cx="100" cy="125" rx="4.5" ry="5.5" fill={INK} />
          ) : mood === 'sleepy' ? (
            <path d="M96 123q4 3 8 0" stroke={INK} strokeWidth="3" strokeLinecap="round" fill="none" />
          ) : (
            <path d="M93 121q3.5 4.5 7 0q3.5 4.5 7 0" fill="none" {...LINE} strokeWidth="3" />
          )}

          {accessory === 'headphones' && (
            <g>
              <path d="M34 128C28 70 62 50 100 50s72 20 66 78" stroke={INK} strokeWidth="8" fill="none" strokeLinecap="round" />
              <rect x="17" y="108" width="22" height="38" rx="11" fill="#fff" {...LINE} />
              <rect x="22" y="115" width="12" height="24" rx="6" fill="var(--accent-deep)" />
              <rect x="161" y="108" width="22" height="38" rx="11" fill="#fff" {...LINE} />
              <rect x="166" y="115" width="12" height="24" rx="6" fill="var(--accent-deep)" />
            </g>
          )}
          {accessory === 'bow' && (
            <g transform={ON_HEAD} stroke={INK} strokeWidth="2.6" strokeLinejoin="round">
              <path d="M84 26 L70 15 Q65 13 65 19 L66 31 Q67 36 72 33 Z" fill="#FF5C9A" />
              <path d="M84 26 L98 15 Q103 13 103 19 L102 31 Q101 36 96 33 Z" fill="#FF5C9A" />
              <circle cx="84" cy="26" r="5" fill="#FF8FB8" />
            </g>
          )}
          {accessory === 'crown' && (
            <g transform={ON_HEAD} stroke={INK} strokeWidth="2.8" strokeLinejoin="round">
              <path d="M40 30 L43 9 L52 20 L60 5 L68 20 L77 9 L80 30 Z" fill="#FFC93C" />
              <circle cx="60" cy="22" r="3" fill="#FF5C9A" strokeWidth="2" />
              <circle cx="47" cy="25" r="2.3" fill="#7DE3C3" strokeWidth="1.8" />
              <circle cx="73" cy="25" r="2.3" fill="#8CC8FF" strokeWidth="1.8" />
            </g>
          )}
          {hat === 'sunglasses' ? SUNGLASSES : hat && <g transform={hatPlace(hat)}>{HATS[hat]}</g>}
        </g>
        {mood === 'sleepy' && (
          <g className="mascot-z" fill={INK} fontFamily="Fredoka, sans-serif" fontWeight="600">
            <text x="150" y="74" fontSize="22">z</text>
            <text x="164" y="56" fontSize="16">z</text>
          </g>
        )}
      </svg>
    </span>
  )
}

/** Sunglasses sit on Mochi's own eyes, so they're drawn on Mochi's canvas. */
const SUNGLASSES = (
  <g stroke={INK} strokeWidth="3" strokeLinejoin="round">
    <path d="M94 110Q100 106 106 110" fill="none" />
    <rect x="66" y="101" width="30" height="22" rx="10" fill="#2B2140" />
    <rect x="104" y="101" width="30" height="22" rx="10" fill="#2B2140" />
    <path d="M73 107L80 107M111 107L118 107" stroke="#fff" strokeOpacity=".7" strokeWidth="3" strokeLinecap="round" />
  </g>
)

const heart = (x: number, y: number, r: number, fill: string) => (
  <path
    d={`M${x} ${y + r}C${x - 2 * r} ${y - r * 0.6} ${x - r} ${y - 2.2 * r} ${x} ${y - r}C${x + r} ${y - 2.2 * r} ${x + 2 * r} ${y - r * 0.6} ${x} ${y + r}Z`}
    fill={fill}
    stroke={INK}
    strokeWidth="2.4"
    strokeLinejoin="round"
  />
)

const daisy = (x: number, y: number, petal: string) => (
  <g key={`${x}`}>
    {[0, 72, 144, 216, 288].map((a) => (
      <circle key={a} cx={x + 4.6 * Math.cos((a * Math.PI) / 180)} cy={y + 4.6 * Math.sin((a * Math.PI) / 180)} r="3.6" fill={petal} stroke={INK} strokeWidth="1.6" />
    ))}
    <circle cx={x} cy={y} r="3" fill="#FFC93C" stroke={INK} strokeWidth="1.6" />
  </g>
)

type Puff = [number, number, number]

/** Fluffy fur: ink circles a little bigger underneath, white circles on top. */
const PUFF = (puffs: Puff[]) => (
  <g>
    {puffs.map(([x, y, r], i) => (
      <circle key={`o${i}`} cx={x} cy={y} r={r + 1.4} fill={INK} />
    ))}
    {puffs.map(([x, y, r], i) => (
      <circle key={`f${i}`} cx={x} cy={y} r={r} fill="#fff" />
    ))}
    {puffs.map(([x, y, r], i) => (
      <circle key={`s${i}`} cx={x - r * 0.3} cy={y + r * 0.35} r={r * 0.45} fill="#EFE7F5" />
    ))}
  </g>
)

/** One arm: a sweater sleeve, a big cozy mitten with a thumb, and a fluffy cuff where they meet. Drawn for the
 * left side, hanging down along the sleeve; the right arm is its mirror image. */
const MITTEN = 'M-8 23C-12 23-17 22-19.5 26.5C-22 31-18.5 36-13.5 35C-14 40-11.5 45-5.5 47C1.5 49.5 10 47 12.5 39.5C14.5 33 13 27 10 23Z'
const ARM = (
  <g transform="translate(38 158) rotate(40)">
    <ellipse cx="0" cy="3" rx="12.5" ry="13" fill="var(--accent)" {...LINE} />
    <g transform="translate(0 13) scale(1.15) translate(0 -22)">
      <path d={MITTEN} fill="var(--accent-deep)" {...LINE} strokeWidth={3.5 / 1.15} />
      <path d="M2 41C6 41 8.5 38.5 9 35" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" opacity=".35" />
    </g>
    <g transform="translate(0 13)">
      {PUFF([[-11, 0, 5.6], [-3.8, 1.4, 6], [3.8, 1.4, 6], [11, 0, 5.6]])}
    </g>
  </g>
)

/** Holiday hats, drawn for the old 120×120 head (top of the head around y = 22); ON_HEAD places them on Mochi. */
const HATS: Record<Hat, ReactNode> = {
  // A cozy Santa hat pulled down over the whole head: one piece of soft fabric with a thick tip folding over the
  // side, a big pompom by the cheek and a fluffy brim (puffs: ink circles first, white on top, so only the outside
  // is outlined).
  santa: (
    <g strokeLinejoin="round" strokeLinecap="round">
      <path
        d="M14 46C10 22 24 0 46 -6C72 -15 107 -9 119 10C126 23 129 42 127 58C121 61 115 61 110 58C109 53 107 49 104 46Z"
        fill="#E8344E"
        stroke={INK}
        strokeWidth="2.8"
      />
      <path d="M24 32C26 18 34 7 46 1" stroke="#FF8A9A" strokeWidth="5" fill="none" opacity=".7" />
      <path d="M62 -6C84 -9 104 2 114 20" stroke="#FF8A9A" strokeWidth="3.5" fill="none" opacity=".5" />
      <path d="M40 40C44 32 46 24 44 15" stroke="#C4233B" strokeWidth="2.4" fill="none" opacity=".4" />
      <path d="M102 10C112 20 117 34 118 50" stroke="#C4233B" strokeWidth="2.6" fill="none" opacity=".4" />
      <path d="M82 6C88 16 90 28 89 40" stroke="#C4233B" strokeWidth="2.4" fill="none" opacity=".35" />
      {/* a soft crease where the tip folds over */}
      <path d="M99 12C104 17 107 24 108 31" stroke={INK} strokeWidth="2.4" fill="none" opacity=".75" />
      <g className="santa-pom">
        {PUFF([[117, 65, 9], [125, 69, 6.5], [117, 74, 7], [109, 69, 6], [123, 76, 5.5], [112, 76, 5]])}
      </g>
      {PUFF(
        Array.from({ length: 10 }, (_, i): Puff => {
          const x = 14 + i * 10.2
          return [x, 42 + ((x - 60) / 46) ** 2 * 6 + (i % 2 ? 1.4 : -1.4), i % 2 ? 8 : 8.8]
        }),
      )}
    </g>
  ),
  party: (
    <g stroke={INK} strokeWidth="2.6" strokeLinejoin="round">
      <path d="M45 27L62 -6L77 27Z" fill="#FFC93C" />
      <path d="M52 13L69 13M48 21L74 21" stroke="#FF5C9A" strokeWidth="4" strokeLinecap="round" />
      <path d="M45 27L62 -6L77 27Z" fill="none" />
      <circle cx="62" cy="-7" r="5" fill="#7DE3C3" />
    </g>
  ),
  beanie: (
    <g stroke={INK} strokeWidth="2.8" strokeLinejoin="round">
      <path d="M29 30C29 4 91 4 91 30Z" fill="#5AA9FF" />
      <path d="M44 12L46 27M60 8L60 27M76 12L74 27" stroke="#3E86D6" strokeWidth="3" fill="none" />
      <rect x="26" y="23" width="68" height="12" rx="6" fill="#fff" />
      <circle cx="60" cy="5" r="7" fill="#fff" />
    </g>
  ),
  hearts: (
    <g>
      <path d="M46 26C44 16 40 12 36 8M74 26C76 16 80 12 84 8" stroke={INK} strokeWidth="2.6" fill="none" strokeLinecap="round" />
      {heart(35, 5, 6.5, '#FF4F8B')}
      {heart(85, 5, 6.5, '#FF4F8B')}
    </g>
  ),
  shamrock: (
    <g stroke={INK} strokeWidth="2.8" strokeLinejoin="round" transform="rotate(-8 60 18)">
      <ellipse cx="60" cy="27" rx="27" ry="6" fill="#2FA35A" />
      <path d="M45 27L47 3L73 3L75 27Z" fill="#2FA35A" />
      <rect x="45.6" y="17" width="29" height="6" fill="#1D6B3B" />
      <rect x="55" y="15.5" width="10" height="9" rx="1.5" fill="#FFC93C" />
    </g>
  ),
  bunny: (
    <g stroke={INK} strokeWidth="2.8">
      <ellipse cx="45" cy="8" rx="8" ry="20" fill="#fff" transform="rotate(-14 45 8)" />
      <ellipse cx="75" cy="8" rx="8" ry="20" fill="#fff" transform="rotate(14 75 8)" />
      <ellipse cx="45" cy="9" rx="3.5" ry="13" fill="#FFB3CF" stroke="none" transform="rotate(-14 45 9)" />
      <ellipse cx="75" cy="9" rx="3.5" ry="13" fill="#FFB3CF" stroke="none" transform="rotate(14 75 9)" />
    </g>
  ),
  flower: <g>{[daisy(40, 29, '#fff'), daisy(60, 22, '#FFB3CF'), daisy(80, 29, '#fff')]}</g>,
  sunglasses: (
    <g stroke={INK} strokeWidth="2.6" strokeLinejoin="round">
      <path d="M53 59Q60 55 67 59" fill="none" />
      <rect x="33" y="52" width="22" height="16" rx="7" fill="#2B2140" />
      <rect x="65" y="52" width="22" height="16" rx="7" fill="#2B2140" />
      <path d="M38 56L43 56M70 56L75 56" stroke="#fff" strokeOpacity=".7" strokeWidth="2.4" strokeLinecap="round" />
    </g>
  ),
  leaf: (
    <g stroke={INK} strokeWidth="2.6" strokeLinejoin="round">
      <path d="M58 25C52 12 62 1 80 3C82 18 72 28 58 25Z" fill="#F08A24" />
      <path d="M58 25C64 16 70 10 76 7" fill="none" strokeWidth="2" />
    </g>
  ),
  witch: (
    <g stroke={INK} strokeWidth="2.8" strokeLinejoin="round">
      <ellipse cx="60" cy="27" rx="35" ry="6.5" fill="#6A4BB0" />
      <path d="M41 26C49 15 55 3 70 -4C67 6 72 15 79 26Z" fill="#6A4BB0" />
      <path d="M44 21L77 21" stroke="#FFB020" strokeWidth="5" />
    </g>
  ),
  pilgrim: (
    <g stroke={INK} strokeWidth="2.8" strokeLinejoin="round">
      <ellipse cx="60" cy="27" rx="29" ry="6" fill="#4B3D55" />
      <path d="M44 27L47 2L73 2L76 27Z" fill="#4B3D55" />
      <rect x="45.5" y="16" width="29" height="6" fill="#2E2436" />
      <rect x="55" y="14.5" width="10" height="9" rx="1" fill="none" stroke="#FFC93C" strokeWidth="2.6" />
    </g>
  ),
}
