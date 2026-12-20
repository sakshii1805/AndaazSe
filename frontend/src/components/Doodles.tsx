import type { ReactNode } from 'react'

/* Hand-drawn style sketches. Lines are wobbled slightly by an SVG filter so they
   look pencilled rather than vector-perfect. Render <DoodleDefs /> once per page. */

export function DoodleDefs() {
  return (
    <svg width="0" height="0" className="absolute" aria-hidden="true" focusable="false">
      <defs>
        <filter id="doodle-wobble" x="-5%" y="-5%" width="110%" height="110%">
          <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale="3.2" />
        </filter>
      </defs>
    </svg>
  )
}

export type DoodleName = 'kadhai' | 'grater' | 'milk' | 'chai' | 'dal'

const INK = 'currentColor'
const SAFFRON = 'var(--color-saffron-soft)'
const TERRA = 'var(--color-terracotta-soft)'
const SAGE = 'var(--color-sage-soft)'

function Frame({ children, label }: { children: ReactNode; label: string }) {
  return (
    <svg viewBox="0 0 200 160" role="img" aria-label={label} className="h-full w-full" fill="none" stroke={INK} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
      <g filter="url(#doodle-wobble)">{children}</g>
    </svg>
  )
}

export function Doodle({ name, className = '' }: { name: DoodleName; className?: string }) {
  return <div className={className}>{DOODLES[name]}</div>
}

const DOODLES: Record<DoodleName, ReactNode> = {
  kadhai: (
    <Frame label="Sketch of a kadhai with a spoon">
      {/* steam */}
      <path d="M78 34 q-8 -10 0 -18 q8 -8 0 -16" strokeWidth="2" opacity="0.55" />
      <path d="M104 38 q-8 -10 0 -18 q8 -8 0 -16" strokeWidth="2" opacity="0.55" />
      {/* body */}
      <path d="M26 72 Q30 138 100 140 Q170 138 174 72" fill={TERRA} />
      <ellipse cx="100" cy="72" rx="74" ry="16" fill={SAFFRON} />
      {/* handles */}
      <path d="M27 74 q-20 -6 -20 6 q0 10 20 6" />
      <path d="M173 74 q20 -6 20 6 q0 10 -20 6" />
      {/* contents */}
      <path d="M58 70 q6 -6 12 0 t12 0 t12 0 t12 0 t12 0 t12 0" strokeWidth="2" />
      <path d="M70 78 q5 -4 10 0 t10 0 t10 0 t10 0" strokeWidth="2" />
      {/* spoon */}
      <path d="M118 66 L172 14" />
      <ellipse cx="112" cy="70" rx="12" ry="7" transform="rotate(-38 112 70)" fill={SAFFRON} />
      {/* base */}
      <path d="M76 142 q24 8 48 0" strokeWidth="2.5" />
    </Frame>
  ),
  grater: (
    <Frame label="Sketch of a box grater and a carrot">
      <g transform="translate(-22 0)">
        <path d="M70 26 L130 26 L152 138 L48 138 Z" fill={SAGE} />
        <path d="M84 26 q16 -22 32 0" />
        {[56, 76, 96, 116].map((y, r) =>
          [0, 1, 2, 3].map((c) => (
            <circle key={`${r}-${c}`} cx={78 + c * 15 + r * 2} cy={y} r="2.2" fill={INK} stroke="none" />
          )),
        )}
        {/* shreds */}
        <path d="M62 146 q6 6 14 2 M82 148 q6 6 14 2 M104 146 q6 6 14 2" strokeWidth="2.5" />
      </g>
      {/* carrot, crown at the top right, tip at the bottom left */}
      <path d="M150 34 Q174 28 182 48 Q180 62 134 130 Q126 136 122 126 Q124 76 148 38 Z" fill={TERRA} />
      <path d="M166 30 q-2 -14 6 -22 M170 32 q8 -10 20 -10 M160 32 q-10 -8 -18 -6" strokeWidth="2.5" />
      <path d="M148 58 l16 6 M141 80 l16 6 M135 102 l14 5" strokeWidth="2" opacity="0.6" />
    </Frame>
  ),
  milk: (
    <Frame label="Sketch of a pot of milk being poured">
      {/* saucepan with a long handle */}
      <path d="M52 62 L52 116 Q52 132 68 132 L130 132 Q146 132 146 116 L146 62 Z" fill="var(--color-parchment)" />
      <ellipse cx="99" cy="62" rx="47" ry="10" fill="var(--color-parchment)" />
      <path d="M146 78 L192 70 L192 82 L146 92" />
      <path d="M52 66 q-24 10 -22 34" />
      {/* milk streaming from the lip */}
      <path d="M44 70 q-18 8 -20 36 l0 24" strokeWidth="3.5" fill="none" />
      <path d="M24 140 q-4 -8 0 -12 q5 5 0 12 z" fill={INK} stroke="none" opacity="0.55" />
      <path d="M12 118 q-4 -8 0 -12 q5 5 0 12 z" fill={INK} stroke="none" opacity="0.55" />
      <path d="M72 96 h52 M72 112 h38" strokeWidth="2" opacity="0.45" />
      <path d="M118 36 q-6 -8 0 -14 M140 38 q-6 -8 0 -14" strokeWidth="2" opacity="0.5" />
    </Frame>
  ),
  chai: (
    <Frame label="Sketch of a cup of chai with cardamom pods">
      <path d="M86 40 q-8 -10 0 -18 q8 -8 0 -16" strokeWidth="2" opacity="0.55" />
      <path d="M112 44 q-8 -10 0 -18 q8 -8 0 -16" strokeWidth="2" opacity="0.55" />
      <path d="M52 66 L148 66 Q148 128 100 134 Q52 128 52 66 Z" fill={TERRA} />
      <ellipse cx="100" cy="66" rx="48" ry="8" fill={SAFFRON} />
      <path d="M148 78 q30 -4 28 20 q-4 18 -32 18" />
      <path d="M40 142 q60 12 120 0" />
      {/* pods */}
      <path d="M22 118 q6 -8 14 -2 q-4 10 -14 2 z" fill={SAGE} />
      <path d="M170 130 q6 -8 14 -2 q-4 10 -14 2 z" fill={SAGE} />
    </Frame>
  ),
  dal: (
    <Frame label="Sketch of a bowl of dal with a tadka spoon">
      <path d="M36 82 Q100 70 164 82 Q158 134 100 136 Q42 134 36 82 Z" fill={SAFFRON} />
      <ellipse cx="100" cy="80" rx="64" ry="10" fill={TERRA} />
      <path d="M70 80 q8 -6 16 0 t16 0 t16 0" strokeWidth="2" />
      {/* tadka spoon */}
      <path d="M130 52 L176 20" />
      <ellipse cx="124" cy="56" rx="11" ry="6" transform="rotate(-30 124 56)" fill={TERRA} />
      {/* sizzle */}
      <path d="M112 40 l-4 -8 M124 36 l0 -9 M136 40 l5 -8" strokeWidth="2.5" />
      <path d="M72 144 q28 8 56 0" strokeWidth="2.5" />
    </Frame>
  ),
}
