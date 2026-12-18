import type { ReactNode } from 'react'

// Icônes en trait fin, à la couleur du texte (currentColor). Dessinées ici : aucune dépendance.

function Icone({ children, className = 'size-5' }: { children: ReactNode; className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      {children}
    </svg>
  )
}

type P = { className?: string }

export const IconePhoto = ({ className }: P) => (
  <Icone className={className}>
    <path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" />
    <circle cx="12" cy="13" r="3" />
  </Icone>
)

export const IconeMicro = ({ className }: P) => (
  <Icone className={className}>
    <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
    <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
    <path d="M12 19v3" />
  </Icone>
)

export const IconeTeleverser = ({ className }: P) => (
  <Icone className={className}>
    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
    <path d="m17 8-5-5-5 5" />
    <path d="M12 3v12" />
  </Icone>
)

export const IconeOndes = ({ className }: P) => (
  <Icone className={className}>
    <path d="M2 10v3" />
    <path d="M6 6v11" />
    <path d="M10 3v18" />
    <path d="M14 8v7" />
    <path d="M18 5v13" />
    <path d="M22 10v3" />
  </Icone>
)

export const IconeStop = ({ className = 'size-4' }: P) => (
  <Icone className={className}>
    <rect x="6" y="6" width="12" height="12" rx="1" fill="currentColor" />
  </Icone>
)

export const IconeEnvoyer = ({ className = 'size-4' }: P) => (
  <Icone className={className}>
    <path d="m5 12 7-7 7 7" />
    <path d="M12 19V5" />
  </Icone>
)

export const IconeFermer = ({ className = 'size-3.5' }: P) => (
  <Icone className={className}>
    <path d="M18 6 6 18" />
    <path d="m6 6 12 12" />
  </Icone>
)

export const IconeInfo = ({ className = 'size-3.5 shrink-0' }: P) => (
  <Icone className={className}>
    <circle cx="12" cy="12" r="10" />
    <path d="M12 16v-4" />
    <path d="M12 8h.01" />
  </Icone>
)

export const IconeReprendre = ({ className = 'size-4' }: P) => (
  <Icone className={className}>
    <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
    <path d="M3 3v5h5" />
  </Icone>
)

export const IconeValider = ({ className = 'size-4' }: P) => (
  <Icone className={className}>
    <path d="M20 6 9 17l-5-5" />
  </Icone>
)

// ---------- Navigation et barre du haut ----------

export const IconeAccueil = ({ className }: P) => (
  <Icone className={className}>
    <rect x="3" y="3" width="7" height="9" rx="1.5" />
    <rect x="14" y="3" width="7" height="5" rx="1.5" />
    <rect x="14" y="12" width="7" height="9" rx="1.5" />
    <rect x="3" y="16" width="7" height="5" rx="1.5" />
  </Icone>
)

export const IconeDocument = ({ className }: P) => (
  <Icone className={className}>
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
    <path d="M14 2v6h6" />
    <path d="M8 13h8" />
    <path d="M8 17h5" />
  </Icone>
)

export const IconeCrayon = ({ className }: P) => (
  <Icone className={className}>
    <path d="M12 20h9" />
    <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
  </Icone>
)

export const IconeLivre = ({ className }: P) => (
  <Icone className={className}>
    <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20" />
  </Icone>
)

export const IconeCloche = ({ className }: P) => (
  <Icone className={className}>
    <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
    <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
  </Icone>
)

export const IconeActivite = ({ className }: P) => (
  <Icone className={className}>
    <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
  </Icone>
)

export const IconeEtincelles = ({ className }: P) => (
  <Icone className={className}>
    <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" />
    <path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z" />
  </Icone>
)

export const IconePlus = ({ className = 'size-4' }: P) => (
  <Icone className={className}>
    <path d="M12 5v14" />
    <path d="M5 12h14" />
  </Icone>
)

export const IconeMenu = ({ className }: P) => (
  <Icone className={className}>
    <path d="M4 6h16" />
    <path d="M4 12h16" />
    <path d="M4 18h16" />
  </Icone>
)

export const IconeBouclier = ({ className }: P) => (
  <Icone className={className}>
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    <path d="m9 12 2 2 4-4" />
  </Icone>
)

export const IconeGraphique = ({ className }: P) => (
  <Icone className={className}>
    <path d="M3 3v18h18" />
    <path d="M7 15v2" />
    <path d="M11 11v6" />
    <path d="M15 7v10" />
    <path d="M19 12v5" />
  </Icone>
)
