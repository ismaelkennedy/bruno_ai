import { useEffect, useRef, useState, type ReactNode } from 'react'

// Icône de la zone de saisie qui ouvre un petit menu de choix (au-dessus de l'icône).
// S'il n'y a qu'un choix possible, l'icône le lance directement, sans menu.

export type Choix = { id: string; libelle: string; icone: ReactNode; action: () => void }

const styleIcone =
  'inline-flex size-9 items-center justify-center rounded-full text-muted hover:bg-surface hover:text-ink disabled:cursor-not-allowed disabled:opacity-40'

export function MenuSaisie({
  libelle,
  icone,
  choix,
  disabled,
}: {
  libelle: string
  icone: ReactNode
  choix: Choix[]
  disabled?: boolean
}) {
  const [ouvert, setOuvert] = useState(false)
  const zone = useRef<HTMLDivElement>(null)
  const bouton = useRef<HTMLButtonElement>(null)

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

  const unSeul = choix.length === 1

  return (
    <div ref={zone} className="relative">
      <button
        ref={bouton}
        type="button"
        onClick={() => (unSeul ? choix[0].action() : setOuvert((o) => !o))}
        disabled={disabled || choix.length === 0}
        title={unSeul ? choix[0].libelle : libelle}
        aria-label={unSeul ? choix[0].libelle : libelle}
        aria-haspopup={unSeul ? undefined : 'menu'}
        aria-expanded={unSeul ? undefined : ouvert}
        className={styleIcone}
      >
        {icone}
      </button>

      {ouvert && (
        <ul
          role="menu"
          aria-label={libelle}
          className="absolute bottom-full left-0 z-10 mb-2 min-w-60 rounded-md border border-line bg-white p-1 shadow-lg"
        >
          {choix.map((c) => (
            <li key={c.id} role="none">
              <button
                type="button"
                role="menuitem"
                autoFocus={c === choix[0]}
                onClick={() => {
                  setOuvert(false)
                  c.action()
                }}
                className="flex w-full items-center gap-3 rounded-sm px-3 py-2 text-left text-sm text-ink hover:bg-surface"
              >
                <span className="text-muted">{c.icone}</span>
                {c.libelle}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
