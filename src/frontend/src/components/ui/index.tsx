import type { ButtonHTMLAttributes, ReactNode } from 'react'

// Composants de base, aux couleurs de la charte (index.css).

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: 'principal' | 'secondaire' | 'danger'
  chargement?: boolean
}

const styles = {
  // texte sombre sur orange : contraste 5,8 ; léger dégradé et ombre colorée, comme la maquette
  principal:
    'bg-linear-to-b from-[#ff9a3d] to-brand text-ink shadow-[0_4px_12px_rgb(242_124_0/0.3)] hover:brightness-105',
  secondaire: 'border border-line bg-white text-ink hover:bg-surface',
  danger: 'border border-danger/30 bg-white text-danger hover:bg-danger/5',
}

export function Button({
  variante = 'principal',
  chargement = false,
  className = '',
  children,
  disabled,
  ...props
}: ButtonProps) {
  return (
    <button
      type="button"
      disabled={disabled || chargement}
      className={`inline-flex items-center justify-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${styles[variante]} ${className}`}
      {...props}
    >
      {chargement && <Spinner />}
      {children}
    </button>
  )
}

/** Titre de page : titre, sous-titre et actions à droite. */
export function TitrePage({
  titre,
  children,
  action,
}: {
  titre: ReactNode
  children?: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{titre}</h1>
        {children && <p className="mt-1 text-muted">{children}</p>}
      </div>
      {action}
    </div>
  )
}

export function Card({
  id,
  titre,
  action,
  children,
  className = '',
}: {
  id?: string
  titre?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section
      id={id}
      className={`rounded-xl border border-line/60 bg-white p-5 shadow-carte ${className}`}
    >
      {(titre || action) && (
        <header className="mb-4 flex items-center justify-between gap-3">
          {titre && <h2 className="flex items-center gap-2 font-semibold">{titre}</h2>}
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

const tons = {
  neutre: 'border-transparent bg-surface text-muted',
  marque: 'border-brand/40 bg-brand-soft text-brand-strong',
  succes: 'border-success/30 bg-success/10 text-success',
  attention: 'border-warning/30 bg-warning/10 text-warning',
  danger: 'border-danger/30 bg-danger/10 text-danger',
}

export type Ton = keyof typeof tons

export function Badge({ ton = 'neutre', children }: { ton?: Ton; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold whitespace-nowrap ${tons[ton]}`}
    >
      {children}
    </span>
  )
}

export function Spinner() {
  return (
    <span
      aria-hidden="true"
      className="inline-block size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
    />
  )
}

export function Chargement({ texte = 'Chargement…' }: { texte?: string }) {
  return (
    <p role="status" className="flex items-center gap-2 py-10 text-muted">
      <Spinner /> {texte}
    </p>
  )
}

export function Erreur({ message }: { message: string }) {
  return (
    <p role="alert" className="rounded-xl border border-danger/30 bg-danger/5 p-4 text-danger">
      {message}
    </p>
  )
}

export function Vide({ texte }: { texte: string }) {
  return <p className="py-6 text-center text-muted">{texte}</p>
}
