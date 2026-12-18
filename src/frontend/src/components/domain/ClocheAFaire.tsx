import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { IconeCloche } from '@/components/ui/icones'
import type { ElementAFaire, Urgence } from '@/lib/aFaire'

// Cloche de la barre du haut : le nombre de points à traiter, et au clic la liste « À faire »,
// de la plus urgente à la moins urgente. Chaque ligne mène à l'endroit où Bruno peut agir.

const pastille: Record<Urgence, string> = {
  haute: 'bg-danger',
  moyenne: 'bg-warning',
  basse: 'bg-subtle',
}

const libelleUrgence: Record<Urgence, string> = {
  haute: 'urgent',
  moyenne: 'à traiter',
  basse: 'à surveiller',
}

export function ClocheAFaire({ elements }: { elements: ElementAFaire[] }) {
  const [ouvert, setOuvert] = useState(false)
  const zone = useRef<HTMLDivElement>(null)
  const bouton = useRef<HTMLButtonElement>(null)
  const total = elements.reduce((s, e) => s + e.nombre, 0)

  // Fermeture : clic à côté ou touche Échap
  useEffect(() => {
    if (!ouvert) return
    const clic = (e: MouseEvent) => !zone.current?.contains(e.target as Node) && setOuvert(false)
    const touche = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      setOuvert(false)
      bouton.current?.focus()
    }
    document.addEventListener('mousedown', clic)
    document.addEventListener('keydown', touche)
    return () => {
      document.removeEventListener('mousedown', clic)
      document.removeEventListener('keydown', touche)
    }
  }, [ouvert])

  return (
    <div ref={zone} className="relative">
      <button
        ref={bouton}
        type="button"
        onClick={() => setOuvert((o) => !o)}
        aria-haspopup="true"
        aria-expanded={ouvert}
        aria-label={`À faire : ${total} point${total > 1 ? 's' : ''}`}
        title="À faire"
        className="relative inline-flex size-10 items-center justify-center rounded-full border border-line bg-white text-ink shadow-carte hover:bg-surface"
      >
        <IconeCloche className="size-5" />
        {total > 0 && (
          <span className="absolute -top-1 -right-1 min-w-5 rounded-full bg-danger px-1 text-center text-[11px] leading-5 font-bold text-white">
            {total > 99 ? '99+' : total}
          </span>
        )}
      </button>

      {ouvert && (
        <div className="absolute right-0 z-30 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-line/60 bg-white p-2 shadow-flotte motion-safe:animate-apparaitre">
          <p className="px-3 pt-2 pb-1 font-semibold">
            À faire <span className="text-muted">· {total}</span>
          </p>
          {elements.length === 0 ? (
            <p className="px-3 py-4 text-sm text-muted">Rien à traiter pour le moment.</p>
          ) : (
            <ul>
              {elements.map((e) => (
                <li key={e.id}>
                  <Link
                    to={e.lien}
                    onClick={() => setOuvert(false)}
                    className="flex items-start gap-3 rounded-sm px-3 py-2 text-sm hover:bg-surface"
                  >
                    <span
                      aria-hidden="true"
                      className={`mt-1.5 size-2.5 shrink-0 rounded-full ${pastille[e.urgence]}`}
                    />
                    <span>
                      {e.libelle}
                      <span className="sr-only"> ({libelleUrgence[e.urgence]})</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link
            to="/alertes"
            onClick={() => setOuvert(false)}
            className="mt-1 block rounded-sm px-3 py-2 text-center text-sm font-semibold text-brand-strong hover:bg-brand-soft"
          >
            Voir toutes les alertes
          </Link>
        </div>
      )}
    </div>
  )
}
