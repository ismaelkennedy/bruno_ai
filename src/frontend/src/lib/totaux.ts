import type { LignePreDevis, TauxTva } from '@/types/api'

// Calculs du devis. Tout est arrondi au centime à chaque étape,
// pour éviter l'erreur d'un centime relevée dans les vieux devis de Bruno.

export const arrondi = (n: number) => Math.round(n * 100) / 100

export const totalLigne = (l: Pick<LignePreDevis, 'quantite' | 'prix_unitaire_ht'>) =>
  arrondi(l.quantite * l.prix_unitaire_ht)

export const totalLigneAvecPose = (l: LignePreDevis) =>
  arrondi(totalLigne(l) + (l.pose_ht ?? 0))

export type Totaux = {
  ht: number
  parTaux: { taux: TauxTva; base_ht: number; tva: number }[] // une ligne par taux présent
  tva: number
  ttc: number | null
  tvaAConfirmer: number // nombre de lignes sans TVA choisie
  poseAConfirmer: number
}

export function calculerTotaux(lignes: LignePreDevis[]): Totaux {
  const bases = new Map<TauxTva, number>()
  let ht = 0
  let tvaAConfirmer = 0
  let poseAConfirmer = 0

  for (const l of lignes) {
    const total = totalLigneAvecPose(l)
    ht += total
    if (l.pose_ht === null) poseAConfirmer++
    if (l.tva === null) tvaAConfirmer++
    else bases.set(l.tva, (bases.get(l.tva) ?? 0) + total)
  }

  const parTaux = [...bases.entries()]
    .sort(([a], [b]) => a - b)
    .map(([taux, base]) => ({ taux, base_ht: arrondi(base), tva: arrondi((base * taux) / 100) }))

  const tva = arrondi(parTaux.reduce((s, t) => s + t.tva, 0))
  ht = arrondi(ht)
  const complet = lignes.length > 0 && tvaAConfirmer === 0 && poseAConfirmer === 0
  return {
    ht,
    parTaux,
    tva,
    ttc: complet ? arrondi(ht + tva) : null,
    tvaAConfirmer,
    poseAConfirmer,
  }
}
