import { Logo } from '@/components/domain/Logo'

// Page provisoire : affiche la charte pour la vérifier à l'œil.
// Elle sera remplacée par le layout et les routes dans l'issue #8.
const couleurs = [
  { nom: 'brand', classe: 'bg-brand', usage: 'boutons, filets, icônes' },
  { nom: 'brand-strong', classe: 'bg-brand-strong', usage: 'texte orange sur blanc' },
  { nom: 'brand-soft', classe: 'bg-brand-soft', usage: 'fonds de sections' },
  { nom: 'ink', classe: 'bg-ink', usage: 'texte principal' },
  { nom: 'muted', classe: 'bg-muted', usage: 'texte secondaire' },
  { nom: 'line', classe: 'bg-line', usage: 'bordures' },
  { nom: 'surface', classe: 'bg-surface', usage: 'fonds d’encarts' },
  { nom: 'success', classe: 'bg-success', usage: 'signé, validé' },
  { nom: 'warning', classe: 'bg-warning', usage: 'à surveiller' },
  { nom: 'danger', classe: 'bg-danger', usage: 'erreur, alerte' },
]

function App() {
  return (
    <main className="mx-auto max-w-4xl border-t-4 border-brand p-8">
      <Logo className="text-lg" />

      <h1 className="mt-8 text-3xl font-bold">Copilote de Bruno</h1>
      <p className="mt-2 text-muted">Charte graphique : couleurs, police DM Sans, contrastes.</p>

      <div className="mt-6 flex flex-wrap gap-3">
        <button type="button" className="rounded-sm bg-brand px-4 py-2 font-bold text-ink">
          Générer le pré-devis
        </button>
        <button
          type="button"
          className="rounded-sm border border-line px-4 py-2 font-bold text-ink hover:bg-surface"
        >
          Annuler
        </button>
        <span className="self-center rounded-xs border border-brand px-2 py-0.5 text-xs font-bold tracking-wide text-brand-strong">
          RGE-BAIE-02
        </span>
      </div>

      <ul className="mt-8 grid grid-cols-2 gap-3 sm:grid-cols-5">
        {couleurs.map((c) => (
          <li key={c.nom} className="text-sm">
            <div className={`h-12 rounded-sm border border-line ${c.classe}`} />
            <p className="mt-1 font-bold">{c.nom}</p>
            <p className="text-muted">{c.usage}</p>
          </li>
        ))}
      </ul>
    </main>
  )
}

export default App
