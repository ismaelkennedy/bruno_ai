"""Vérifie l'API sans base de données : découpage des requêtes, tableau de bord et alertes.

Lancer depuis la racine du projet : uv run python -m pytest tests/test_api.py
"""
from datetime import date
from decimal import Decimal

from backend.app.db import requetes
from backend.app.routes.alertes import construire_alertes, euros
from backend.app.routes.dashboard import construire_dashboard

AUJOURD_HUI = date(2026, 12, 17)


def test_requetes_de_l_equipe_decoupees():
    # Le nombre de requêtes de chaque fichier de backend/sql/
    assert sorted(requetes("dashboard.sql")) == [1, 2, 3, 4, 5]
    assert sorted(requetes("alertes.sql")) == [1, 2, 3, 4, 5, 6, 7]
    assert requetes("dashboard.sql")[1].startswith("-- 1. Taux de signature")


def test_euros():
    assert euros(Decimal("16980")) == "16 980,00 €"
    assert euros(2155.42) == "2 155,42 €"


def resultats_dashboard(chantiers):
    return {
        1: [{"signes": 30, "refuses": 13, "reponses": 43, "total_devis": 95,
             "taux_signature": Decimal("69.8")}],
        2: [{"statut": "relancé", "nombre": 31, "total_ht": Decimal("194912")},
            {"statut": "envoyé", "nombre": 4, "total_ht": Decimal("30797")}],
        3: [{"mois": "2026-01", "nombre": 1, "total_ht": Decimal("890")}],
        4: [{"doublons_a_confirmer": 15, "statuts_inconnus": 9, "tva_inconnues": 20,
             "devis_a_verifier": 38}],
        5: chantiers,
    }


def test_dashboard():
    chantier = {"semaine": 49, "date_pose": date(2026, 12, 1), "jour": "mardi", "equipe": "Bruno",
                "client": "Mme Pasquier", "ville": "Beaucouzé", "ouvrage": "Baie coulissante alu 240",
                "heures_prevues": Decimal("6"), "double_affectation": False, "cette_semaine": False}
    d = construire_dashboard(resultats_dashboard([chantier]))
    assert d.taux_signature.taux == 69.8
    assert d.total_en_cours_ht == 194912 + 30797
    assert d.chantiers_semaine.cette_semaine is False
    assert d.chantiers_semaine.semaine == 49
    # Quand le planning n'a rien cette semaine, la limite le dit
    assert any("semaine 49" in limite for limite in d.limites)


def test_dashboard_sans_chantier():
    d = construire_dashboard(resultats_dashboard([]))
    assert d.chantiers_semaine.semaine is None
    assert d.chantiers_semaine.chantiers == []


def resultats_alertes():
    return {
        1: [{"fournisseur": "Millet Portes & Fenêtres", "remise_pct": Decimal("0"),
             "date_fin": date(2026, 6, 30), "jours_restants": -170, "alerte": "expiré"},
            {"fournisseur": "K-Line", "remise_pct": Decimal("8"),
             "date_fin": date(2026, 12, 31), "jours_restants": 14, "alerte": "expire bientôt"}],
        2: [{"numero": "D2026-059", "client": "Mme Bertrand-Lemoine",
             "montant_ht": Decimal("17380"), "statut": "relancé", "jours": 46},
            {"numero": "D2026-070", "client": "M. Hamon",
             "montant_ht": Decimal("1200"), "statut": "envoyé", "jours": 12}],
        3: [{"numero": "D98", "client": "M. Le Goff", "total_ht": Decimal("7740"),
             "montant_tva": Decimal("425.70"), "risque_tva": Decimal("1122.30")}],
        4: [{"date_pose": date(2026, 1, 7), "equipe": "Kevin + Théo", "client": "Mme Pasquier",
             "ouvrage": "Porte d'entrée alu", "heures_prevues": Decimal("8"),
             "heures_reelles": Decimal("12"), "heures_en_plus": Decimal("4")}],
        5: [{"date_pose": date(2026, 1, 26), "equipe": "Bruno", "client": "M. Rouxel",
             "ville": "Avrillé", "heures_prevues": Decimal("8")},
            {"date_pose": date(2026, 1, 26), "equipe": "Bruno", "client": "Mme Pasquier",
             "ville": "Beaucouzé", "heures_prevues": Decimal("6")}],
        6: [],
        7: [{"journal": "achat", "anomalie": "avoir enregistré comme un achat", "nombre": 28}],
    }


def test_alertes_types_et_severites():
    liste = construire_alertes(resultats_alertes(), AUJOURD_HUI)
    par_id = {a.id: a for a in liste.alertes}

    assert par_id["accord_expire:Millet Portes & Fenêtres"].severite == "haute"
    assert par_id["accord_expire:K-Line"].severite == "moyenne"
    assert par_id["devis_sans_reponse:D2026-059"].severite == "haute"  # 17 380 € ≥ 5 000 €
    assert par_id["devis_sans_reponse:D2026-070"].severite == "moyenne"
    assert par_id["devis_sans_reponse:D2026-059"].date == date(2026, 11, 1)
    assert par_id["heures_depassees:2026-01-07:Kevin + Théo:Mme Pasquier:Porte d'entrée alu"].severite == "haute"
    assert "1 122,30 €" in par_id["tva_sans_attestation:D98:M. Le Goff"].message


def test_alertes_double_affectation_regroupee():
    liste = construire_alertes(resultats_alertes(), AUJOURD_HUI)
    doubles = [a for a in liste.alertes if a.type == "double_affectation"]
    assert len(doubles) == 1  # deux poses le même jour pour Bruno = une seule alerte
    assert "M. Rouxel" in doubles[0].message and "Mme Pasquier" in doubles[0].message


def test_alertes_double_affectation_par_personne():
    # Le cas du 02/03 : Théo est dans l'équipe « Kevin + Théo » et seul sur un autre chantier.
    # On attend une seule alerte, qui nomme Théo ; Kevin n'a qu'un chantier, il n'est pas en double.
    resultats = resultats_alertes()
    resultats[5] = [
        {"date_pose": date(2026, 3, 2), "equipe": "Kevin + Théo", "client": "M. Rouxel",
         "ville": "Avrillé", "heures_prevues": Decimal("8")},
        {"date_pose": date(2026, 3, 2), "equipe": "Théo", "client": "Mme Gaudin",
         "ville": "Angers", "heures_prevues": Decimal("4")},
    ]
    doubles = [a for a in construire_alertes(resultats, AUJOURD_HUI).alertes
               if a.type == "double_affectation"]
    assert len(doubles) == 1
    assert doubles[0].titre == "Théo prévu sur 2 chantiers le 02/03/2026"
    assert "M. Rouxel" in doubles[0].message and "Mme Gaudin" in doubles[0].message


def test_alertes_double_affectation_sans_interim():
    # L'intérim peut désigner plusieurs personnes : il ne déclenche pas d'alerte
    resultats = resultats_alertes()
    resultats[5] = [
        {"date_pose": date(2026, 3, 2), "equipe": "Bruno + intérim", "client": "M. Rouxel",
         "ville": "Avrillé", "heures_prevues": Decimal("8")},
        {"date_pose": date(2026, 3, 2), "equipe": "Kevin + intérim", "client": "Mme Gaudin",
         "ville": "Angers", "heures_prevues": Decimal("4")},
    ]
    doubles = [a for a in construire_alertes(resultats, AUJOURD_HUI).alertes
               if a.type == "double_affectation"]
    assert doubles == []


def test_alertes_triees_et_comptees():
    liste = construire_alertes(resultats_alertes(), AUJOURD_HUI)
    ordre = {"haute": 0, "moyenne": 1, "basse": 2}
    rangs = [ordre[a.severite] for a in liste.alertes]
    assert rangs == sorted(rangs)  # les plus graves d'abord
    assert liste.total == len(liste.alertes) == sum(liste.par_type.values())
    # Les montants des détails sont des nombres, pas du texte
    assert liste.alertes[0].details and not any(
        isinstance(v, Decimal) for a in liste.alertes for v in a.details.values())
