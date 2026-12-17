// Formatage à la française : 8 330,00 €, 41,9 %, 17/12/2026.

const euroFormat = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' })
const euroRondFormat = new Intl.NumberFormat('fr-FR', {
  style: 'currency',
  currency: 'EUR',
  maximumFractionDigits: 0,
})

export const euros = (n: number) => euroFormat.format(n)
export const eurosRonds = (n: number) => euroRondFormat.format(n)

export const pourcent = (n: number) =>
  `${n.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} %`

export const tauxTva = (n: number) => `${n.toLocaleString('fr-FR')} %`

export const date = (iso: string) =>
  new Date(iso).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' })

/** pluriel(1, 'doublon', 'doublons') → « 1 doublon » ; pluriel(3, …) → « 3 doublons » */
export const pluriel = (n: number, singulier: string, plurielForme: string) =>
  `${n} ${n > 1 ? plurielForme : singulier}`

/** « 2026-10 » → « oct. 2026 » */
export const mois = (iso: string) =>
  new Date(`${iso}-01`).toLocaleDateString('fr-FR', { month: 'short', year: 'numeric' })
