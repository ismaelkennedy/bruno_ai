import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import type { ElementAFaire, Urgence } from '@/lib/aFaire'

// Panneau « À faire » : la liste des points qui demandent l'attention de Bruno.
// - Grand écran : colonne à droite, qui glisse à l'ouverture et peut se replier en languette.
// - Mobile : bouton flottant qui ouvre la liste par le bas de l'écran.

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

function Liste({ elements, onChoix }: { elements: ElementAFaire[]; onChoix?: () => void }) {
  if (elements.length === 0) {
    return <p className="py-4 text-sm text-muted">Rien à traiter pour le moment.</p>
  }
  return (
    <ul className="space-y-1">
      {elements.map((e) => (
        <li key={e.id}>
          <Link
            to={e.lien}
            onClick={onChoix}
            className="flex items-start gap-3 rounded-sm px-2 py-2 text-sm hover:bg-surface"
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
  )
}

export function PanneauAFaire({ elements }: { elements: ElementAFaire[] }) {
  const [deplie, setDeplie] = useState(true) // grand écran
  const [ouvertMobile, setOuvertMobile] = useState(false)
  const total = elements.reduce((s, e) => s + e.nombre, 0)

  // Touche Échap pour fermer la liste sur mobile
  useEffect(() => {
    if (!ouvertMobile) return
    const fermer = (ev: KeyboardEvent) => ev.key === 'Escape' && setOuvertMobile(false)
    window.addEventListener('keydown', fermer)
    return () => window.removeEventListener('keydown', fermer)
  }, [ouvertMobile])

  return (
    <>
      {/* ---------- Grand écran ---------- */}
      <aside aria-label="À faire" className="hidden shrink-0 lg:block">
        {deplie ? (
          <div className="sticky top-4 w-72 overflow-hidden rounded-md border border-line bg-white motion-safe:animate-glisser">
            <div className="flex items-center justify-between gap-2 border-b-4 border-brand bg-ink px-4 py-3 text-white">
              <h2 className="text-sm font-bold tracking-[0.08em] uppercase">
                À faire <span className="text-brand">· {total}</span>
              </h2>
              <button
                type="button"
                onClick={() => setDeplie(false)}
                className="rounded-sm px-2 py-1 text-sm text-white/70 hover:bg-white/10 hover:text-white"
                aria-label="Replier le panneau À faire"
              >
                »
              </button>
            </div>
            <div className="p-3">
              <Liste elements={elements} />
            </div>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setDeplie(true)}
            className="sticky top-4 rounded-md border border-line border-l-4 border-l-brand bg-white px-2 py-4 text-sm font-bold [writing-mode:vertical-rl] hover:bg-surface"
            aria-label={`Déplier le panneau À faire, ${total} points`}
          >
            À faire · {total}
          </button>
        )}
      </aside>

      {/* ---------- Mobile ---------- */}
      <button
        type="button"
        onClick={() => setOuvertMobile(true)}
        className="fixed right-4 bottom-4 z-20 rounded-full bg-ink px-4 py-3 text-sm font-bold text-white shadow-lg lg:hidden"
        aria-haspopup="dialog"
      >
        À faire · {total}
      </button>

      {ouvertMobile && (
        <div className="fixed inset-0 z-30 lg:hidden">
          <div
            className="absolute inset-0 bg-ink/40"
            onClick={() => setOuvertMobile(false)}
            aria-hidden="true"
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="titre-a-faire"
            className="absolute inset-x-0 bottom-0 max-h-[75vh] overflow-y-auto rounded-t-lg border-t-4 border-brand bg-white p-5 motion-safe:animate-monter"
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 id="titre-a-faire" className="font-bold">
                À faire <span className="text-muted">· {total}</span>
              </h2>
              <button
                type="button"
                autoFocus
                onClick={() => setOuvertMobile(false)}
                className="rounded-sm px-2 py-1 text-muted hover:bg-surface hover:text-ink"
                aria-label="Fermer"
              >
                ✕
              </button>
            </div>
            <Liste elements={elements} onChoix={() => setOuvertMobile(false)} />
          </div>
        </div>
      )}
    </>
  )
}
