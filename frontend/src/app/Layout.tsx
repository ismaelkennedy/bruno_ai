import { NavLink, Outlet } from 'react-router'
import { USE_MOCKS } from '@/api/client'
import { compterAlertes, getAlertes } from '@/api/services'
import { Logo } from '@/components/domain/Logo'
import { useApi } from '@/hooks/useApi'

const liens = [
  { to: '/', label: 'Tableau de bord' },
  { to: '/pre-devis', label: 'Pré-devis' },
  { to: '/referentiel', label: 'Référentiel' },
  { to: '/alertes', label: 'Alertes' },
]

export function Layout() {
  const alertes = useApi(getAlertes)
  const nbAlertes = alertes.statut === 'ok' ? compterAlertes(alertes.donnees) : null

  return (
    <div className="flex min-h-screen flex-col border-t-4 border-brand">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-3 md:flex-row md:items-center md:justify-between">
          <NavLink to="/" className="flex items-baseline gap-3">
            <Logo />
            <span className="text-sm text-muted">Copilote de Bruno</span>
          </NavLink>
          <nav aria-label="Navigation principale" className="-mx-1 flex gap-1 overflow-x-auto">
            {liens.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-2 rounded-sm px-3 py-2 text-sm font-bold whitespace-nowrap ${
                    isActive
                      ? 'bg-brand-soft text-ink'
                      : 'text-muted hover:bg-surface hover:text-ink'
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

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        <Outlet />
      </main>

      <footer className="border-t border-line py-4 text-center text-xs text-muted">
        Ateliers Michel · Copilote de Bruno · Bruno valide toujours avant l’envoi
        {USE_MOCKS && ' · Démo : données fictives'}
      </footer>
    </div>
  )
}
