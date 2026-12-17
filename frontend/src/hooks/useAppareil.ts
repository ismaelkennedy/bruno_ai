import { useEffect, useState } from 'react'

// Ce que sait faire l'appareil de Bruno, pour adapter la saisie :
// - tactile : téléphone ou tablette → l'appareil photo s'ouvre directement (attribut capture) ;
// - camera : une caméra est branchée (webcam d'ordinateur) → fenêtre de prise de vue dans le site.

export function useAppareil() {
  const [tactile] = useState(() => window.matchMedia('(pointer: coarse)').matches)
  const [camera, setCamera] = useState(false)

  useEffect(() => {
    let actif = true
    // enumerateDevices indique s'il y a une caméra, sans demander l'autorisation
    navigator.mediaDevices
      ?.enumerateDevices()
      .then((liste) => actif && setCamera(liste.some((d) => d.kind === 'videoinput')))
      .catch(() => {})
    return () => {
      actif = false
    }
  }, [])

  return { tactile, camera }
}
