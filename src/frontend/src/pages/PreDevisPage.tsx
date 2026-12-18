import { useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { USE_MOCKS } from '@/api/client'
import { notesExemples } from '@/api/mocks/preDevis'
import {
  deciderPreDevis,
  enregistrerBrouillon,
  genererPreDevis,
  getPreDevisDetail,
  getPreDevisList,
} from '@/api/services'
import { Tampon } from '@/components/domain/Tampon'
import { ZoneNote } from '@/components/domain/ZoneNote'
import { Badge, Button, Card, Chargement, Erreur, TitrePage, Vide } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { euros, tauxTva } from '@/lib/format'
import { arrondi, calculerTotaux, totalLigneAvecPose } from '@/lib/totaux'
import type { EtapePreDevis, LignePreDevis, PreDevis, TauxTva } from '@/types/api'

const TAUX: TauxTva[] = [5.5, 10, 20]
const ETAPES_PREDEVIS: { cle: EtapePreDevis; libelle: string }[] = [
  { cle: 'tarifs', libelle: 'Lecture des tarifs personnels' },
  { cle: 'lecture_note', libelle: 'Repérage des informations dans la note' },
  { cle: 'modele', libelle: 'Analyse et choix des produits par le modèle d’IA' },
  { cle: 'referentiel', libelle: 'Recherche des références et règles dans Neo4j' },
  { cle: 'pose', libelle: 'Calcul de la pose et des majorations' },
  { cle: 'tva', libelle: 'Application des règles de TVA et calcul des totaux' },
  { cle: 'enregistrement', libelle: 'Enregistrement du brouillon' },
]

/** Saisie de la note de chantier (aussi utilisée sur l'accueil « Ma journée »). */
export function Saisie({ onResultat }: { onResultat: (p: PreDevis) => void }) {
  const [note, setNote] = useState('')
  const [chargement, setChargement] = useState(false)
  const [etapeCourante, setEtapeCourante] = useState<EtapePreDevis | null>(null)
  const [erreur, setErreur] = useState<string | null>(null)
  const indexEtapeCourante = ETAPES_PREDEVIS.findIndex(
    (etape) => etape.cle === etapeCourante,
  )

  async function generer() {
    setChargement(true)
    setEtapeCourante(null)
    setErreur(null)
    try {
      onResultat(await genererPreDevis(note, setEtapeCourante))
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'Erreur inconnue')
    } finally {
      setChargement(false)
    }
  }

  return (
    <Card titre="Note de chantier">
      <p className="mb-2 text-sm text-muted">
        Telle quelle, abréviations comprises. Ou partez d’un exemple :
      </p>
      <div className="mb-3 flex flex-wrap gap-2">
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
      <ZoneNote note={note} onNote={setNote} onGenerer={generer} chargement={chargement} />
      {chargement && (
        <div
          role="status"
          aria-live="polite"
          className="mt-4 rounded-md border border-line bg-surface p-4"
        >
          {etapeCourante ? (
            <>
              <p className="text-sm font-bold">
                Étape en cours :{' '}
                {ETAPES_PREDEVIS.find((etape) => etape.cle === etapeCourante)?.libelle}
              </p>
              <ol className="mt-3 space-y-2 text-sm">
                {ETAPES_PREDEVIS.map((etape, index) => {
                  const terminee = index < indexEtapeCourante
                  const active = index === indexEtapeCourante
                  return (
                    <li
                      key={etape.cle}
                      aria-current={active ? 'step' : undefined}
                      className={
                        terminee
                          ? 'text-success'
                          : active
                            ? 'font-bold text-ink'
                            : 'text-muted'
                      }
                    >
                      <span aria-hidden="true" className="mr-2">
                        {terminee ? '✓' : active ? '●' : '○'}
                      </span>
                      {etape.libelle}
                    </li>
                  )
                })}
              </ol>
              <p className="mt-3 text-xs text-muted">
                L’analyse par le modèle peut prendre le plus de temps. L’écran indique l’étape,
                sans afficher de pourcentage estimé.
              </p>
            </>
          ) : (
            <p className="text-sm text-muted">
              {USE_MOCKS
                ? 'Préparation du résultat de démonstration…'
                : 'Connexion au service de pré-devis…'}
            </p>
          )}
        </div>
      )}
      {erreur && (
        <div className="mt-3">
          <Erreur message={erreur} />
        </div>
      )}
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
        <p className={`text-xs ${l.pose_ht === null ? 'text-warning' : 'text-muted'}`}>
          {l.pose_ht === null
            ? 'Pose non chiffrée (hors total)'
            : `Pose estimée : ${euros(l.pose_ht)} HT`}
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
          onChange={(e) => {
            const quantite = Math.max(1, Number(e.target.value))
            const pose_ht =
              l.pose_ht === null ? null : arrondi((l.pose_ht * quantite) / l.quantite)
            onChange({ ...l, quantite, pose_ht })
          }}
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
      <td className="w-28 py-3 text-right font-bold whitespace-nowrap">
        {euros(totalLigneAvecPose(l))}
      </td>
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

function LigneManuelle({ onAjouter }: { onAjouter: (ligne: LignePreDevis) => void }) {
  const [ouverte, setOuverte] = useState(false)
  const [designation, setDesignation] = useState('')
  const [quantite, setQuantite] = useState(1)
  const [prix, setPrix] = useState(0)
  const [tva, setTva] = useState<TauxTva | null>(20)

  function ajouter() {
    const nom = designation.trim()
    if (!nom) return
    const qte = Math.max(1, quantite)
    const pu = Math.max(0, prix)
    onAjouter({
      ref: `MANUEL-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      designation: nom,
      quantite: qte,
      prix_unitaire_ht: pu,
      total_ht: qte * pu,
      pose_ht: null,
      source_prix: 'saisie Bruno',
      prix_approximatif: false,
      prix_a_verifier: true,
      ref_referentiel: null,
      lien_referentiel: null,
      regles_candidates: [],
      tva,
      source_tva: tva === null ? null : 'choix de Bruno',
    })
    setDesignation('')
    setQuantite(1)
    setPrix(0)
    setTva(20)
    setOuverte(false)
  }

  if (!ouverte) {
    return (
      <Button variante="secondaire" onClick={() => setOuverte(true)}>
        + Ajouter une ligne
      </Button>
    )
  }

  return (
    <div className="flex flex-wrap items-end gap-2">
      <label className="text-xs text-muted">
        Ouvrage
        <input
          value={designation}
          onChange={(e) => setDesignation(e.target.value)}
          className="mt-1 block w-56 rounded-sm border border-line px-2 py-1 text-sm"
        />
      </label>
      <label className="text-xs text-muted">
        Qté
        <input
          type="number"
          min={1}
          value={quantite}
          onChange={(e) => setQuantite(Math.max(1, Number(e.target.value)))}
          className="mt-1 block w-16 rounded-sm border border-line px-2 py-1 text-sm"
        />
      </label>
      <label className="text-xs text-muted">
        PU HT
        <input
          type="number"
          min={0}
          step="0.01"
          value={prix}
          onChange={(e) => setPrix(Math.max(0, Number(e.target.value)))}
          className="mt-1 block w-24 rounded-sm border border-line px-2 py-1 text-sm"
        />
      </label>
      <label className="text-xs text-muted">
        TVA
        <select
          value={tva ?? ''}
          onChange={(e) =>
            setTva(e.target.value === '' ? null : (Number(e.target.value) as TauxTva))
          }
          className="mt-1 block rounded-sm border border-line px-2 py-1 text-sm"
        >
          <option value="">à confirmer</option>
          {TAUX.map((t) => (
            <option key={t} value={t}>
              {tauxTva(t)}
            </option>
          ))}
        </select>
      </label>
      <Button onClick={ajouter} disabled={!designation.trim()}>
        Ajouter
      </Button>
      <Button variante="secondaire" onClick={() => setOuverte(false)}>
        Annuler
      </Button>
    </div>
  )
}

/** La fiche chiffrée, que Bruno corrige puis valide. */
function Fiche({
  initial,
  onNouveau,
  onRecalculer,
}: {
  initial: PreDevis
  onNouveau: () => void
  onRecalculer: (note: string) => Promise<void>
}) {
  const [pd, setPd] = useState(initial)
  const [decision, setDecision] = useState<'valider' | 'rejeter' | null>(null)
  const [sauvegarde, setSauvegarde] = useState(false)
  const [erreurDecision, setErreurDecision] = useState<string | null>(null)
  const [modifie, setModifie] = useState(false)
  const [enregistre, setEnregistre] = useState(false)
  const [editionNote, setEditionNote] = useState(false)
  const [note, setNote] = useState(initial.note ?? '')
  const [recalcul, setRecalcul] = useState(false)
  const lecture = pd.statut !== 'brouillon'
  const totaux = calculerTotaux(pd.lignes)
  const tauxReduit = totaux.parTaux.some((t) => t.taux < 20)

  const majLigne = (i: number, l: LignePreDevis) => {
    setModifie(true)
    setEnregistre(false)
    setPd({ ...pd, lignes: pd.lignes.map((x, j) => (j === i ? l : x)) })
  }

  function nouvelleNote() {
    if (modifie && !window.confirm('Les corrections non enregistrées seront perdues. Continuer ?')) {
      return
    }
    onNouveau()
  }

  async function decider(d: 'valider' | 'rejeter') {
    const totalTtc = totaux.ttc === null ? 'TTC à confirmer' : `${euros(totaux.ttc)} TTC`
    if (d === 'valider' && !window.confirm(`Valider ce devis de ${totalTtc} ?`)) return
    setDecision(d)
    setErreurDecision(null)
    try {
      const res = await deciderPreDevis(pd.id, d, pd.lignes)
      setPd({ ...pd, statut: res.statut })
    } catch (e) {
      setErreurDecision(e instanceof Error ? e.message : 'Erreur inconnue')
    } finally {
      setDecision(null)
    }
  }

  async function sauvegarder() {
    setSauvegarde(true)
    setErreurDecision(null)
    try {
      setPd(await enregistrerBrouillon(pd))
      setModifie(false)
      setEnregistre(true)
    } catch (e) {
      setErreurDecision(e instanceof Error ? e.message : 'Erreur inconnue')
    } finally {
      setSauvegarde(false)
    }
  }

  async function recalculer() {
    const noteCorrigee = note.trim()
    if (!noteCorrigee) return
    setRecalcul(true)
    setErreurDecision(null)
    try {
      await onRecalculer(noteCorrigee)
      setEditionNote(false)
    } catch (e) {
      setErreurDecision(e instanceof Error ? e.message : 'Erreur inconnue')
    } finally {
      setRecalcul(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs text-muted">{pd.id}</p>
          <h2 className="text-2xl font-extrabold tracking-tight">
            Pré-devis {pd.client ?? 'sans client'}
          </h2>
          <p className="text-sm text-muted">
            Logement :{' '}
            {pd.age_batiment_annees === null ? 'âge inconnu' : `${pd.age_batiment_annees} ans`} ·
            usage : {pd.usage}
          </p>
        </div>
        <div className="flex items-center gap-6">
          <Tampon statut={pd.statut} />
          <Button variante="secondaire" onClick={() => setEditionNote(true)}>
            Modifier la note
          </Button>
          <Button variante="secondaire" onClick={nouvelleNote}>
            Nouvelle note
          </Button>
        </div>

      </div>

      {editionNote && (
        <Card titre="Compléter ou corriger la note">
          <p className="mb-3 text-sm text-muted">
            Corrigez le texte de la transcription puis recalculez. Cette action crée un nouveau
            brouillon ; l’ancien reste disponible.
          </p>
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            rows={6}
            className="block w-full rounded-md border border-line px-3 py-2 text-sm"
          />
          <div className="mt-3 flex flex-wrap justify-end gap-2">
            <Button variante="secondaire" onClick={() => setEditionNote(false)}>
              Annuler
            </Button>
            <Button onClick={recalculer} chargement={recalcul} disabled={!note.trim()}>
              Recalculer le devis
            </Button>
          </div>
        </Card>
      )}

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

      <Card
        titre="Lignes du devis"
        action={
          !lecture ? (
            <LigneManuelle
              onAjouter={(ligne) => {
                setModifie(true)
                setEnregistre(false)
                setPd({ ...pd, lignes: [...pd.lignes, ligne] })
              }}
            />
          ) : undefined
        }
      >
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
                    onSupprimer={() => {
                      setModifie(true)
                      setEnregistre(false)
                      setPd({ ...pd, lignes: pd.lignes.filter((_, j) => j !== i) })
                    }}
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

        <Card titre="Totaux">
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
              <dd>{totaux.ttc === null ? 'À confirmer' : euros(totaux.ttc)}</dd>
            </div>
          </dl>
          {totaux.tvaAConfirmer > 0 && !lecture && (
            <p className="mt-3 text-sm text-warning">
              {totaux.tvaAConfirmer} ligne(s) sans TVA : choisissez le taux pour pouvoir valider.
            </p>
          )}
          {totaux.poseAConfirmer > 0 && (
            <p className="mt-3 text-sm text-warning">
              Pose non chiffrée sur {totaux.poseAConfirmer} ligne(s) : le total HT est partiel et
              le TTC reste à confirmer.
            </p>
          )}
          {!lecture ? (
            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <Button
                variante="secondaire"
                onClick={sauvegarder}
                chargement={sauvegarde}
                disabled={pd.lignes.length === 0 || decision !== null || !modifie}
              >
                Enregistrer le brouillon
              </Button>
              <Button
                variante="danger"
                onClick={() => decider('rejeter')}
                chargement={decision === 'rejeter'}
                disabled={sauvegarde}
              >
                Rejeter
              </Button>
              <Button
                onClick={() => decider('valider')}
                chargement={decision === 'valider'}
                disabled={totaux.tvaAConfirmer > 0 || pd.lignes.length === 0 || sauvegarde}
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
          {erreurDecision && (
            <div className="mt-3">
              <Erreur message={erreurDecision} />
            </div>
          )}
          {enregistre && (
            <p role="status" className="mt-3 text-sm text-success">
              Corrections enregistrées dans le brouillon.
            </p>
          )}
        </Card>
      </div>
    </div>
  )
}

function ListePreDevis() {
  const etat = useApi(getPreDevisList)

  if (etat.statut === 'chargement') return <Card titre="Pré-devis enregistrés">Chargement…</Card>
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />

  return (
    <Card titre="Pré-devis enregistrés">
      {etat.donnees.length === 0 ? (
        <Vide texte="Aucun pré-devis enregistré pour le moment." />
      ) : (
        <ul className="divide-y divide-line">
          {etat.donnees.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div>
                <p className="font-bold">{item.client ?? 'Client à confirmer'}</p>
                <p className="text-sm text-muted">
                  Créé le {new Date(item.cree_le).toLocaleString('fr-FR')}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <Tampon statut={item.statut} />
                <span className="text-sm font-bold">
                  {item.total_ht === null ? 'Montant à confirmer' : `${euros(item.total_ht)} HT`}
                </span>
                <Link
                  to={`/pre-devis/${encodeURIComponent(item.id)}`}
                  className="rounded-sm border border-line px-3 py-2 text-sm font-bold hover:bg-brand-soft"
                >
                  {item.statut === 'brouillon' ? 'Reprendre' : 'Consulter'}
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function AccueilPreDevis() {
  const navigate = useNavigate()
  // En mode démo, un pré-devis généré depuis l'accueil arrive ici par l'état de navigation
  const venuDeLAccueil = (useLocation().state as { preDevis?: PreDevis } | null)?.preDevis
  const [preDevis, setPreDevis] = useState<PreDevis | null>(venuDeLAccueil ?? null)

  return (
    <div className="space-y-4">
      <TitrePage titre="Pré-devis">
        Donnez la note de chantier : le copilote propose un devis chiffré et sourcé. Vous corrigez,
        puis vous validez.
      </TitrePage>
      {preDevis ? (
        <Fiche
          key={preDevis.id}
          initial={preDevis}
          onNouveau={() => setPreDevis(null)}
          onRecalculer={async (note) => {
            setPreDevis(await genererPreDevis(note))
          }}
        />
      ) : (
        <>
          <Saisie
            onResultat={(devis) => {
              if (USE_MOCKS) setPreDevis(devis)
              else navigate(`/pre-devis/${encodeURIComponent(devis.id)}`)
            }}
          />
          <ListePreDevis />
        </>
      )}
    </div>
  )
}

function ReprisePreDevis({ id }: { id: string }) {
  const etat = useApi(() => getPreDevisDetail(id))
  const navigate = useNavigate()

  if (etat.statut === 'chargement') return <Chargement />
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />

  return (
    <Fiche
      key={etat.donnees.id}
      initial={etat.donnees}
      onNouveau={() => navigate('/pre-devis')}
      onRecalculer={async (note) => {
        const devis = await genererPreDevis(note)
        navigate(`/pre-devis/${encodeURIComponent(devis.id)}`)
      }}
    />
  )
}

export function PreDevisPage() {
  useTitre('Pré-devis')
  const { id } = useParams()
  return id ? <ReprisePreDevis key={id} id={id} /> : <AccueilPreDevis />
}
