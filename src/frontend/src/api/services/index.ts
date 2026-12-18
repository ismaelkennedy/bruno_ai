import { api, apiFlux, ApiError, delai, USE_MOCKS } from '@/api/client'
import { alertesMock } from '@/api/mocks/alertes'
import { dashboardMock } from '@/api/mocks/dashboard'
import { noteAudioMock, notePhotoMock, preDevisMock } from '@/api/mocks/preDevis'
import { referentielMock } from '@/api/mocks/referentiel'
import type {
  Alertes,
  Dashboard,
  DevisDetail,
  DevisResume,
  EtapePreDevis,
  EvenementPreDevis,
  LignePreDevis,
  NoteExtraite,
  PreDevis,
  PreDevisResume,
  ReponseReferentiel,
  RapportMonitoring,
  StatutPreDevis,
} from '@/types/api'

// Chaque écran passe par ces fonctions : elles renvoient les mocks ou appellent la vraie API
// selon VITE_USE_MOCKS.

export const getDashboard = (): Promise<Dashboard> =>
  USE_MOCKS ? delai(dashboardMock) : api('/dashboard')

export const getAlertes = (): Promise<Alertes> => (USE_MOCKS ? delai(alertesMock) : api('/alertes'))

/** Contrôle réel des services : ne passe pas par les mocks, même en mode démonstration. */
export const getMonitoring = (): Promise<RapportMonitoring> => api('/monitoring')

export const getPreDevisList = (statut?: StatutPreDevis): Promise<PreDevisResume[]> =>
  USE_MOCKS
    ? delai([])
    : api(`/pre-devis${statut ? `?statut=${encodeURIComponent(statut)}` : ''}`)

export const getPreDevisDetail = (id: string): Promise<PreDevis> =>
  api(`/pre-devis/${encodeURIComponent(id)}`)

export const enregistrerBrouillon = (preDevis: PreDevis): Promise<PreDevis> =>
  USE_MOCKS
    ? delai(preDevis)
    : api(`/pre-devis/${encodeURIComponent(preDevis.id)}`, {
        method: 'PATCH',
        body: JSON.stringify({ lignes: preDevis.lignes }),
      })

export const getDevisDetail = (numero: string): Promise<DevisDetail> =>
  api(`/devis/${encodeURIComponent(numero)}`)

export const getDevisList = (): Promise<DevisResume[]> =>
  USE_MOCKS ? delai(dashboardMock.devis_recents) : api('/devis')

export const genererPreDevis = (
  note: string,
  onEtape?: (etape: EtapePreDevis) => void,
): Promise<PreDevis> =>
  USE_MOCKS
    ? delai(preDevisMock(note), 1200)
    : apiFlux<EvenementPreDevis, PreDevis>(
        '/pre-devis/progression',
        { method: 'POST', body: JSON.stringify({ note }) },
        (evenement) => {
          if (evenement.type === 'etape') {
            onEtape?.(evenement.etape)
            return undefined
          }
          if (evenement.type === 'erreur') throw new ApiError(evenement.message)
          return evenement.pre_devis
        },
      )

/** Envoie un fichier en multipart (photo ou audio). */
function envoyerFichier(chemin: string, champ: string, fichier: File): Promise<NoteExtraite> {
  const donnees = new FormData()
  donnees.append(champ, fichier)
  return api(chemin, { method: 'POST', body: donnees })
}

/** Photo de chantier → texte de la note (Bruno le relit avant de générer). */
export const lirePhoto = (image: File): Promise<NoteExtraite> =>
  USE_MOCKS
    ? delai({ note: notePhotoMock }, 1500)
    : envoyerFichier('/pre-devis/lire-photo', 'image', image)

/** Enregistrement vocal → texte de la note (Bruno le relit avant de générer). */
export const transcrireAudio = (audio: File): Promise<NoteExtraite> =>
  USE_MOCKS
    ? delai({ note: noteAudioMock }, 2000)
    : envoyerFichier('/pre-devis/transcrire-audio', 'audio', audio)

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
