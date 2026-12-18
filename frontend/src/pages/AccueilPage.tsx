import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { USE_MOCKS } from '@/api/client'
import { getAlertes, getDashboard, getPreDevisList } from '@/api/services'
import { Card, Chargement, Vide } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, eurosRonds, pourcent } from '@/lib/format'
import { Saisie } from '@/pages/PreDevisPage'
import type { Alertes, Dashboard, PreDevisResume } from '@/types/api'

// « Ma journée » : l'accueil de Bruno, par ordre de priorité.
// 1. À terminer en priorité : ce qui traîne d'avant aujourd'hui.
// 2. Aujourd'hui : ce qui est prévu ou arrive à échéance aujourd'hui.
// 3. Nouveau devis.  4. La semaine et les chiffres en bref.
// Pas de case « Fait » : une tâche disparaît quand les données changent
// (pré-devis validé, devis qui reçoit une réponse…).

type Tache = {
  cle: string
  titre: string
  detail: string
  lien: string
  action: string
  urgent?: boolean
}

const JOUR = 24 * 60 * 60 * 1000
const debutDuJour = () => {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  return d
}
const isoDuJour = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const depuis = (iso: string) => {
  const jours = Math.floor((debutDuJour().getTime() - new Date(iso).getTime()) / JOUR) + 1
  return jours <= 1 ? 'commencé hier' : `commencé il y a ${jours} jours`
}

/** Répartit les données en deux listes : en retard, et aujourd'hui. */
function trierLesTaches(
  brouillons: PreDevisResume[],
  alertes: Alertes | null,
  dashboard: Dashboard | null,
) {
  const retard: Tache[] = []
  const aujourdhui: Tache[] = []
  const debut = debutDuJour().getTime()
  const iso = isoDuJour()

  // Urgences d'abord : risque fiscal, équipe prévue deux fois (à venir)
  for (const t of alertes?.tva_sans_attestation ?? []) {
    retard.push({
      cle: `tva-${t.numero}`,
      titre: `Attestation TVA à récupérer · ${t.client}`,
      detail: `Devis ${t.numero} à 5,5 % · risque ${euros(t.risque_tva)}`,
      lien: '/alertes#tva',
      action: 'Voir',
      urgent: true,
    })
  }
  for (const d of alertes?.doubles_affectations ?? []) {
    if (d.date_pose < iso) continue // un conflit passé n'est plus à régler
    const liste = d.date_pose === iso ? aujourdhui : retard
    liste.push({
      cle: `double-${d.date_pose}-${d.client}`,
      titre: `${d.equipe} prévue deux fois le ${date(d.date_pose)}`,
      detail: `${d.client}, ${d.ville} · ${d.heures_prevues} h`,
      lien: '/alertes#doubles',
      action: 'Corriger',
      urgent: true,
    })
  }

  // Pré-devis commencés : d'avant aujourd'hui → en retard (le plus ancien d'abord)
  const tries = [...brouillons].sort((a, b) => a.modifie_le.localeCompare(b.modifie_le))
  for (const b of tries) {
    const enRetard = new Date(b.modifie_le).getTime() < debut
    ;(enRetard ? retard : aujourdhui).push({
      cle: `brouillon-${b.id}`,
      titre: `Pré-devis ${b.client ?? 'sans client'} à finir`,
      detail: `${enRetard ? depuis(b.modifie_le) : 'commencé aujourd’hui'}${
        b.total_ht === null ? ' · montant à chiffrer' : ` · ${euros(b.total_ht)} HT`
      }`,
      lien: `/pre-devis/${encodeURIComponent(b.id)}`,
      action: 'Reprendre',
    })
  }

  // Relances : au-delà de 14 jours → en retard ; entre 10 et 14 jours → aujourd'hui.
  // Les plus gros montants d'abord : c'est là qu'une relance rapporte le plus.
  const relances = [...(alertes?.devis_sans_reponse ?? [])].sort(
    (a, b) => b.montant_ht - a.montant_ht,
  )
  for (const d of relances) {
    ;(d.jours > 14 ? retard : aujourdhui).push({
      cle: `relance-${d.numero}`,
      titre: `Relancer ${d.client} · ${euros(d.montant_ht)} HT`,
      detail: `Devis ${d.numero} · ${d.jours} jours sans réponse`,
      lien: `/devis/${encodeURIComponent(d.numero)}`,
      action: 'Voir le devis',
    })
  }

  // Chantiers du jour, en tête de la journée
  const chantiers = (dashboard?.chantiers_semaine ?? [])
    .filter((c) => c.date_pose === iso)
    .map<Tache>((c) => ({
      cle: `chantier-${c.equipe}-${c.client}`,
      titre: `Pose chez ${c.client} · ${c.ouvrage}`,
      detail: `${c.ville} · ${c.equipe} · ${c.heures_prevues} h`,
      lien: '/',
      action: '',
    }))

  return { retard, aujourdhui: [...chantiers, ...aujourdhui] }
}

/** Un bloc de tâches, avec « Voir les autres » au-delà de 5. */
function BlocTaches({
  titre,
  taches,
  accent,
  vide,
}: {
  titre: string
  taches: Tache[]
  accent: 'danger' | 'brand'
  vide: string
}) {
  const [tout, setTout] = useState(false)
  const visibles = tout ? taches : taches.slice(0, 5)
  return (
    <section
      className={`rounded-xl border border-line/60 border-l-4 bg-white p-5 shadow-carte ${
        accent === 'danger' ? 'border-l-danger' : 'border-l-brand'
      }`}
    >
      <h2 className="flex items-center gap-2 font-semibold">
        {titre}
        <span
          className={`rounded-full px-2 text-xs font-bold ${
            accent === 'danger' ? 'bg-danger/10 text-danger' : 'bg-brand-soft text-brand-strong'
          }`}
        >
          {taches.length}
        </span>
      </h2>
      {taches.length === 0 ? (
        <Vide texte={vide} />
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {visibles.map((t) => (
            <li key={t.cle} className="flex items-center justify-between gap-3 py-2.5 text-sm">
              <span className="flex min-w-0 items-start gap-3">
                <span
                  aria-hidden="true"
                  className={`mt-1.5 size-2.5 shrink-0 rounded-full ${
                    t.urgent ? 'bg-danger' : accent === 'danger' ? 'bg-warning' : 'bg-brand'
                  }`}
                />
                <span className="min-w-0">
                  <span className="block truncate font-semibold">{t.titre}</span>
                  <span className="block truncate text-muted">{t.detail}</span>
                </span>
              </span>
              {t.action && (
                <Link
                  to={t.lien}
                  className="shrink-0 rounded-full border border-line px-3 py-1 text-xs font-semibold hover:bg-surface"
                >
                  {t.action}
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}
      {taches.length > 5 && (
        <button
          type="button"
          onClick={() => setTout((v) => !v)}
          className="mt-2 text-sm font-semibold text-brand-strong"
        >
          {tout ? 'Réduire' : `Voir les ${taches.length - 5} autres`}
        </button>
      )}
    </section>
  )
}

export function AccueilPage() {
  useTitre('Ma journée')
  const navigate = useNavigate()
  const dashboard = useApi(getDashboard)
  const alertes = useApi(getAlertes)
  const brouillons = useApi(() => getPreDevisList('brouillon'))

  const enChargement = [dashboard, alertes, brouillons].some((e) => e.statut === 'chargement')
  const d = dashboard.statut === 'ok' ? dashboard.donnees : null
  const { retard, aujourdhui } = trierLesTaches(
    brouillons.statut === 'ok' ? brouillons.donnees : [],
    alertes.statut === 'ok' ? alertes.donnees : null,
    d,
  )
  const erreurs = [dashboard, alertes, brouillons].flatMap((e) =>
    e.statut === 'erreur' ? [e.message] : [],
  )

  // Date du jour, calculée une fois à l'ouverture de la page
  const [aujourdHuiTexte] = useState(() =>
    new Date().toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' }),
  )
  const [iso] = useState(isoDuJour)
  const enCours = d ? d.en_cours.reduce((s, e) => s + e.nombre, 0) : 0
  const signe = d ? d.devis_signes_par_mois.reduce((s, m) => s + m.total_ht, 0) : 0
  const aVenir = (d?.chantiers_semaine ?? []).filter((c) => c.date_pose >= iso)

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm text-muted first-letter:uppercase">{aujourdHuiTexte}</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight">Bonjour Bruno</h1>
        {!enChargement && (
          <p className="mt-1 text-muted">
            <strong className="text-danger">
              {retard.length} tâche{retard.length > 1 ? 's' : ''} en retard
            </strong>{' '}
            · <strong className="text-ink">{aujourdhui.length} pour aujourd’hui</strong>
          </p>
        )}
      </div>

      {erreurs.length > 0 && (
        <p role="alert" className="rounded-xl border border-danger/30 bg-danger/5 p-4 text-danger">
          Une partie des tâches n’a pas pu être chargée : {erreurs[0]}
        </p>
      )}

      {enChargement ? (
        <Chargement texte="Préparation de votre journée…" />
      ) : (
        <>
          {/* 1. Ce qui traîne d'avant aujourd'hui */}
          <BlocTaches
            titre="À terminer en priorité"
            taches={retard}
            accent="danger"
            vide="Rien en retard : bravo !"
          />

          {/* 2. Aujourd'hui */}
          <BlocTaches
            titre="Aujourd’hui"
            taches={aujourdhui}
            accent="brand"
            vide="Rien de prévu aujourd’hui."
          />
        </>
      )}

      {/* 3. Nouveau devis */}
      <Saisie
        onResultat={(preDevis) =>
          USE_MOCKS
            ? navigate('/pre-devis', { state: { preDevis } })
            : navigate(`/pre-devis/${encodeURIComponent(preDevis.id)}`)
        }
      />

      {/* 4. Plus tard : la semaine et les chiffres en bref */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card titre="Cette semaine">
          {aVenir.length === 0 ? (
            <Vide texte="Plus de chantier prévu cette semaine." />
          ) : (
            <ul className="divide-y divide-line">
              {aVenir.map((c) => (
                <li
                  key={`${c.date_pose}-${c.equipe}-${c.client}`}
                  className="flex items-center justify-between gap-3 py-2.5 text-sm"
                >
                  <span className="min-w-0">
                    <span className="block truncate font-semibold">
                      {c.client} · {c.ouvrage}
                    </span>
                    <span className="block truncate text-muted">
                      {c.jour} {date(c.date_pose)} · {c.ville} · {c.equipe}
                    </span>
                  </span>
                  <span className="text-muted">{c.heures_prevues} h</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Link
          to="/chiffres"
          className="flex flex-col justify-between rounded-xl border border-line/60 bg-white p-5 shadow-carte hover:bg-surface"
        >
          <span className="font-semibold">Mes chiffres en bref</span>
          {d && (
            <span className="mt-4 grid grid-cols-3 gap-3">
              <span>
                <span className="block text-2xl font-bold">
                  {d.signature.taux_signature === null ? '—' : pourcent(d.signature.taux_signature)}
                </span>
                <span className="text-xs text-muted">taux de signature</span>
              </span>
              <span>
                <span className="block text-2xl font-bold">{enCours}</span>
                <span className="text-xs text-muted">devis en cours</span>
              </span>
              <span>
                <span className="block text-2xl font-bold">{eurosRonds(signe)}</span>
                <span className="text-xs text-muted">signé HT</span>
              </span>
            </span>
          )}
          <span className="mt-4 text-sm font-semibold text-brand-strong">Voir mes chiffres →</span>
        </Link>
      </div>
    </div>
  )
}
