import { Badge, type Ton } from '@/components/ui'
import type { StatutDevis, StatutPreDevis } from '@/types/api'

const tonParStatut: Record<StatutDevis | StatutPreDevis, Ton> = {
  'à compléter': 'attention',
  'prêt à générer': 'marque',
  envoyé: 'neutre',
  relancé: 'attention',
  signé: 'succes',
  refusé: 'danger',
  inconnu: 'neutre',
  brouillon: 'attention',
  validé: 'succes',
  rejeté: 'danger',
}

export function StatutBadge({ statut }: { statut: StatutDevis | StatutPreDevis }) {
  return <Badge ton={tonParStatut[statut]}>{statut}</Badge>
}
