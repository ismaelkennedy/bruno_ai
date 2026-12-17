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
