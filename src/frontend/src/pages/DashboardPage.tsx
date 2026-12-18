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
import { BandeauAVerifier } from '@/components/domain/BandeauAVerifier'
import { StatutBadge } from '@/components/domain/StatutBadge'
import { JaugeArc, JaugeSegmentee } from '@/components/domain/Jauges'
import { Badge, Card, Chargement, Erreur, TitrePage } from '@/components/ui'
import { useApi } from '@/hooks/useApi'
import { useTitre } from '@/hooks/useTitre'
import { date, euros, eurosRonds, mois, pourcent } from '@/lib/format'
import type { Dashboard } from '@/types/api'

/** Carte d'indicateur : libellé, gros chiffre, détail, et une jauge si c'est un pourcentage. */
function Kpi({
  label,
  valeur,
  detail,
  jauge,
}: {
  label: string
  valeur: string
  detail: string
  jauge?: number
}) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-line/60 bg-white p-5 shadow-carte">
      <div className="min-w-0 flex-1">
        <p className="text-sm text-muted">{label}</p>
        <p className="mt-1 text-3xl font-bold tracking-tight">{valeur}</p>
        <p className="mt-1 text-xs text-muted">{detail}</p>
      </div>
      {jauge !== undefined && <JaugeArc valeur={jauge} libelle={`${label} : ${valeur}`} />}
    </div>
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
        <BarChart data={donnees} margin={{ left: 0, right: 8 }} barGap={4}>
          <defs>
            <linearGradient id="barre-orange" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#f27c00" />
              <stop offset="100%" stopColor="#ffc489" stopOpacity={0.55} />
            </linearGradient>
            <linearGradient id="barre-encre" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#222221" />
              <stop offset="100%" stopColor="#222221" stopOpacity={0.55} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#ece9e4" strokeDasharray="4 4" />
          <XAxis
            dataKey="mois"
            tick={{ fontSize: 12, fill: '#6b6b6b' }}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            tickFormatter={(v: number) => `${v / 1000} k€`}
            tick={{ fontSize: 12, fill: '#6b6b6b' }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip
            formatter={(v) => euros(Number(v))}
            cursor={{ fill: '#f4f4f2', radius: 8 }}
            contentStyle={{
              borderRadius: 12,
              border: '1px solid #e3e1dc',
              boxShadow: '0 12px 32px rgb(34 34 33 / 0.12)',
              fontSize: 13,
            }}
          />
          <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 13 }} />
          <Bar
            dataKey="signes"
            name="Devis signés (HT)"
            fill="url(#barre-orange)"
            radius={[6, 6, 0, 0]}
          />
          <Bar
            dataKey="enAttente"
            name="Envoyés / relancés (HT)"
            fill="#d9d6cf"
            radius={[6, 6, 0, 0]}
          />
          <Bar
            dataKey="facturees"
            name="Ventes facturées (HT)"
            fill="url(#barre-encre)"
            radius={[6, 6, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

/** Réponses des clients : jauge segmentée du taux de signature et détail. */
function Reponses({ d }: { d: Dashboard }) {
  const sig = d.signature
  const sansReponse = Math.max(0, sig.total_devis - sig.reponses)
  const lignes = [
    { libelle: 'Signés', nombre: sig.signes, couleur: 'bg-brand' },
    { libelle: 'Refusés', nombre: sig.refuses, couleur: 'bg-ink' },
    { libelle: 'Sans réponse', nombre: sansReponse, couleur: 'bg-[#d9d6cf]' },
  ]
  return (
    <Card titre="Réponses des clients">
      <JaugeSegmentee
        valeur={sig.taux_signature ?? 0}
        texte={sig.taux_signature === null ? '—' : pourcent(sig.taux_signature)}
        sousTexte="taux de signature"
      />
      <ul className="mt-4 space-y-2 text-sm">
        {lignes.map((l) => (
          <li key={l.libelle} className="flex items-center justify-between">
            <span className="flex items-center gap-2 text-muted">
              <span aria-hidden="true" className={`size-2.5 rounded-full ${l.couleur}`} />
              {l.libelle}
            </span>
            <span className="font-semibold">{l.nombre} devis</span>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export function DashboardPage() {
  useTitre('Mes chiffres')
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
      <TitrePage titre="Mes chiffres">
        Devis, signatures et ventes : de quoi suivre l’activité, mois par mois.
      </TitrePage>

      <BandeauAVerifier aVerifier={d.a_verifier} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi
          label="Devis en cours"
          valeur={String(enCours)}
          detail={`${eurosRonds(enCoursHt)} HT · à compléter, envoyés ou relancés`}
        />
        <Kpi
          label="Taux de signature"
          valeur={sig.taux_signature === null ? '—' : pourcent(sig.taux_signature)}
          detail={`${sig.signes} signés sur ${sig.reponses} réponses`}
          jauge={sig.taux_signature ?? 0}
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

      <div className="grid gap-6 xl:grid-cols-3">
        <Card titre="Devis et ventes par mois" className="xl:col-span-2">
          <GraphiqueCA d={d} />
          <p className="mt-3 text-xs leading-relaxed text-muted">
            Signé = accepté par le client ; envoyé/relancé = en attente de réponse. Ces devis sont
            rangés au mois du devis. Les ventes facturées sont rangées au mois de l’écriture
            comptable. Facturé ne signifie pas payé : les encaissements reçus ne sont pas suivis
            ici.
          </p>
        </Card>
        <Reponses d={d} />
      </div>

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
                  className="min-w-0 hover:text-brand-strong"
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
