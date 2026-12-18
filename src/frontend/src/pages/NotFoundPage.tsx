import { Link } from 'react-router'
import { useTitre } from '@/hooks/useTitre'

export function NotFoundPage() {
  useTitre('Page introuvable')
  return (
    <div className="py-16 text-center">
      <h1 className="mt-1 text-3xl font-extrabold tracking-tight">Cette page n’existe pas</h1>
      <Link to="/" className="mt-4 inline-block font-bold text-brand-strong underline">
        Revenir au tableau de bord
      </Link>
    </div>
  )
}
