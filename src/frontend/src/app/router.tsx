import { createBrowserRouter } from 'react-router'
import { Layout } from '@/app/Layout'
import { AccueilPage } from '@/pages/AccueilPage'
import { AlertesPage } from '@/pages/AlertesPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DevisDetailPage } from '@/pages/DevisDetailPage'
import { DevisPage } from '@/pages/DevisPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { MonitoringPage } from '@/pages/MonitoringPage'
import { PreDevisPage } from '@/pages/PreDevisPage'
import { ReferentielPage } from '@/pages/ReferentielPage'

export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <AccueilPage /> },
      { path: 'chiffres', element: <DashboardPage /> },
      { path: 'devis', element: <DevisPage /> },
      { path: 'devis/:numero', element: <DevisDetailPage /> },
      { path: 'pre-devis', element: <PreDevisPage /> },
      { path: 'pre-devis/:id', element: <PreDevisPage /> },
      { path: 'referentiel', element: <ReferentielPage /> },
      { path: 'alertes', element: <AlertesPage /> },
      { path: 'monitoring', element: <MonitoringPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
])
