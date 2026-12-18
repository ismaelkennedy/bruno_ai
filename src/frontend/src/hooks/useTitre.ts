import { useEffect } from 'react'

/** Titre de l'onglet du navigateur pour chaque page. */
export function useTitre(titre: string) {
  useEffect(() => {
    document.title = `${titre} · Copilote de Bruno`
  }, [titre])
}
