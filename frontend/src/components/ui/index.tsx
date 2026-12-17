import type { ButtonHTMLAttributes, ReactNode } from 'react'

// Composants de base, aux couleurs de la charte (index.css).

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: 'principal' | 'secondaire' | 'danger'
  chargement?: boolean
}

const styles = {
  principal: 'bg-brand text-ink hover:brightness-95', // texte sombre sur orange : contraste 5,8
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
      className={`inline-flex items-center justify-center gap-2 rounded-sm px-4 py-2 text-sm font-bold transition disabled:cursor-not-allowed disabled:opacity-50 ${styles[variante]} ${className}`}
      {...props}
    >
      {chargement && <Spinner />}
      {children}
    </button>
  )
}

/** Titre de page : grand titre, sous-titre, trait orange. */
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
        <h1 className="text-3xl font-extrabold tracking-tight">{titre}</h1>
        {children && <p className="mt-1 text-muted">{children}</p>}
        <span aria-hidden="true" className="mt-3 block h-1 w-12 bg-brand" />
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
    <section id={id} className={`rounded-md border border-line bg-white p-5 ${className}`}>
      {(titre || action) && (
        <header className="mb-4 flex items-center justify-between gap-3 border-b border-line pb-3">
          {titre && (
            <h2 className="flex items-center gap-2 text-sm font-bold tracking-[0.08em] uppercase">
              <span aria-hidden="true" className="size-2 shrink-0 bg-brand" />
              {titre}
            </h2>
          )}
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

const tons = {
  neutre: 'border-line bg-surface text-muted',
  marque: 'border-brand bg-white text-brand-strong',
  succes: 'border-success/30 bg-success/10 text-success',
  attention: 'border-warning/30 bg-warning/10 text-warning',
  danger: 'border-danger/30 bg-danger/10 text-danger',
}

export type Ton = keyof typeof tons

export function Badge({ ton = 'neutre', children }: { ton?: Ton; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center rounded-xs border px-1.5 py-0.5 font-mono text-[11px] font-bold tracking-wide whitespace-nowrap uppercase ${tons[ton]}`}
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
    <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 p-4 text-danger">
      {message}
    </p>
  )
}

export function Vide({ texte }: { texte: string }) {
  return <p className="py-6 text-center text-muted">{texte}</p>
}
