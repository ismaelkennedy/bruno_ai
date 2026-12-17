import { useState } from 'react'
import { notesExemples } from '@/api/mocks/preDevis'
import { deciderPreDevis, genererPreDevis } from '@/api/services'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { Badge, Button, Card, Erreur, Vide } from '@/components/ui'
import { useTitre } from '@/hooks/useTitre'
import { euros, tauxTva } from '@/lib/format'
import { calculerTotaux, totalLigne } from '@/lib/totaux'
import type { LignePreDevis, PreDevis, TauxTva } from '@/types/api'

const TAUX: TauxTva[] = [5.5, 10, 20]

/** Saisie de la note de chantier. */
function Saisie({ onResultat }: { onResultat: (p: PreDevis) => void }) {
  const [note, setNote] = useState('')
  const [chargement, setChargement] = useState(false)
  const [erreur, setErreur] = useState<string | null>(null)

  async function generer() {
    setChargement(true)
    setErreur(null)
    try {
      onResultat(await genererPreDevis(note))
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'Erreur inconnue')
    } finally {
      setChargement(false)
    }
  }

  return (
    <Card titre="Note de chantier">
      <p className="mb-2 text-sm text-muted">
        Collez votre note telle quelle : abréviations et mémos vocaux sont acceptés.
      </p>
      <div className="mb-3 flex flex-wrap gap-2">
        <span className="self-center text-xs text-muted">Exemples :</span>
        {notesExemples.map((e) => (
          <button
            key={e.titre}
            type="button"
            onClick={() => setNote(e.note)}
            className="rounded-sm border border-line px-2 py-1 text-xs font-bold hover:bg-brand-soft"
          >
            {e.titre}
          </button>
        ))}
      </div>
      <label htmlFor="note" className="sr-only">
        Note de chantier
      </label>
      <textarea
        id="note"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        rows={6}
        placeholder="Ex. : Chantier Gaudin, maison de 1978, baie coulissante alu 240…"
        className="w-full rounded-sm border border-line p-3 text-sm focus:border-brand"
      />
      {erreur && <Erreur message={erreur} />}
      <div className="mt-3 flex items-center gap-3">
        <Button onClick={generer} disabled={!note.trim()} chargement={chargement}>
          {chargement ? 'Analyse de la note…' : 'Générer le pré-devis'}
        </Button>
        {chargement && (
          <span className="text-sm text-muted">Lecture, recherche des produits, règles TVA…</span>
        )}
      </div>
    </Card>
  )
}

/** Une ligne modifiable du pré-devis. */
function Ligne({
  l,
  lecture,
  onChange,
  onSupprimer,
}: {
  l: LignePreDevis
  lecture: boolean
  onChange: (l: LignePreDevis) => void
  onSupprimer: () => void
}) {
  const majorations = l.regles_candidates.filter((r) => r.type_regle === 'majoration')

  function choisirTva(valeur: string) {
    if (valeur === '') return onChange({ ...l, tva: null, source_tva: null })
    const taux = Number(valeur) as TauxTva
    const regle = l.regles_candidates.find((r) => r.type_regle === 'tva' && r.taux_tva === taux)
    onChange({ ...l, tva: taux, source_tva: regle?.code ?? 'choix de Bruno' })
  }

  const champ =
    'w-full rounded-sm border border-line px-2 py-1 text-right disabled:border-transparent disabled:bg-transparent'

  return (
    <tr className="border-t border-line align-top">
      <td className="py-3 pr-3">
        <p className="font-bold">{l.designation}</p>
        <p className="text-xs text-muted">
          {l.ref} · prix : {l.source_prix}
        </p>
        <div className="mt-1 flex flex-wrap gap-1">
          {l.source_tva && <Badge ton="marque">{l.source_tva}</Badge>}
          {majorations.map((m) => (
            <Badge key={m.code} ton="attention">
              {m.code} +{m.majoration_pose_pct} % pose ?
            </Badge>
          ))}
          {(l.prix_a_verifier || l.prix_approximatif) && (
            <Badge ton="attention">prix à vérifier</Badge>
          )}
        </div>
      </td>
      <td className="w-20 py-3 pr-2">
        <input
          type="number"
          min={1}
          aria-label={`Quantité ${l.designation}`}
          value={l.quantite}
          disabled={lecture}
          onChange={(e) => onChange({ ...l, quantite: Math.max(1, Number(e.target.value)) })}
          className={champ}
        />
      </td>
      <td className="w-28 py-3 pr-2">
        <input
          type="number"
          min={0}
          step="0.01"
          aria-label={`Prix unitaire HT ${l.designation}`}
          value={l.prix_unitaire_ht}
          disabled={lecture}
          onChange={(e) =>
            onChange({ ...l, prix_unitaire_ht: Math.max(0, Number(e.target.value)) })
          }
          className={champ}
        />
      </td>
      <td className="w-32 py-3 pr-2">
        <select
          aria-label={`TVA ${l.designation}`}
          value={l.tva ?? ''}
          disabled={lecture}
          onChange={(e) => choisirTva(e.target.value)}
          className={`w-full rounded-sm border px-2 py-1 disabled:border-transparent disabled:bg-transparent ${
            l.tva === null ? 'border-warning bg-warning/10 text-warning' : 'border-line'
          }`}
        >
          <option value="">à confirmer</option>
          {TAUX.map((t) => (
            <option key={t} value={t}>
              {tauxTva(t)}
            </option>
          ))}
        </select>
      </td>
      <td className="w-28 py-3 text-right font-bold whitespace-nowrap">{euros(totalLigne(l))}</td>
      <td className="w-10 py-3 pl-2 text-right">
        {!lecture && (
          <button
            type="button"
            onClick={onSupprimer}
            aria-label={`Supprimer ${l.designation}`}
            className="rounded-sm px-2 text-muted hover:bg-danger/10 hover:text-danger"
          >
            ✕
          </button>
        )}
      </td>
    </tr>
  )
}

/** La fiche chiffrée, que Bruno corrige puis valide. */
function Fiche({ initial, onNouveau }: { initial: PreDevis; onNouveau: () => void }) {
  const [pd, setPd] = useState(initial)
  const [decision, setDecision] = useState<'valider' | 'rejeter' | null>(null)
  const lecture = pd.statut !== 'brouillon'
  const totaux = calculerTotaux(pd.lignes)
  const tauxReduit = totaux.parTaux.some((t) => t.taux < 20)

  const majLigne = (i: number, l: LignePreDevis) =>
    setPd({ ...pd, lignes: pd.lignes.map((x, j) => (j === i ? l : x)) })

  async function decider(d: 'valider' | 'rejeter') {
    if (d === 'valider' && !window.confirm(`Valider ce devis de ${euros(totaux.ttc)} TTC ?`)) return
    setDecision(d)
    const res = await deciderPreDevis(pd.id, d, pd.lignes)
    setPd({ ...pd, statut: res.statut })
    setDecision(null)
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">
            Pré-devis {pd.client ?? 'sans client'} <span className="text-muted">· {pd.id}</span>
          </h2>
          <p className="text-sm text-muted">
            Logement :{' '}
            {pd.age_batiment_annees === null ? 'âge inconnu' : `${pd.age_batiment_annees} ans`} ·
            usage : {pd.usage}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <StatutBadge statut={pd.statut} />
          <Button variante="secondaire" onClick={onNouveau}>
            Nouvelle note
          </Button>
        </div>
      </div>

      {pd.questions.length > 0 && !lecture && (
        <section className="rounded-md border border-warning/40 bg-warning/5 p-4">
          <h3 className="font-bold text-warning">À vérifier avant de valider</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {pd.questions.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </section>
      )}

      <Card>
        {pd.lignes.length === 0 ? (
          <Vide texte="Aucune ligne : complétez la note ou répondez aux questions ci-dessus." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-sm">
              <thead>
                <tr className="text-left text-xs text-muted uppercase">
                  <th className="pb-2 font-bold">Ouvrage et sources</th>
                  <th className="pb-2 text-right font-bold">Qté</th>
                  <th className="pb-2 text-right font-bold">PU HT</th>
                  <th className="pb-2 font-bold">TVA</th>
                  <th className="pb-2 text-right font-bold">Total HT</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {pd.lignes.map((l, i) => (
                  <Ligne
                    key={`${l.ref}-${i}`}
                    l={l}
                    lecture={lecture}
                    onChange={(nl) => majLigne(i, nl)}
                    onSupprimer={() =>
                      setPd({ ...pd, lignes: pd.lignes.filter((_, j) => j !== i) })
                    }
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="space-y-2 text-sm text-muted">
          <p>Chaque prix vient des tarifs de Bruno, chaque TVA d’une règle du référentiel.</p>
          {tauxReduit && (
            <p className="rounded-sm border border-brand bg-brand-soft p-3 text-ink">
              Taux réduit appliqué : <strong>attestation TVA à faire signer</strong> par le client.
            </p>
          )}
        </div>

        <Card>
          <dl className="space-y-1 text-sm">
            <div className="flex justify-between">
              <dt>Total HT</dt>
              <dd className="font-bold">{euros(totaux.ht)}</dd>
            </div>
            {totaux.parTaux.map((t) => (
              <div key={t.taux} className="flex justify-between text-muted">
                <dt>
                  TVA {tauxTva(t.taux)} sur {euros(t.base_ht)}
                </dt>
                <dd>{euros(t.tva)}</dd>
              </div>
            ))}
            <div className="mt-2 flex justify-between border-t border-line pt-2 text-lg font-bold">
              <dt>Total TTC</dt>
              <dd>{euros(totaux.ttc)}</dd>
            </div>
          </dl>
          {totaux.tvaAConfirmer > 0 && !lecture && (
            <p className="mt-3 text-sm text-warning">
              {totaux.tvaAConfirmer} ligne(s) sans TVA : choisissez le taux pour pouvoir valider.
            </p>
          )}
          {!lecture ? (
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <Button
                variante="danger"
                onClick={() => decider('rejeter')}
                chargement={decision === 'rejeter'}
              >
                Rejeter
              </Button>
              <Button
                onClick={() => decider('valider')}
                chargement={decision === 'valider'}
                disabled={totaux.tvaAConfirmer > 0 || pd.lignes.length === 0}
              >
                Valider le devis
              </Button>
            </div>
          ) : (
            <p
              className={`mt-4 rounded-sm p-3 text-sm font-bold ${
                pd.statut === 'validé' ? 'bg-success/10 text-success' : 'bg-danger/10 text-danger'
              }`}
            >
              {pd.statut === 'validé'
                ? 'Devis validé par Bruno et enregistré. Rien n’a été envoyé au client.'
                : 'Pré-devis rejeté. Rien n’a été envoyé au client.'}
            </p>
          )}
        </Card>
      </div>
    </div>
  )
}

export function PreDevisPage() {
  useTitre('Pré-devis')
  const [preDevis, setPreDevis] = useState<PreDevis | null>(null)

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-bold">Pré-devis</h1>
        <p className="text-muted">
          Collez la note de chantier : le copilote propose un devis chiffré et sourcé. Vous
          corrigez, puis vous validez.
        </p>
      </div>
      {preDevis ? (
        <Fiche key={preDevis.id} initial={preDevis} onNouveau={() => setPreDevis(null)} />
      ) : (
        <Saisie onResultat={setPreDevis} />
      )}
    </div>
  )
}
