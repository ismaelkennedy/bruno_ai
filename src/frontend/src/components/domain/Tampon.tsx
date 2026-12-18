import type { StatutPreDevis } from '@/types/api'

// Tampon encreur posé sur le pré-devis : rappelle d'un coup d'œil que rien ne part
// sans la validation de Bruno. Il « s'abat » quand le statut change (animation tamponner).

const tampons: Record<StatutPreDevis, { texte: string; couleur: string }> = {
  brouillon: { texte: 'Brouillon', couleur: 'text-warning' },
  validé: { texte: 'Validé par Bruno', couleur: 'text-success' },
  rejeté: { texte: 'Rejeté', couleur: 'text-danger' },
}

export function Tampon({ statut }: { statut: StatutPreDevis }) {
  const t = tampons[statut]
  return (
    <span
      key={statut} // nouveau statut = nouveau coup de tampon
      role="status"
      className={`tampon text-sm ${t.couleur} motion-safe:animate-tamponner`}
    >
      {t.texte}
    </span>
  )
}
