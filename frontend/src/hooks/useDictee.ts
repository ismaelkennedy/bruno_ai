import { useEffect, useRef, useState } from 'react'

// Dictée vocale avec la reconnaissance vocale du navigateur (Web Speech API).
// Disponible sur Chrome, Edge et Safari ; pas sur Firefox (le bouton est alors masqué).
// Attention : sur Chrome, l'audio est transcrit par les serveurs de Google.

// Types minimaux : l'API n'est pas encore décrite dans les types standards de TypeScript.
type ResultatReco = { isFinal: boolean; 0: { transcript: string } }
type EvenementReco = { resultIndex: number; results: ArrayLike<ResultatReco> }
type Reconnaissance = {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((e: EvenementReco) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  start(): void
  stop(): void
  abort(): void
}
type ConstructeurReco = new () => Reconnaissance

const fenetre = window as unknown as {
  SpeechRecognition?: ConstructeurReco
  webkitSpeechRecognition?: ConstructeurReco
}
const Reco = fenetre.SpeechRecognition ?? fenetre.webkitSpeechRecognition

const messages: Record<string, string> = {
  'not-allowed': 'Accès au micro refusé : autorisez-le dans les réglages du navigateur.',
  'service-not-allowed': 'Accès au micro refusé : autorisez-le dans les réglages du navigateur.',
  'audio-capture': 'Aucun micro détecté.',
  'no-speech': 'Aucune voix détectée. Réessayez en parlant près du micro.',
  network: 'La dictée a besoin d’une connexion internet.',
}

/** onTexte reçoit chaque phrase reconnue, une fois terminée. */
export function useDictee(onTexte: (texte: string) => void) {
  const [ecoute, setEcoute] = useState(false)
  const [provisoire, setProvisoire] = useState('') // phrase en cours, pas encore terminée
  const [erreur, setErreur] = useState<string | null>(null)
  const reco = useRef<Reconnaissance | null>(null)
  const rappel = useRef(onTexte)

  useEffect(() => {
    rappel.current = onTexte
  }, [onTexte])

  // Quitter la page coupe le micro
  useEffect(() => () => reco.current?.abort(), [])

  function demarrer() {
    if (!Reco || reco.current) return
    const r = new Reco()
    r.lang = 'fr-FR'
    r.continuous = true
    r.interimResults = true

    r.onresult = (e) => {
      let enCours = ''
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const res = e.results[i]
        if (res.isFinal) rappel.current(res[0].transcript.trim())
        else enCours += res[0].transcript
      }
      setProvisoire(enCours)
    }
    r.onerror = (e) => {
      if (e.error !== 'aborted') setErreur(messages[e.error] ?? 'La dictée s’est interrompue.')
    }
    r.onend = () => {
      reco.current = null
      setEcoute(false)
      setProvisoire('')
    }

    setErreur(null)
    r.start()
    reco.current = r
    setEcoute(true)
  }

  const arreter = () => reco.current?.stop()

  return { disponible: Boolean(Reco), ecoute, provisoire, erreur, demarrer, arreter }
}
