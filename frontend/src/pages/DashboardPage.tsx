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
import { getDashboard } from '@/api/services'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { Badge, Card, Chargement, Erreur } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, eurosRonds, mois, pourcent } from '@/lib/format'
import type { Dashboard } from '@/types/api'

function Kpi({ label, valeur, detail }: { label: string; valeur: string; detail: string }) {
  return (
    <div className="rounded-md border border-line bg-white p-4">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-2xl font-bold">{valeur}</p>
      <p className="mt-1 text-xs text-muted">{detail}</p>
    </div>
  )
}

function GraphiqueCA({ d }: { d: Dashboard }) {
  const encaisse = new Map(d.ca_encaisse_par_mois?.map((m) => [m.mois, m.total_ht]))
  const donnees = d.ca_signe_par_mois.map((m) => ({
    mois: mois(m.mois),
    signe: m.total_ht,
    encaisse: encaisse.get(m.mois) ?? 0,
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
          <Bar dataKey="signe" name="Prévu (devis signés)" fill="#f27c00" radius={[2, 2, 0, 0]} />
          <Bar dataKey="encaisse" name="Encaissé" fill="#222221" radius={[2, 2, 0, 0]} />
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
  const caSigne = d.ca_signe_par_mois.reduce((s, m) => s + m.total_ht, 0)
  const caEncaisse = d.ca_encaisse_par_mois?.reduce((s, m) => s + m.total_ht, 0)
  const sig = d.signature

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Bonjour Bruno</h1>
          <p className="text-muted">Voici où en sont vos devis et vos chantiers.</p>
        </div>
        <Link
          to="/pre-devis"
          className="rounded-sm bg-brand px-4 py-2 text-sm font-bold text-ink hover:brightness-95"
        >
          + Nouveau pré-devis
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi
          label="Devis en cours"
          valeur={String(enCours)}
          detail={`${eurosRonds(enCoursHt)} HT en attente`}
        />
        <Kpi
          label="Taux de signature"
          valeur={sig.taux_signature === null ? '—' : pourcent(sig.taux_signature)}
          detail={`${sig.signes} signés sur ${sig.reponses} réponses · ${sig.total_devis} devis`}
        />
        <Kpi label="CA prévu (signé)" valeur={eurosRonds(caSigne)} detail="HT, depuis janvier" />
        <Kpi
          label="CA encaissé"
          valeur={caEncaisse === undefined ? 'à venir' : eurosRonds(caEncaisse)}
          detail="HT, d’après la comptabilité"
        />
      </div>

      <Card titre="Chiffre d’affaires par mois">
        <GraphiqueCA d={d} />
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
                <div>
                  <p className="font-bold">
                    {v.client} · {euros(v.montant_ht)} HT
                  </p>
                  <p className="text-muted">
                    {v.numero} · {v.objet} · {date(v.date_devis)}
                  </p>
                </div>
                <StatutBadge statut={v.statut} />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {d.a_verifier.devis_a_verifier > 0 && (
        <p className="rounded-md border border-warning/30 bg-warning/10 p-3 text-sm text-warning">
          {d.a_verifier.devis_a_verifier} devis de l’historique sont à vérifier :{' '}
          {d.a_verifier.statuts_inconnus} statuts inconnus, {d.a_verifier.tva_inconnues} TVA
          inconnues, {d.a_verifier.doublons_a_confirmer} doublons possibles.
        </p>
      )}
    </div>
  )
}
