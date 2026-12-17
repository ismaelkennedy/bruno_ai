import { useEffect, useRef, useState } from 'react'
import { IconeFermer, IconePhoto, IconeReprendre, IconeValider } from '@/components/ui/icones'

// Fenêtre de prise de vue avec la webcam (ordinateur).
// Sur téléphone, on n'en a pas besoin : l'appareil photo du système s'ouvre directement.

export function PriseDeVue({
  onPhoto,
  onFermer,
}: {
  onPhoto: (photo: File) => void
  onFermer: () => void
}) {
  const fenetre = useRef<HTMLDialogElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const flux = useRef<MediaStream | null>(null)
  const [cliche, setCliche] = useState<{ url: string; blob: Blob } | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)

  // Ouverture : fenêtre modale + démarrage de la caméra. Fermeture : caméra coupée.
  useEffect(() => {
    if (!fenetre.current?.open) fenetre.current?.showModal()
    let actif = true
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      .then((f) => {
        if (!actif) return f.getTracks().forEach((t) => t.stop())
        flux.current = f
        if (video.current) video.current.srcObject = f
      })
      .catch(() =>
        setErreur(
          'Caméra inaccessible : autorisez-la dans le navigateur, ou téléversez une image.',
        ),
      )
    return () => {
      actif = false
      flux.current?.getTracks().forEach((t) => t.stop())
    }
  }, [])

  // Libère le cliché en mémoire
  useEffect(() => {
    if (!cliche) return
    return () => URL.revokeObjectURL(cliche.url)
  }, [cliche])

  function capturer() {
    const v = video.current
    if (!v || !v.videoWidth) return
    const toile = document.createElement('canvas')
    toile.width = v.videoWidth
    toile.height = v.videoHeight
    toile.getContext('2d')?.drawImage(v, 0, 0)
    toile.toBlob(
      (blob) => blob && setCliche({ url: URL.createObjectURL(blob), blob }),
      'image/jpeg',
      0.9,
    )
  }

  function utiliser() {
    if (!cliche) return
    onPhoto(new File([cliche.blob], `photo-chantier-${Date.now()}.jpg`, { type: 'image/jpeg' }))
    onFermer()
  }

  const bouton =
    'inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-bold disabled:opacity-40'

  return (
    <dialog
      ref={fenetre}
      onClose={onFermer}
      aria-labelledby="titre-prise-de-vue"
      className="m-auto w-[min(92vw,40rem)] rounded-lg border border-line bg-white p-0 text-ink backdrop:bg-ink/60"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 id="titre-prise-de-vue" className="font-bold">
          Prendre une photo
        </h2>
        <button
          type="button"
          onClick={onFermer}
          aria-label="Fermer"
          className="inline-flex size-8 items-center justify-center rounded-full text-muted hover:bg-surface hover:text-ink"
        >
          <IconeFermer className="size-4" />
        </button>
      </div>

      <div className="bg-ink">
        {erreur ? (
          <p role="alert" className="p-8 text-center text-sm text-white">
            {erreur}
          </p>
        ) : (
          <>
            {/* La vidéo reste en place (cachée) pendant l'aperçu, pour pouvoir reprendre */}
            <video
              ref={video}
              autoPlay
              playsInline
              muted
              className={`mx-auto max-h-[60vh] ${cliche ? 'hidden' : ''}`}
            />
            {cliche && <img src={cliche.url} alt="Photo prise" className="mx-auto max-h-[60vh]" />}
          </>
        )}
      </div>

      <div className="flex justify-end gap-2 px-4 py-3">
        {cliche ? (
          <>
            <button
              type="button"
              onClick={() => setCliche(null)}
              className={`${bouton} border border-line hover:bg-surface`}
            >
              <IconeReprendre /> Reprendre
            </button>
            <button type="button" onClick={utiliser} className={`${bouton} bg-brand text-ink`}>
              <IconeValider /> Utiliser cette photo
            </button>
          </>
        ) : (
          <button
            type="button"
            onClick={capturer}
            disabled={Boolean(erreur)}
            className={`${bouton} bg-brand text-ink`}
          >
            <IconePhoto className="size-4" /> Capturer
          </button>
        )}
      </div>
    </dialog>
  )
}
