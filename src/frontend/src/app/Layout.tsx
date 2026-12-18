import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { USE_MOCKS } from '@/api/client'
import { compterAlertes, getAlertes, getDashboard } from '@/api/services'
import { ClocheAFaire } from '@/components/domain/ClocheAFaire'
import { Logo } from '@/components/domain/Logo'
import {
  IconeAccueil,
  IconeActivite,
  IconeBouclier,
  IconeCloche,
  IconeCrayon,
  IconeDocument,
  IconeEtincelles,
  IconeFermer,
  IconeGraphique,
  IconeLivre,
  IconeMenu,
  IconePlus,
} from '@/components/ui/icones'
import { useApi } from '@/hooks/useApi'
import { elementsAFaire } from '@/lib/aFaire'

// Mise en page : barre latérale à gauche (tiroir sur mobile), barre du haut, contenu.

type Lien = { to: string; label: string; icone: ReactNode }

const sections: { titre: string; liens: Lien[] }[] = [
  {
    titre: 'Principal',
    liens: [
      { to: '/', label: 'Ma journée', icone: <IconeAccueil className="size-4.5" /> },
      { to: '/pre-devis', label: 'Pré-devis', icone: <IconeCrayon className="size-4.5" /> },
      { to: '/devis', label: 'Tous les devis', icone: <IconeDocument className="size-4.5" /> },
      { to: '/chiffres', label: 'Mes chiffres', icone: <IconeGraphique className="size-4.5" /> },
    ],
  },
  {
    titre: 'Outils',
    liens: [
      { to: '/referentiel', label: 'Référentiel', icone: <IconeLivre className="size-4.5" /> },
      { to: '/alertes', label: 'Alertes', icone: <IconeCloche className="size-4.5" /> },
    ],
  },
  {
    titre: 'Autres',
    liens: [
      {
        to: '/monitoring',
        label: 'État de l’outil',
        icone: <IconeActivite className="size-4.5" />,
      },
    ],
  },
]

const tousLesLiens = sections.flatMap((s) => s.liens)

/** Titre de la barre du haut, d'après l'adresse (ex. /devis/D-2026-012 → « Tous les devis »). */
function titreDePage(chemin: string) {
  if (chemin === '/') return 'Ma journée'
  const lien = tousLesLiens.find((l) => l.to !== '/' && chemin.startsWith(l.to))
  return lien?.label ?? 'Copilote de Bruno'
}

function Navigation({ nbAlertes, onChoix }: { nbAlertes: number | null; onChoix?: () => void }) {
  return (
    <nav aria-label="Navigation principale" className="space-y-6">
      {sections.map((section) => (
        <div key={section.titre}>
          <p className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-subtle uppercase">
            {section.titre}
          </p>
          <ul className="space-y-1">
            {section.liens.map((l) => (
              <li key={l.to}>
                <NavLink
                  to={l.to}
                  end={l.to === '/'}
                  onClick={onChoix}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-full px-3 py-2 text-sm transition ${
                      isActive
                        ? 'bg-linear-to-r from-white from-60% to-brand-soft font-semibold text-ink shadow-carte [&_svg]:text-brand-strong'
                        : 'text-muted hover:bg-white/70 hover:text-ink'
                    }`
                  }
                >
                  {l.icone}
                  <span className="flex-1">{l.label}</span>
                  {l.to === '/alertes' && nbAlertes !== null && nbAlertes > 0 && (
                    <span
                      className="rounded-full bg-danger px-1.5 text-xs font-bold text-white"
                      aria-label={`${nbAlertes} alertes`}
                    >
                      {nbAlertes}
                    </span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )
}

/** Contenu de la barre latérale : logo, navigation, rappel de la règle d'or. */
function BarreLaterale({ nbAlertes, onChoix }: { nbAlertes: number | null; onChoix?: () => void }) {
  return (
    <div className="flex h-full flex-col gap-8 px-4 py-6">
      <Link to="/" onClick={onChoix} className="px-2">
        <Logo />
      </Link>
      <div className="flex-1">
        <Navigation nbAlertes={nbAlertes} onChoix={onChoix} />
      </div>
      <div className="rounded-xl bg-white p-4 text-sm shadow-carte">
        <p className="flex items-center gap-2 font-semibold">
          <IconeBouclier className="size-4 text-success" /> Bruno valide toujours
        </p>
        <p className="mt-1 text-xs text-muted">Aucun devis ne part sans son accord.</p>
        <p className="mt-3 flex items-center gap-2 text-xs text-muted">
          <span
            aria-hidden="true"
            className={`size-2 rounded-full ${USE_MOCKS ? 'bg-warning' : 'bg-success'}`}
          />
          {USE_MOCKS ? 'Démo : données fictives' : 'Données réelles'}
        </p>
      </div>
    </div>
  )
}

export function Layout() {
  const { pathname } = useLocation()
  const [menuOuvert, setMenuOuvert] = useState(false)
  const alertes = useApi(getAlertes)
  const nbAlertes = alertes.statut === 'ok' ? compterAlertes(alertes.donnees) : null
  const dashboard = useApi(getDashboard) // pour la ligne « devis de l'historique à vérifier »
  const aFaire = elementsAFaire(
    alertes.statut === 'ok' ? alertes.donnees : null,
    dashboard.statut === 'ok' ? dashboard.donnees.a_verifier : null,
  )

  // Tiroir mobile : Échap pour fermer
  useEffect(() => {
    if (!menuOuvert) return
    const fermer = (e: KeyboardEvent) => e.key === 'Escape' && setMenuOuvert(false)
    window.addEventListener('keydown', fermer)
    return () => window.removeEventListener('keydown', fermer)
  }, [menuOuvert])

  return (
    <div className="min-h-screen lg:flex">
      {/* Barre latérale fixe (grand écran) */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto lg:block">
        <BarreLaterale nbAlertes={nbAlertes} />
      </aside>

      {/* Tiroir (mobile et tablette) */}
      {menuOuvert && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div
            className="absolute inset-0 bg-ink/40"
            onClick={() => setMenuOuvert(false)}
            aria-hidden="true"
          />
          <aside
            role="dialog"
            aria-modal="true"
            aria-label="Menu"
            className="absolute inset-y-0 left-0 w-72 overflow-y-auto bg-surface shadow-flotte motion-safe:animate-tiroir"
          >
            <button
              type="button"
              autoFocus
              onClick={() => setMenuOuvert(false)}
              aria-label="Fermer le menu"
              className="absolute top-5 right-4 inline-flex size-9 items-center justify-center rounded-full text-muted hover:bg-white hover:text-ink"
            >
              <IconeFermer className="size-4" />
            </button>
            <BarreLaterale nbAlertes={nbAlertes} onChoix={() => setMenuOuvert(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Barre du haut */}
        <header className="sticky top-0 z-20 flex items-center gap-3 bg-surface/85 px-4 py-4 backdrop-blur lg:px-8">
          <button
            type="button"
            onClick={() => setMenuOuvert(true)}
            aria-label="Ouvrir le menu"
            className="inline-flex size-10 items-center justify-center rounded-full border border-line bg-white shadow-carte lg:hidden"
          >
            <IconeMenu className="size-5" />
          </button>
          <p className="min-w-0 flex-1 truncate text-lg font-semibold">{titreDePage(pathname)}</p>

          <Link
            to="/referentiel"
            className="hidden rounded-full bg-linear-to-r from-brand via-[#ffc489] to-[#b9a8ff] p-px shadow-carte md:inline-flex"
          >
            <span className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 text-sm font-semibold hover:bg-surface">
              <IconeEtincelles className="size-4 text-brand-strong" /> Demander au copilote
            </span>
          </Link>
          <Link
            to="/pre-devis"
            className="inline-flex items-center gap-2 rounded-full bg-linear-to-b from-[#ff9a3d] to-brand px-4 py-2 text-sm font-semibold text-ink shadow-[0_4px_12px_rgb(242_124_0/0.3)] hover:brightness-105"
          >
            <IconePlus />
            <span className="hidden sm:inline">Nouveau pré-devis</span>
          </Link>
          {alertes.statut === 'ok' && <ClocheAFaire elements={aFaire} />}
        </header>

        <main className="w-full max-w-7xl flex-1 px-4 pb-10 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
