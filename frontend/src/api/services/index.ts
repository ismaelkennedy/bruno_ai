import { api, delai, USE_MOCKS } from '@/api/client'
import { alertesMock } from '@/api/mocks/alertes'
import { dashboardMock } from '@/api/mocks/dashboard'
import { preDevisMock } from '@/api/mocks/preDevis'
import { referentielMock } from '@/api/mocks/referentiel'
import type {
  Alertes,
  Dashboard,
  LignePreDevis,
  PreDevis,
  ReponseReferentiel,
  StatutPreDevis,
} from '@/types/api'

// Chaque écran passe par ces fonctions : elles renvoient les mocks ou appellent la vraie API
// selon VITE_USE_MOCKS. Les routes sont une proposition, à confirmer avec Melissa.

export const getDashboard = (): Promise<Dashboard> =>
  USE_MOCKS ? delai(dashboardMock) : api('/dashboard')

export const getAlertes = (): Promise<Alertes> => (USE_MOCKS ? delai(alertesMock) : api('/alertes'))

export const genererPreDevis = (note: string): Promise<PreDevis> =>
  USE_MOCKS
    ? delai(preDevisMock(note), 1200)
    : api('/pre-devis', { method: 'POST', body: JSON.stringify({ note }) })

export const deciderPreDevis = (
  id: string,
  decision: 'valider' | 'rejeter',
  lignes: LignePreDevis[],
): Promise<{ id: string; statut: StatutPreDevis }> =>
  USE_MOCKS
    ? delai({ id, statut: decision === 'valider' ? 'validé' : 'rejeté' })
    : api(`/pre-devis/${id}/decision`, {
        method: 'POST',
        body: JSON.stringify({ decision, lignes }),
      })

export const poserQuestion = (question: string): Promise<ReponseReferentiel> =>
  USE_MOCKS
    ? delai(referentielMock(question), 800)
    : api('/referentiel/question', { method: 'POST', body: JSON.stringify({ question }) })

/** Nombre total d'alertes, pour la pastille de la navigation. */
export const compterAlertes = (a: Alertes) =>
  Object.values(a).reduce((total, liste) => total + liste.length, 0)
