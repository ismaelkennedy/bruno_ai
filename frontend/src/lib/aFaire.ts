import { pluriel } from '@/lib/format'
import type { Alertes, Dashboard } from '@/types/api'

// Transforme les alertes en une liste « À faire » courte, de la plus urgente à la moins urgente.
// Chaque ligne renvoie vers l'endroit où Bruno peut agir.

export type Urgence = 'haute' | 'moyenne' | 'basse'

export type ElementAFaire = {
  id: string
  libelle: string
  nombre: number
  urgence: Urgence
  lien: string
}

const ordre: Record<Urgence, number> = { haute: 0, moyenne: 1, basse: 2 }

export function elementsAFaire(
  alertes: Alertes | null,
  aVerifier: Dashboard['a_verifier'] | null,
): ElementAFaire[] {
  const elements: ElementAFaire[] = []

  if (alertes) {
    const a = alertes
    elements.push(
      {
        id: 'tva',
        nombre: a.tva_sans_attestation.length,
        libelle: `${pluriel(a.tva_sans_attestation.length, 'attestation', 'attestations')} TVA à récupérer`,
        urgence: 'haute',
        lien: '/alertes#tva',
      },
      {
        id: 'doubles',
        nombre: a.doubles_affectations.length,
        libelle: `${pluriel(a.doubles_affectations.length, 'équipe prévue', 'équipes prévues')} deux fois`,
        urgence: 'haute',
        lien: '/alertes#doubles',
      },
      {
        id: 'relances',
        nombre: a.devis_sans_reponse.length,
        libelle: `${pluriel(a.devis_sans_reponse.length, 'devis', 'devis')} à relancer`,
        urgence: 'moyenne',
        lien: '/alertes#relances',
      },
      {
        id: 'accords',
        nombre: a.accords.length,
        libelle: `${pluriel(a.accords.length, 'accord fournisseur', 'accords fournisseurs')} à renégocier`,
        urgence: 'moyenne',
        lien: '/alertes#accords',
      },
      {
        id: 'hausses',
        nombre: a.hausses_prix.length,
        libelle: `${pluriel(a.hausses_prix.length, 'prix d’achat', 'prix d’achat')} en hausse`,
        urgence: 'moyenne',
        lien: '/alertes#hausses',
      },
      {
        id: 'heures',
        nombre: a.heures_depassees.length,
        libelle: `${pluriel(a.heures_depassees.length, 'chantier', 'chantiers')} au-delà des heures`,
        urgence: 'basse',
        lien: '/alertes#heures',
      },
      {
        id: 'compta',
        nombre: a.compta_a_verifier.length,
        libelle: `${pluriel(a.compta_a_verifier.length, 'point', 'points')} de compta à vérifier`,
        urgence: 'basse',
        lien: '/alertes#compta',
      },
    )
  }

  if (aVerifier) {
    elements.push({
      id: 'historique',
      nombre: aVerifier.devis_a_verifier,
      libelle: `${pluriel(aVerifier.devis_a_verifier, 'devis', 'devis')} de l’historique à vérifier`,
      urgence: 'moyenne',
      lien: '/chiffres',
    })
  }

  // sort est stable : à urgence égale, l'ordre ci-dessus est conservé
  return elements.filter((e) => e.nombre > 0).sort((x, y) => ordre[x.urgence] - ordre[y.urgence])
}
