import { Link } from 'react-router'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { getDashboard, getPreDevisList } from '@/api/services'
import { BandeauAVerifier } from '@/components/domain/BandeauAVerifier'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { Badge, Card, Chargement, Erreur, TitrePage } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, eurosRonds, mois, pourcent } from '@/lib/format'
import type { Dashboard } from '@/types/api'

function Kpi({ label, valeur, detail }: { label: string; valeur: string; detail: string }) {
  return (
    <div className="rounded-md border border-line border-t-4 border-t-brand bg-white p-4">
      <p className="font-mono text-[11px] tracking-[0.12em] text-muted uppercase">{label}</p>
      <p className="mt-1 text-3xl font-extrabold tracking-tight">{valeur}</p>
      <p className="mt-1 text-xs text-muted">{detail}</p>
    </div>
  )
}

function BrouillonsRecents() {
  const etat = useApi(() => getPreDevisList('brouillon'))

  if (etat.statut === 'chargement') return null
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />
  if (etat.donnees.length === 0) return null

  return (
    <Card titre="Pré-devis à reprendre">
      <ul className="divide-y divide-line">
        {etat.donnees.map((brouillon) => (
          <li key={brouillon.id} className="py-2">
            <Link
              to={`/pre-devis/${encodeURIComponent(brouillon.id)}`}
              className="flex items-center justify-between gap-3 hover:text-brand"
            >
              <span>
                <span className="block font-bold">{brouillon.client ?? 'Client à confirmer'}</span>
                <span className="text-sm text-muted">
                  Modifié le {date(brouillon.modifie_le)} · {brouillon.id.slice(0, 8)}
                </span>
              </span>
              <span className="text-right text-sm font-bold">
                {brouillon.total_ht === null ? 'Montant à confirmer' : `${euros(brouillon.total_ht)} HT`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function GraphiqueCA({ d }: { d: Dashboard }) {
  const signes = new Map(d.devis_signes_par_mois.map((m) => [m.mois, m.total_ht]))
  const enAttente = new Map(d.devis_en_attente_par_mois.map((m) => [m.mois, m.total_ht]))
  const facturees = new Map(d.ventes_facturees_par_mois.map((m) => [m.mois, m.total_ht]))
  const moisDisponibles = [
    ...new Set([
      ...d.devis_signes_par_mois.map((m) => m.mois),
      ...d.devis_en_attente_par_mois.map((m) => m.mois),
      ...d.ventes_facturees_par_mois.map((m) => m.mois),
    ]),
  ].sort()
  const donnees = moisDisponibles.map((cleMois) => ({
    mois: mois(cleMois),
    signes: signes.get(cleMois) ?? 0,
    enAttente: enAttente.get(cleMois) ?? 0,
    facturees: facturees.get(cleMois) ?? 0,
  }))
  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={donnees} margin={{ left: 8, right: 8 }}>
          <CartesianGrid vertical={false} stroke="#e3e1dc" />
          <XAxis dataKey="mois" tick={{ fontSize: 12, fill: '#6b6b6b' }} tickLine={false} />
          <YAxis
            tickFormatter={(v: number) => `${v / 1000} k€`}
            tick={{ fontSize: 12, fill: '#6b6b6b' }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip formatter={(v) => euros(Number(v))} cursor={{ fill: '#f4f4f2' }} />
          <Legend wrapperStyle={{ fontSize: 13 }} />
          <Bar dataKey="signes" name="Devis signés (HT)" fill="#f27c00" />
          <Bar dataKey="enAttente" name="Envoyés / relancés (HT)" fill="#8a8a8a" />
          <Bar dataKey="facturees" name="Ventes facturées (HT)" fill="#222221" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function DashboardPage() {
  useTitre('Tableau de bord')
  const etat = useApi(getDashboard)

  if (etat.statut === 'chargement') return <Chargement />
  if (etat.statut === 'erreur') return <Erreur message={etat.message} />
  const d = etat.donnees

  const enCours = d.en_cours.reduce((s, e) => s + e.nombre, 0)
  const enCoursHt = d.en_cours.reduce((s, e) => s + e.total_ht, 0)
  const devisSignes = d.devis_signes_par_mois.reduce((s, m) => s + m.total_ht, 0)
  const ventesFacturees = d.ventes_facturees_par_mois.reduce((s, m) => s + m.total_ht, 0)
  const sig = d.signature

  return (
    <div className="space-y-6">
      <TitrePage
        titre="Bonjour Bruno"
        action={
          <div className="flex flex-wrap gap-2">
            <Link
              to="/devis"
              className="rounded-sm border border-line bg-white px-4 py-2 text-sm font-bold hover:bg-surface"
            >
              Tous les devis
            </Link>
            <Link
              to="/pre-devis"
              className="rounded-sm bg-brand px-4 py-2 text-sm font-bold text-ink hover:brightness-95"
            >
              + Nouveau pré-devis
            </Link>
          </div>
        }
      >
        Voici où en sont vos devis et vos chantiers.
      </TitrePage>

      <BandeauAVerifier aVerifier={d.a_verifier} />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi
          label="Devis en cours"
          valeur={String(enCours)}
          detail={`${eurosRonds(enCoursHt)} HT · à compléter, envoyés ou relancés`}
        />
        <Kpi
          label="Taux de signature"
          valeur={sig.taux_signature === null ? '—' : pourcent(sig.taux_signature)}
          detail={`${sig.signes} signés sur ${sig.reponses} réponses · ${sig.total_devis} devis`}
        />
        <Kpi
          label="Devis signés"
          valeur={eurosRonds(devisSignes)}
          detail="Total HT des devis acceptés dans le suivi"
        />
        <Kpi
          label="CA facturé"
          valeur={eurosRonds(ventesFacturees)}
          detail="Total HT comptabilisé · paiements non suivis"
        />
      </div>

      <BrouillonsRecents />

      <Card titre="Devis et ventes par mois">
        <GraphiqueCA d={d} />
        <p className="mt-3 text-xs leading-relaxed text-muted">
          Signé = accepté par le client ; envoyé/relancé = en attente de réponse. Ces devis sont
          rangés au mois du devis. Les ventes facturées sont rangées au mois de l’écriture comptable.
          Facturé ne signifie pas payé : les encaissements reçus ne sont pas suivis ici.
        </p>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card titre={`Chantiers de la semaine ${d.chantiers_semaine[0]?.semaine ?? ''}`}>
          <ul className="divide-y divide-line">
            {d.chantiers_semaine.map((c) => (
              <li
                key={`${c.date_pose}-${c.equipe}`}
                className="flex justify-between gap-3 py-2 text-sm"
              >
                <div>
                  <p className="font-bold">
                    {c.client} · {c.ouvrage}
                  </p>
                  <p className="text-muted">
                    {c.jour} {date(c.date_pose)} · {c.ville} · {c.equipe}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <span className="text-muted">{c.heures_prevues} h</span>
                  {c.double_affectation && <Badge ton="danger">équipe en double</Badge>}
                </div>
              </li>
            ))}
          </ul>
        </Card>

        <Card titre="Devis récents">
          <ul className="divide-y divide-line">
            {d.devis_recents.map((v) => (
              <li key={v.numero} className="flex justify-between gap-3 py-2 text-sm">
                <Link
                  to={`/devis/${encodeURIComponent(v.numero)}`}
                  className="min-w-0 hover:text-brand"
                >
                  <p className="font-bold">
                    {v.client} · {euros(v.montant_ht)} HT
                  </p>
                  <p className="text-muted">
                    {v.numero} · {v.objet} · {date(v.date_devis)}
                  </p>
                </Link>
                <StatutBadge statut={v.statut} />
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  )
}
