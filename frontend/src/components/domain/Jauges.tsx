// Jauges du tableau de bord, dessinées en SVG (aucune dépendance).
// La valeur est un pourcentage de 0 à 100 ; le texte lisible est donné par aria-label.

const borner = (v: number) => Math.min(100, Math.max(0, v))

/** Petite jauge en arc (270°) avec un point au bout, pour les cartes d'indicateurs. */
export function JaugeArc({ valeur, libelle }: { valeur: number; libelle: string }) {
  const p = borner(valeur) / 100
  const r = 24
  const c = 2 * Math.PI * r
  const arc = 0.75 * c
  const angle = ((135 + 270 * p) * Math.PI) / 180
  return (
    <svg viewBox="0 0 64 64" className="size-16 shrink-0" role="img" aria-label={libelle}>
      <defs>
        <linearGradient id="jauge-arc" x1="0" y1="1" x2="1" y2="0">
          <stop offset="0%" stopColor="#ffc489" />
          <stop offset="100%" stopColor="#f27c00" />
        </linearGradient>
      </defs>
      <g transform="rotate(135 32 32)" fill="none" strokeWidth="5" strokeLinecap="round">
        <circle cx="32" cy="32" r={r} stroke="#ece9e4" strokeDasharray={`${arc} ${c}`} />
        <circle
          cx="32"
          cy="32"
          r={r}
          stroke="url(#jauge-arc)"
          strokeDasharray={`${arc * p} ${c}`}
        />
      </g>
      <circle
        cx={32 + r * Math.cos(angle)}
        cy={32 + r * Math.sin(angle)}
        r="4.5"
        fill="#fff"
        stroke="#f27c00"
        strokeWidth="2.5"
      />
    </svg>
  )
}

/** Grande jauge en segments (demi-cercle), avec la valeur au centre. */
export function JaugeSegmentee({
  valeur,
  texte,
  sousTexte,
}: {
  valeur: number
  texte: string
  sousTexte: string
}) {
  const n = 22
  const pleins = Math.round((borner(valeur) / 100) * n)
  const debut = 180
  const fin = 360
  return (
    <svg
      viewBox="0 0 200 118"
      className="mx-auto w-full max-w-64"
      role="img"
      aria-label={`${texte} ${sousTexte}`}
    >
      {Array.from({ length: n }, (_, i) => {
        const a = ((debut + ((fin - debut) * i) / (n - 1)) * Math.PI) / 180
        const plein = i < pleins
        return (
          <line
            key={i}
            x1={100 + 62 * Math.cos(a)}
            y1={100 + 62 * Math.sin(a)}
            x2={100 + 84 * Math.cos(a)}
            y2={100 + 84 * Math.sin(a)}
            stroke={plein ? '#f27c00' : '#ece9e4'}
            strokeOpacity={plein ? 0.35 + (0.65 * (i + 1)) / Math.max(pleins, 1) : 1}
            strokeWidth="9"
            strokeLinecap="round"
          />
        )
      })}
      <text x="100" y="94" textAnchor="middle" className="fill-ink text-[26px] font-bold">
        {texte}
      </text>
      <text x="100" y="112" textAnchor="middle" className="fill-muted text-[10px]">
        {sousTexte}
      </text>
    </svg>
  )
}
