import type { ReponseReferentiel } from '@/types/api'

// Réponses fictives du référentiel (GraphRAG de Rim), choisies par mots-clés.
const reponses: { motsCles: string[]; reponse: ReponseReferentiel }[] = [
  {
    motsCles: ['gaudin', 'baie'],
    reponse: {
      reponse:
        'TVA à 5,5 % : la baie alu a un Uw de 1,40 (seuil ≤ 1,40) et le logement date de 1978 (plus de 2 ans). Pose par une entreprise RGE. Attestation client à faire signer.',
      sources: [
        {
          code: 'RGE-BAIE-02',
          extrait: 'Baie Uw ≤ 1,40, logement de plus de 2 ans, pose RGE → 5,5 %',
        },
        {
          code: 'Art. 278-0 bis A du CGI',
          extrait: 'Taux réduit des travaux de rénovation énergétique',
        },
      ],
    },
  },
  {
    motsCles: ['étage', 'etage', 'ascenseur', 'majoration'],
    reponse: {
      reponse:
        'Au 2e étage ou plus sans ascenseur, le temps de pose est majoré de 15 %. Elle se cumule avec la dépose de l’ancien dormant (+25 %).',
      sources: [
        { code: 'MAJ-CHNT-ACCES-08', extrait: 'Étage ≥ 2 sans ascenseur → +15 % de temps de pose' },
        {
          code: 'MAJ-CHNT-DEPOSE-07',
          extrait: 'Dépose de l’ancien dormant → +25 % de temps de pose',
        },
      ],
    },
  },
  {
    motsCles: ['millet', 'accord', 'remise'],
    reponse: {
      reponse:
        'L’accord Millet a expiré le 30/09/2026 : tout achat chez Millet est hors accord, sans remise. Les accords K-Line, Deceuninck et Bubendorff expirent le 31/12/2026.',
      sources: [{ code: 'Accords_Fournisseurs', extrait: 'Millet : inactif, fin 30/09/2026' }],
    },
  },
  {
    motsCles: ['local', 'commercial', '20'],
    reponse: {
      reponse:
        'Un local commercial ou professionnel relève du taux normal de 20 %, même en rénovation. Le taux réduit est réservé aux logements de plus de 2 ans.',
      sources: [
        {
          code: 'TVA-NEUF-AGENC-06',
          extrait: 'Local professionnel, neuf ou mobilier sur mesure → 20 %',
        },
      ],
    },
  },
]

export function referentielMock(question: string): ReponseReferentiel {
  const q = question.toLowerCase()
  const trouve = reponses.find((r) => r.motsCles.some((m) => q.includes(m)))
  return (
    trouve?.reponse ?? {
      reponse:
        'Je ne trouve pas de règle du référentiel qui réponde à cette question. Je préfère ne pas inventer : vérifiez dans le référentiel ou reformulez.',
      sources: [],
    }
  )
}

export const questionsSuggerees = [
  'Quelle TVA pour la baie alu des Gaudin ?',
  'Quelle majoration pour un 3e étage sans ascenseur ?',
  'L’accord Millet est-il toujours valable ?',
  'Quelle TVA pour un local commercial ?',
]
