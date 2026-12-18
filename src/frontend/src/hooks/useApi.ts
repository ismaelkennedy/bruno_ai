import { useEffect, useState } from 'react'

type Etat<T> =
  { statut: 'chargement' } | { statut: 'erreur'; message: string } | { statut: 'ok'; donnees: T }

/** Charge des données au montage de l'écran et expose chargement / erreur / données. */
export function useApi<T>(charger: () => Promise<T>): Etat<T> {
  const [etat, setEtat] = useState<Etat<T>>({ statut: 'chargement' })

  useEffect(() => {
    let actif = true
    charger()
      .then((donnees) => actif && setEtat({ statut: 'ok', donnees }))
      .catch(
        (e: unknown) =>
          actif &&
          setEtat({
            statut: 'erreur',
            message: e instanceof Error ? e.message : 'Erreur inconnue',
          }),
      )
    return () => {
      actif = false
    }
    // charger est une fonction de service stable (définie hors composant)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return etat
}
