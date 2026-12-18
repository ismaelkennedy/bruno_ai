import { useState } from 'react'
import { pluriel } from '@/lib/format'
import type { Dashboard } from '@/types/api'

// Message « devis de l'historique à vérifier », en haut du tableau de bord.
// Bruno peut le fermer : il reste fermé jusqu'à la fin de la visite (sessionStorage),
// puis revient tant que les devis ne sont pas corrigés.

const CLE = 'copilote.bandeau-a-verifier.ferme'

export function BandeauAVerifier({ aVerifier }: { aVerifier: Dashboard['a_verifier'] }) {
  const [ferme, setFerme] = useState(() => sessionStorage.getItem(CLE) === '1')

  if (ferme || aVerifier.devis_a_verifier === 0) return null

  const fermer = () => {
    sessionStorage.setItem(CLE, '1')
    setFerme(true)
  }

  return (
    <section
      aria-label="Devis à vérifier"
      className="flex items-start gap-3 rounded-md border border-warning/30 border-l-4 border-l-warning bg-warning/10 p-4 text-sm"
    >
      <span aria-hidden="true" className="text-lg leading-none text-warning">
        ⚠
      </span>
      <div className="flex-1">
        <p className="font-bold text-ink">
          {pluriel(aVerifier.devis_a_verifier, 'devis', 'devis')} de l’historique{' '}
          {aVerifier.devis_a_verifier > 1 ? 'sont' : 'est'} à vérifier : les chiffres ci-dessous
          peuvent en être faussés.
        </p>
        <p className="mt-1 text-warning">
          {pluriel(aVerifier.statuts_inconnus, 'statut inconnu', 'statuts inconnus')} ·{' '}
          {pluriel(aVerifier.tva_inconnues, 'TVA inconnue', 'TVA inconnues')} ·{' '}
          {pluriel(aVerifier.doublons_a_confirmer, 'doublon possible', 'doublons possibles')}
        </p>
      </div>
      <button
        type="button"
        onClick={fermer}
        className="rounded-sm px-2 py-1 text-muted hover:bg-white hover:text-ink"
        aria-label="Masquer ce message jusqu’à la prochaine visite"
      >
        ✕
      </button>
    </section>
  )
}
