import type { ReactNode } from 'react'
import { NavLink, Outlet } from 'react-router'
import { USE_MOCKS } from '@/api/client'
import { compterAlertes, getAlertes, getDashboard } from '@/api/services'
import { Logo } from '@/components/domain/Logo'
import { PanneauAFaire } from '@/components/domain/PanneauAFaire'
import { useApi } from '@/hooks/useApi'
import { elementsAFaire } from '@/lib/aFaire'

const liens = [
  { to: '/', label: 'Tableau de bord' },
  { to: '/devis', label: 'Tous les devis' },
  { to: '/pre-devis', label: 'Pré-devis' },
  { to: '/referentiel', label: 'Référentiel' },
  { to: '/alertes', label: 'Alertes' },
  { to: '/monitoring', label: 'État de l’outil' },
]

/** Une case du cartouche (le bloc d'informations en bas d'un plan). */
function Case({ titre, children }: { titre: string; children: ReactNode }) {
  return (
    <div className="border-white/15 px-4 py-3 not-last:border-b md:not-last:border-r md:not-last:border-b-0">
      <p className="font-mono text-[10px] tracking-[0.2em] text-subtle uppercase">{titre}</p>
      <p className="mt-0.5 font-bold">{children}</p>
    </div>
  )
}

export function Layout() {
  const alertes = useApi(getAlertes)
  const nbAlertes = alertes.statut === 'ok' ? compterAlertes(alertes.donnees) : null
  const dashboard = useApi(getDashboard) // pour la ligne « devis de l'historique à vérifier »
  const aFaire = elementsAFaire(
    alertes.statut === 'ok' ? alertes.donnees : null,
    dashboard.statut === 'ok' ? dashboard.donnees.a_verifier : null,
  )

  return (
    <div className="flex min-h-screen flex-col">
      <div className="metre" aria-hidden="true" />
      <header className="bg-ink text-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 md:flex-row md:items-center md:justify-between">
          <NavLink to="/" className="flex items-baseline gap-3">
            <Logo surFonce />
            <span className="text-sm text-subtle">Copilote de Bruno</span>
          </NavLink>
          <nav aria-label="Navigation principale" className="-mx-1 flex gap-1 overflow-x-auto">
            {liens.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-3 py-2 text-sm font-bold whitespace-nowrap ${
                    isActive
                      ? 'text-white shadow-[inset_0_-3px_0_var(--color-brand)]'
                      : 'text-white/70 hover:text-white hover:shadow-[inset_0_-3px_0_rgb(255_255_255/0.25)]'
                  }`
                }
              >
                {l.label}
                {l.to === '/alertes' && nbAlertes !== null && nbAlertes > 0 && (
                  <span
                    className="rounded-full bg-danger px-1.5 text-xs text-white"
                    aria-label={`${nbAlertes} alertes`}
                  >
                    {nbAlertes}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-7xl flex-1 items-start gap-6 px-4 py-6">
        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
        {/* Affiché dès que les alertes sont chargées ; en cas d'erreur, la page Alertes l'indique */}
        {alertes.statut === 'ok' && <PanneauAFaire elements={aFaire} />}
      </div>

      {/* Pied de page couleur encre (marge basse sur mobile pour le bouton « À faire ») */}
      <footer className="mt-6 bg-ink pb-16 text-white lg:pb-0">
        <div className="mx-auto grid max-w-7xl text-xs md:grid-cols-4">
          <Case titre="Projet">Copilote de Bruno</Case>
          <Case titre="Entreprise">Ateliers Michel</Case>
          <Case titre="Règle">Bruno valide avant tout envoi</Case>
          <Case titre="Données">{USE_MOCKS ? 'Fictives (démo)' : 'Réelles'}</Case>
        </div>
      </footer>
    </div>
  )
}
