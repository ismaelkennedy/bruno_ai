import { type FormEvent, useState } from 'react'
import { questionsSuggerees } from '@/api/mocks/referentiel'
import { poserQuestion } from '@/api/services'
import { Badge, Button, Card, Spinner } from '@/components/ui'
import { useTitre } from '@/hooks/useTitre'
import type { ReponseReferentiel } from '@/types/api'

type Echange = { question: string; reponse: ReponseReferentiel | null; erreur?: string }

export function ReferentielPage() {
  useTitre('Référentiel')
  const [question, setQuestion] = useState('')
  const [echanges, setEchanges] = useState<Echange[]>([])
  const enCours = echanges.at(-1)?.reponse === null && !echanges.at(-1)?.erreur

  async function envoyer(q: string) {
    const texte = q.trim()
    if (!texte || enCours) return
    setQuestion('')
    setEchanges((e) => [...e, { question: texte, reponse: null }])
    try {
      const reponse = await poserQuestion(texte)
      setEchanges((e) => e.map((x, i) => (i === e.length - 1 ? { ...x, reponse } : x)))
    } catch (err) {
      const erreur = err instanceof Error ? err.message : 'Erreur inconnue'
      setEchanges((e) => e.map((x, i) => (i === e.length - 1 ? { ...x, erreur } : x)))
    }
  }

  function soumettre(ev: FormEvent) {
    ev.preventDefault()
    void envoyer(question)
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Question au référentiel</h1>
        <p className="text-muted">
          TVA, règles RGE, majorations, accords fournisseurs : chaque réponse cite sa source.
        </p>
      </div>

      <Card>
        {echanges.length === 0 && (
          <div>
            <p className="mb-2 text-sm text-muted">Questions fréquentes :</p>
            <div className="flex flex-wrap gap-2">
              {questionsSuggerees.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void envoyer(q)}
                  className="rounded-sm border border-line px-3 py-1.5 text-left text-sm hover:bg-brand-soft"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        <ol className="space-y-4" aria-live="polite">
          {echanges.map((e, i) => (
            <li key={i} className="space-y-2">
              <p className="ml-auto w-fit max-w-[85%] rounded-md bg-ink px-3 py-2 text-sm text-white">
                {e.question}
              </p>
              <div className="max-w-[85%] rounded-md border border-line bg-surface px-3 py-2 text-sm">
                {e.erreur ? (
                  <p className="text-danger">{e.erreur}</p>
                ) : e.reponse === null ? (
                  <p className="flex items-center gap-2 text-muted">
                    <Spinner /> Recherche dans le référentiel…
                  </p>
                ) : (
                  <>
                    <p>{e.reponse.reponse}</p>
                    {e.reponse.sources.length > 0 && (
                      <ul className="mt-2 space-y-1 border-t border-line pt-2">
                        {e.reponse.sources.map((s) => (
                          <li key={s.code} className="flex flex-wrap items-center gap-2 text-xs">
                            <Badge ton="marque">Source : {s.code}</Badge>
                            <span className="text-muted">{s.extrait}</span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
              </div>
            </li>
          ))}
        </ol>

        <form onSubmit={soumettre} className="mt-4 flex gap-2 border-t border-line pt-4">
          <label htmlFor="question" className="sr-only">
            Votre question
          </label>
          <input
            id="question"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ex. : Quelle TVA pour la baie alu des Gaudin ?"
            className="flex-1 rounded-sm border border-line px-3 py-2 text-sm"
          />
          <Button type="submit" disabled={!question.trim() || enCours}>
            Demander
          </Button>
        </form>
      </Card>
    </div>
  )
}
