"""Vérifie l'extraction par regex sur les 4 notes de chantier du projet (données fictives).

Lancer depuis la racine du projet : uv run python -m pytest tests/test_extraction.py
"""
from datetime import date

from backend.app.agent.extraction import extraire, faits_pour_claude, quantites, type_ouvrage

AUJOURD_HUI = date(2026, 12, 17)

NOTE_GAUDIN = """visite Gaudin 14/10
salon : baie 240 alu RAL 7016 (anthracite) remplace ancienne bois, dépose ok
cuisine fenetre 2v pvc blanc 115x125 env.
maison 1978 -> tva réduite normalement
3 VR élec, motorisation somfy demandée
attention accès jardin étroit, prévoir 2 pers"""

NOTE_PASQUIER = """Pasquier - appart 3e étage SANS ascenseur !!
4 fenêtres pvc 2v, dont 1 cintrée (?? demander kpro)
veut tout pour fin janvier
budget max 6000 dit-elle"""

NOTE_TILLEULS = """SCI Tilleuls : 6 logements, 12 fen alu 1v + 6 PE
local commercial au RDC -> TVA 20 sur cette partie ?
facturer en 2 fois
contact syndic M. ??? numéro perdu"""

NOTE_ROUXEL = """Rouxel mémo vocal transcrit :
"donc euh la porte d'entrée en alu gris comme chez le voisin, et puis les volets battants en bois, il veut garder le bois, et euh pour la cuisine on verra plus tard\""""


def test_gaudin_le_cas_ideal():
    f = extraire(NOTE_GAUDIN, AUJOURD_HUI)
    assert f["annee_construction"] == 1978
    assert f["age_batiment_annees"] == 48  # plus de 2 ans : condition de la TVA réduite
    assert f["usage"] == "logement"
    assert f["dimensions"] == ["115x125"]
    assert f["ral"] == ["7016"]
    assert f["ouvrages"]["volet_roulant"]["quantite"] == 3
    assert f["ouvrages"]["baie"]["quantite"] is None  # citée, mais sans nombre écrit
    assert f["ouvrages"]["fenetre"]["quantite"] is None
    assert f["acces_difficile"] is True
    # « dépose ok » ne dit pas si c'est une dépose totale : pas de majoration automatique
    assert f["depose"] == "mentionnée"
    assert f["contraintes"] == []
    # « 14/10 » est une date de visite, pas une année de construction
    assert "maison 1978" in f["extraits"]["annee_construction"]


def test_pasquier_etage_sans_ascenseur():
    f = extraire(NOTE_PASQUIER, AUJOURD_HUI)
    assert f["etage"] == 3
    assert f["ascenseur"] is False
    assert f["contraintes"] == ["ETAGE_SANS_ASCENSEUR"]  # règle MAJ-CHNT-ACCES-08 dans le graphe
    assert f["ouvrages"] == {"fenetre": {"quantite": 4, "extraits": ["4 fenêtres"],
                                         "nombres": [4], "sure": True}}
    assert f["budget_ht"] == 6000
    assert "annee_construction" not in f  # absente de la note : on ne devine pas
    assert any("cintrée" in doute for doute in f["doutes_dans_la_note"])


def test_tilleuls_tva_mixte():
    f = extraire(NOTE_TILLEULS, AUJOURD_HUI)
    assert f["usage"] == "mixte"  # logements et local commercial
    assert f["ouvrages"]["fenetre"]["quantite"] == 12
    assert f["ouvrages"]["porte_entree"]["quantite"] == 6
    assert len(f["doutes_dans_la_note"]) == 2


def test_rouxel_memo_vocal_flou():
    f = extraire(NOTE_ROUXEL, AUJOURD_HUI)
    assert f["ouvrages"]["porte_entree"]["quantite"] is None
    assert f["ouvrages"]["volet_battant"]["quantite"] is None
    assert "fenetre" not in f["ouvrages"]
    assert "annee_construction" not in f and "etage" not in f


def test_porte_fenetre_pas_comptee_deux_fois():
    q = quantites("2 portes-fenêtres et 3 fenêtres")
    assert q["porte_fenetre"]["quantite"] == 2
    assert q["fenetre"]["quantite"] == 3
    assert "porte_entree" not in q


def test_nombres_en_lettres():
    assert quantites("deux baies coulissantes")["baie"]["quantite"] == 2


def test_une_repetition_de_recapitulatif_ne_double_pas_les_quantites():
    resultat = quantites(
        "4 fenêtres PVC et 3 volets roulants. "
        "Je répète : 3 volets roulants, pas 3 fenêtres."
    )

    assert resultat["fenetre"]["quantite"] == 4
    assert resultat["volet_roulant"]["quantite"] == 3


def test_depose_totale_declenche_la_contrainte():
    assert extraire("Dépose totale de l'ancien dormant", AUJOURD_HUI)["contraintes"] == ["DEPOSE_TOTALE"]


def test_type_ouvrage_des_produits_de_bruno():
    assert type_ouvrage("Volet roulant électrique") == "volet_roulant"
    assert type_ouvrage("Porte-fenêtre PVC") == "porte_fenetre"
    assert type_ouvrage("Porte d'entrée alu") == "porte_entree"
    assert type_ouvrage("Fenêtre PVC 2 vantaux") == "fenetre"
    assert type_ouvrage("Baie coulissante alu 240") == "baie"
    assert type_ouvrage("Volet battant bois") == "volet_battant"


def test_faits_pour_claude():
    lignes = faits_pour_claude(extraire(NOTE_PASQUIER, AUJOURD_HUI))
    assert "Étage : 3." in lignes and "Sans ascenseur." in lignes
    assert "Ouvrage cité : fenetre (4)." in lignes


CLIENTS_BASE = [{"id": 5, "nom": "M. Rouxel"}, {"id": 6, "nom": "M. et Mme Gaudin"},
                {"id": 11, "nom": "Mme Pasquier"}, {"id": 12, "nom": "SCI Les Tilleuls"},
                {"id": 4, "nom": "M. Le Goff"}, {"id": 8, "nom": "Mme Bertrand-Lemoine"}]


def test_client_reconnu_sur_les_4_notes():
    from backend.app.agent.extraction import client
    attendus = [(NOTE_GAUDIN, "M. et Mme Gaudin"), (NOTE_PASQUIER, "Mme Pasquier"),
                (NOTE_TILLEULS, "SCI Les Tilleuls"), (NOTE_ROUXEL, "M. Rouxel")]
    for note, nom in attendus:
        trouve = client(note, CLIENTS_BASE)
        assert (trouve["nom"], trouve["connu"]) == (nom, True), nom


def test_nouveau_client_propose_sans_l_inventer():
    from backend.app.agent.extraction import client
    assert client("[DONNÉES FICTIVES]\nvisite Durand 14/10\n2 fen pvc", CLIENTS_BASE)["nom"] == "Durand"
    assert client("2 fenêtres pvc, maison 1990", CLIENTS_BASE)["nom"] is None
    # Un nom composé n'est reconnu que si tous ses mots y sont
    assert client("Mme Bertrand, 2 fenêtres", CLIENTS_BASE)["connu"] is False


def test_quantite_sure_seulement_si_citee_une_fois():
    lues = quantites("4 fenêtres pvc, puis quatre fenêtres, non pardon trois fenêtres. 3 VR")
    assert lues["fenetre"]["sure"] is False and lues["fenetre"]["nombres"] == [4, 4, 3]
    assert lues["volet_roulant"]["sure"] is True and lues["volet_roulant"]["quantite"] == 3


NOTE_HAMON = """Visite chez M. Hamon - maison de 1985 en centre-ville
salon : 1 baie coulisante alu 240 a changer, dépose totale de l'ancien chassis bois scellé
séjour : 2 fenetres PVC 2 vantaux + 1 porte-fenêtre pvc donnant sur la terasse
cuisine : 1 fenêtre bois 2 vantaux
porte d'entrée alu anthracite
je répète : 1 baie, 4 fen alu"""


def test_materiau_lu_avec_son_ouvrage():
    from backend.app.agent.extraction import materiaux_par_ouvrage
    lus = materiaux_par_ouvrage(NOTE_HAMON)
    assert lus["fenetre"] == ["bois", "pvc"]  # « alu » est cité pour la baie et la porte, pas les fenêtres
    assert lus["baie"] == ["alu"] and lus["porte_entree"] == ["alu"] and lus["porte_fenetre"] == ["pvc"]
    assert materiaux_par_ouvrage("cuisine : fenetre 2v")["fenetre"] == ["non précisé"]


def test_recapitulatif_lu_a_part():
    from backend.app.agent.extraction import recapitulatif
    r = recapitulatif("4 fenêtres, non 3. je répète : 3 fenêtres PVC, 1 porte-fenêtre, 3 volets roulants")
    assert (r["fenetre"]["quantite"], r["porte_fenetre"]["quantite"], r["volet_roulant"]["quantite"]) == (3, 1, 3)
    assert all(v["sure"] for v in r.values())
    assert recapitulatif("3 fenêtres pvc") == {}


def test_client_mal_ecrit_propose_le_client_proche():
    from backend.app.agent.extraction import client
    clients = [{"id": 1, "nom": "Mme Pasquier"}, {"id": 2, "nom": "M. Hamon"}]
    trouve = client("Visite chez Madame Paspier, appartement 3e étage.", clients)
    assert trouve == {"id": None, "nom": "Paspier", "connu": False, "candidats": ["Mme Pasquier"]}
    assert client("Visite chez M. Durand.", clients)["candidats"] == []


def test_client_mal_dicte_au_milieu_de_la_phrase():
    from backend.app.agent.extraction import client
    clients = [{"id": 1, "nom": "Mme Pasquier"}, {"id": 2, "nom": "Copro. Résidence du Lac"}]
    trouve = client("Alors, visite chez Mme Pascuie ce matin.", clients)
    assert trouve["candidats"] == ["Mme Pasquier"] and trouve["nom"] == "Pascuie"
    assert client("Alors, visite chez M. Durand.", clients)["nom"] == "Durand"  # « Alors » n'est pas un nom
    # Un mot commun avec un client (« Résidence ») ne suffit pas à le proposer
    assert client("Résidence secondaire de M. Martin.", clients)["candidats"] == []


def test_fenetres_qui_situent_les_volets_ne_sont_pas_a_changer():
    lues = quantites("4 fenêtres PVC, volets roulants sur les quatre fenêtres, non pardon sur trois fenêtres")
    assert lues["fenetre"]["nombres"] == [4] and lues["fenetre"]["sure"] is True
    assert "fenetre" not in quantites("2 volets roulants électriques sur les fenêtres du salon")


def test_annee_de_livraison_lue():
    from backend.app.agent.extraction import extraire
    assert extraire("M. Rouxel, maison neuve livrée en 2025.")["annee_construction"] == 2025


def test_nouveau_client_sur_plusieurs_mots():
    from backend.app.agent.extraction import client
    assert client("Boulangerie Le Fournil, local commercial.", CLIENTS_BASE)["nom"] == "Boulangerie Le Fournil"
