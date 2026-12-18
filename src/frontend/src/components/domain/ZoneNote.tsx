import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { USE_MOCKS } from '@/api/client'
import { lirePhoto, transcrireAudio } from '@/api/services'
import { MenuSaisie, type Choix } from '@/components/domain/MenuSaisie'
import { PriseDeVue } from '@/components/domain/PriseDeVue'
import { Spinner } from '@/components/ui'
import {
  IconeEnvoyer,
  IconeFermer,
  IconeInfo,
  IconeMicro,
  IconeOndes,
  IconePhoto,
  IconeStop,
  IconeTeleverser,
} from '@/components/ui/icones'
import { useAppareil } from '@/hooks/useAppareil'
import { useDictee } from '@/hooks/useDictee'

// Zone de saisie de la note de chantier, façon messagerie d'IA.
// Photo : prise directe (téléphone, ou webcam d'ordinateur) ou téléversement.
// Voix : dictée en direct ou téléversement d'un enregistrement.
// Tout finit en texte dans la note : Bruno le relit avant de générer.

type Sorte = 'photo' | 'audio'

const REGLES: Record<Sorte, { type: string; max: number; nomMax: string; erreur: string }> = {
  photo: { type: 'image/', max: 10, nomMax: '10 Mo', erreur: 'Ce fichier n’est pas une image.' },
  audio: {
    type: 'audio/',
    max: 25,
    nomMax: '25 Mo',
    erreur: 'Ce fichier n’est pas un enregistrement audio.',
  },
}

export function ZoneNote({
  note,
  onNote,
  onGenerer,
  chargement,
}: {
  note: string
  onNote: (note: string | ((avant: string) => string)) => void
  onGenerer: () => void
  chargement: boolean
}) {
  const champ = useRef<HTMLTextAreaElement>(null)
  const entreeAppareilPhoto = useRef<HTMLInputElement>(null)
  const entreeImage = useRef<HTMLInputElement>(null)
  const entreeAudio = useRef<HTMLInputElement>(null)

  const { tactile, camera } = useAppareil()
  const [webcam, setWebcam] = useState(false)
  const [jointe, setJointe] = useState<{ sorte: Sorte; nom: string; url: string } | null>(null)
  const [traitement, setTraitement] = useState(false)
  const [erreurFichier, setErreurFichier] = useState<string | null>(null)

  // Ajoute un texte (dicté, lu ou transcrit) à la suite de la note
  const ajouter = (texte: string, separateur: string) =>
    onNote((n) => (n.trim() ? `${n.trimEnd()}${separateur}${texte}` : texte))

  const dictee = useDictee((t) => ajouter(t, ' '))

  // Le champ s'agrandit avec le texte (jusqu'à une hauteur maximale, puis défile)
  useEffect(() => {
    const c = champ.current
    if (!c) return
    c.style.height = 'auto'
    c.style.height = `${c.scrollHeight}px`
  }, [note])

  // Libère la pièce jointe en mémoire
  useEffect(() => {
    if (!jointe) return
    return () => URL.revokeObjectURL(jointe.url)
  }, [jointe])

  async function traiter(fichier: File, sorte: Sorte) {
    const regle = REGLES[sorte]
    setErreurFichier(null)
    if (!fichier.type.startsWith(regle.type)) return setErreurFichier(regle.erreur)
    if (fichier.size > regle.max * 1024 * 1024)
      return setErreurFichier(`Fichier trop lourd (${regle.nomMax} maximum).`)

    setJointe({ sorte, nom: fichier.name, url: URL.createObjectURL(fichier) })
    setTraitement(true)
    try {
      const { note: texte } =
        sorte === 'photo' ? await lirePhoto(fichier) : await transcrireAudio(fichier)
      ajouter(texte, '\n\n')
    } catch (err) {
      setErreurFichier(
        err instanceof Error ? err.message : 'Le fichier n’a pas pu être lu. Réessayez.',
      )
    } finally {
      setTraitement(false)
    }
  }

  const choisi = (sorte: Sorte) => (e: ChangeEvent<HTMLInputElement>) => {
    const fichier = e.target.files?.[0]
    e.target.value = '' // permet de reprendre le même fichier
    if (fichier) void traiter(fichier, sorte)
  }

  // Choix proposés selon l'appareil
  const choixPhoto: Choix[] = [
    ...(tactile
      ? [
          {
            id: 'prendre',
            libelle: 'Prendre une photo',
            icone: <IconePhoto className="size-4" />,
            action: () => entreeAppareilPhoto.current?.click(),
          },
        ]
      : camera
        ? [
            {
              id: 'webcam',
              libelle: 'Prendre une photo',
              icone: <IconePhoto className="size-4" />,
              action: () => setWebcam(true),
            },
          ]
        : []),
    {
      id: 'image',
      libelle: 'Téléverser une image',
      icone: <IconeTeleverser className="size-4" />,
      action: () => entreeImage.current?.click(),
    },
  ]
  const choixVoix: Choix[] = [
    ...(dictee.disponible
      ? [
          {
            id: 'dicter',
            libelle: 'Dicter en direct',
            icone: <IconeMicro className="size-4" />,
            action: dictee.demarrer,
          },
        ]
      : []),
    {
      id: 'audio',
      libelle: 'Téléverser un enregistrement',
      icone: <IconeOndes className="size-4" />,
      action: () => entreeAudio.current?.click(),
    },
  ]

  const occupe = chargement || traitement || dictee.traitement
  const peutGenerer = note.trim() !== '' && !occupe && !dictee.ecoute
  const erreur = dictee.erreur ?? erreurFichier

  return (
    <div>
      {/* Entrées de fichiers, cachées : ouvertes par les menus */}
      <input
        ref={entreeAppareilPhoto}
        type="file"
        accept="image/*"
        capture="environment"
        onChange={choisi('photo')}
        className="hidden"
        tabIndex={-1}
      />
      <input
        ref={entreeImage}
        type="file"
        accept="image/*"
        onChange={choisi('photo')}
        className="hidden"
        tabIndex={-1}
      />
      <input
        ref={entreeAudio}
        type="file"
        accept="audio/*"
        onChange={choisi('audio')}
        className="hidden"
        tabIndex={-1}
      />
      {webcam && (
        <PriseDeVue onPhoto={(f) => void traiter(f, 'photo')} onFermer={() => setWebcam(false)} />
      )}

      <div className="rounded-lg border border-line bg-white shadow-sm transition focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/20">
        {/* Pièce jointe : photo ou enregistrement */}
        {jointe && (
          <div className="flex items-center gap-3 px-3 pt-3">
            <div className="relative shrink-0">
              {jointe.sorte === 'photo' ? (
                <img
                  src={jointe.url}
                  alt="Photo de chantier jointe"
                  className="size-14 rounded-md border border-line object-cover"
                />
              ) : (
                <span className="flex size-14 items-center justify-center rounded-md border border-line bg-surface text-muted">
                  <IconeOndes className="size-6" />
                </span>
              )}
              {traitement && (
                <span className="absolute inset-0 flex items-center justify-center rounded-md bg-white/70">
                  <Spinner />
                </span>
              )}
              <button
                type="button"
                onClick={() => setJointe(null)}
                disabled={traitement}
                title="Retirer la pièce jointe"
                aria-label="Retirer la pièce jointe"
                className="absolute -top-2 -right-2 inline-flex size-5 items-center justify-center rounded-full bg-ink text-white disabled:opacity-40"
              >
                <IconeFermer />
              </button>
            </div>
            <div className="min-w-0 flex-1 text-xs" aria-live="polite">
              <p className="truncate font-bold">{jointe.nom}</p>
              <p className="text-muted">
                {traitement
                  ? jointe.sorte === 'photo'
                    ? 'Lecture de la photo…'
                    : 'Transcription de l’enregistrement…'
                  : 'Texte ajouté à la note, à relire.'}
              </p>
              {USE_MOCKS && !traitement && (
                <p className="text-subtle">Démo : texte d’exemple, la lecture réelle arrive.</p>
              )}
              {jointe.sorte === 'audio' && (
                <audio controls src={jointe.url} className="mt-1 h-8 w-full max-w-xs">
                  Lecture audio non disponible.
                </audio>
              )}
            </div>
          </div>
        )}

        <label htmlFor="note" className="sr-only">
          Note de chantier
        </label>
        <textarea
          id="note"
          ref={champ}
          value={note}
          onChange={(e) => onNote(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && peutGenerer) {
              e.preventDefault()
              onGenerer()
            }
          }}
          rows={4}
          placeholder="Écrivez, dictez ou photographiez votre note de chantier…"
          className="block max-h-80 min-h-28 w-full resize-none bg-transparent px-4 pt-3 text-sm focus-visible:outline-none"
        />

        {/* État de la dictée locale */}
        {dictee.ecoute && (
          <p aria-live="polite" className="px-4 text-sm text-subtle italic">
            Je vous écoute… Arrêtez l’enregistrement pour transcrire la note sur ce PC.
          </p>
        )}
        {dictee.traitement && (
          <p role="status" className="px-4 text-sm text-subtle italic">
            Transcription locale en cours…
          </p>
        )}

        {/* Barre d'outils */}
        <div className="flex items-center gap-1 px-2 pt-1 pb-2">
          <MenuSaisie
            libelle="Ajouter une photo"
            icone={<IconePhoto />}
            choix={choixPhoto}
            disabled={occupe || dictee.ecoute}
          />

          {dictee.ecoute ? (
            <button
              type="button"
              onClick={dictee.arreter}
              title="Arrêter la dictée"
              aria-label="Arrêter la dictée"
              className="inline-flex size-9 items-center justify-center rounded-full bg-danger text-white motion-safe:animate-pulse"
            >
              <IconeStop />
            </button>
          ) : (
            <MenuSaisie
              libelle="Ajouter de la voix"
              icone={<IconeMicro />}
              choix={choixVoix}
              disabled={occupe}
            />
          )}

          <button
            type="button"
            onClick={onGenerer}
            disabled={!peutGenerer}
            title="Générer le pré-devis (Cmd ou Ctrl + Entrée)"
            className="ml-auto inline-flex items-center gap-2 rounded-sm bg-brand px-4 py-2 text-sm font-bold text-ink hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {chargement ? <Spinner /> : <IconeEnvoyer />}
            {chargement ? 'Analyse…' : 'Générer le pré-devis'}
          </button>
        </div>
      </div>

      {erreur && (
        <p role="alert" className="mt-2 text-xs text-danger">
          {erreur}
        </p>
      )}
      <p className="mt-2 flex items-center gap-1.5 text-xs text-muted">
        <IconeInfo /> Relisez la note avant de générer : c’est elle que le copilote analyse.
      </p>
    </div>
  )
}
