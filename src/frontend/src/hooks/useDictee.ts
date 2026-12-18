import { useEffect, useRef, useState } from 'react'
import { transcrireAudio } from '@/api/services'

const TYPES_AUDIO = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4']

function messageErreur(erreur: unknown) {
  if (erreur instanceof DOMException && erreur.name === 'NotAllowedError')
    return 'Accès au micro refusé : autorisez-le dans les réglages du navigateur.'
  if (erreur instanceof DOMException && erreur.name === 'NotFoundError')
    return 'Aucun micro détecté.'
  if (erreur instanceof Error) return erreur.message
  return 'La dictée a échoué. Vérifiez le micro et réessayez.'
}

/** Enregistre depuis le navigateur, puis transcrit localement via l'API du projet. */
export function useDictee(onTexte: (texte: string) => void) {
  const [ecoute, setEcoute] = useState(false)
  const [traitement, setTraitement] = useState(false)
  const [erreur, setErreur] = useState<string | null>(null)
  const enregistreur = useRef<MediaRecorder | null>(null)
  const flux = useRef<MediaStream | null>(null)
  const morceaux = useRef<Blob[]>([])
  const rappel = useRef(onTexte)

  useEffect(() => {
    rappel.current = onTexte
  }, [onTexte])

  useEffect(
    () => () => {
      if (enregistreur.current && enregistreur.current.state !== 'inactive') {
        enregistreur.current.onstop = null
        enregistreur.current.onerror = null
        enregistreur.current.stop()
      }
      flux.current?.getTracks().forEach((piste) => piste.stop())
    },
    [],
  )

  async function demarrer() {
    if (!disponible || enregistreur.current || traitement) return
    setErreur(null)

    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true })
      flux.current = media
      const type = TYPES_AUDIO.find((candidat) => MediaRecorder.isTypeSupported(candidat))
      const recorder = new MediaRecorder(media, type ? { mimeType: type } : undefined)
      morceaux.current = []
      enregistreur.current = recorder

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) morceaux.current.push(event.data)
      }
      recorder.onerror = () => {
        setErreur("L'enregistrement du micro a échoué.")
        setEcoute(false)
      }
      recorder.onstop = () => {
        const contenu = new Blob(morceaux.current, {
          type: recorder.mimeType || morceaux.current[0]?.type || 'audio/webm',
        })
        morceaux.current = []
        enregistreur.current = null
        flux.current?.getTracks().forEach((piste) => piste.stop())
        flux.current = null
        setEcoute(false)

        if (!contenu.size) {
          setErreur('Aucune voix enregistrée. Réessayez près du micro.')
          return
        }

        const typeContenu = contenu.type || 'audio/webm'
        const extension = typeContenu.split(';')[0].split('/')[1] || 'webm'
        const fichier = new File([contenu], `dictee.${extension}`, { type: typeContenu })
        setTraitement(true)
        void transcrireAudio(fichier)
          .then(({ note }) => {
            if (note.trim()) rappel.current(note.trim())
            else setErreur('Aucune parole détectée. Réessayez près du micro.')
          })
          .catch((cause: unknown) => setErreur(messageErreur(cause)))
          .finally(() => setTraitement(false))
      }

      recorder.start()
      setEcoute(true)
    } catch (cause) {
      flux.current?.getTracks().forEach((piste) => piste.stop())
      flux.current = null
      setErreur(messageErreur(cause))
    }
  }

  function arreter() {
    if (enregistreur.current?.state === 'recording') enregistreur.current.stop()
  }

  const disponible =
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof MediaRecorder !== 'undefined'

  return { disponible, ecoute, traitement, erreur, demarrer, arreter }
}
