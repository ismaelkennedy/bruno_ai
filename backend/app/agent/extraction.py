"""Extraction par regex des informations à forme fixe d'une note de chantier.

Ce module ne fait appel à aucune IA : il lit ce qui s'écrit toujours de la même façon
(année, étage, dimensions, couleur RAL, quantités…). C'est sûr, gratuit et testable.
Ce qui est flou (« comme chez le voisin ») reste le travail de Claude.

Chaque information trouvée est rendue avec l'extrait de la note d'où elle vient,
pour que Bruno puisse vérifier. Une information absente reste vide : on ne devine rien.

Lancer sur les notes de chantier :
    python -m backend.app.agent.extraction data/05-Notes-de-chantier/*.txt
"""
import json
import re
import sys
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

# ---------- Lexique : les façons dont Bruno écrit chaque type d'ouvrage ----------
# L'ordre compte : « porte-fenêtre » est cherché avant « fenêtre » et « porte d'entrée ».
OUVRAGES = {
    "porte_fenetre": r"portes?[- ]fen[eê]tres?|\bPF\b",
    "porte_entree": r"portes?\s+d['’]\s*entr[ée]e|\bPE\b",
    "baie": r"\bbaies?\b",
    "fenetre": r"\bfen[eê]tres?\b|\bfen\b",
    "volet_roulant": r"\bvolets?\s+roulants?\b|\bVR\b",
    "volet_battant": r"\bvolets?\s+battants?\b|\bVB\b",
}

# Les nombres écrits en lettres (fréquents dans les mémos vocaux transcrits)
NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
           "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "douze": 12, "quinze": 15, "vingt": 20}
NOMBRE = r"(\d{1,3}|" + "|".join(NOMBRES) + r")"

# ---------- Les autres informations ----------
ANNEE = re.compile(
    r"(?:maison|appart\w*|immeuble|b[aâ]timent|logement|construit\w*|pavillon|livr[ée]\w*|achev[ée]\w*)\D{0,15}?"
    r"(?<![\d/-])(1[89]\d{2}|20\d{2})(?![\d/])", re.IGNORECASE)
ETAGE = re.compile(r"\b(\d{1,2})\s*(?:e|è|ème|eme|er|ère)\s+[ée]tage\b", re.IGNORECASE)
SANS_ASCENSEUR = re.compile(r"sans\s+ascenseur", re.IGNORECASE)
AVEC_ASCENSEUR = re.compile(r"avec\s+ascenseur", re.IGNORECASE)
DIMENSIONS = re.compile(r"\b(\d{2,3})\s*[x×*]\s*(\d{2,3})\b")
RAL = re.compile(r"\bRAL\s*(\d{4})\b", re.IGNORECASE)
DEPOSE = re.compile(r"\bd[ée]pose\b", re.IGNORECASE)
DEPOSE_TOTALE = re.compile(r"d[ée]pose\s+(?:totale|compl[èe]te|int[ée]grale)", re.IGNORECASE)
HYPER_CENTRE = re.compile(r"hyper[- ]?centre|centre[- ]ville|zone\s+pi[ée]tonne|\bABF\b", re.IGNORECASE)
ACCES_DIFFICILE = re.compile(r"acc[eè]s\s+(?:\w+\s+)?(?:[ée]troit|difficile)", re.IGNORECASE)
LOGEMENT = re.compile(r"\b(?:maison|appart\w*|logements?|pavillon)\b", re.IGNORECASE)
LOCAL = re.compile(r"local\s+commercial|\bcommerces?\b|\bbureaux?\b", re.IGNORECASE)
BUDGET = re.compile(r"budget\D{0,12}?(\d[\d\s.]*\d)\s*(?:€|euros?|k€)?", re.IGNORECASE)
MATERIAUX = {"alu": r"\balu(?:minium)?\b", "pvc": r"\bpvc\b", "bois": r"\bbois\b"}


def _extrait(texte, debut, fin, marge=20):
    """Le morceau de note autour d'une information, sans déborder sur les autres lignes."""
    debut_ligne = texte.rfind("\n", 0, debut) + 1
    fin_ligne = texte.find("\n", fin)
    fin_ligne = len(texte) if fin_ligne == -1 else fin_ligne
    return texte[max(debut_ligne, debut - marge):min(fin_ligne, fin + marge)].strip()


def _nombre(mot):
    mot = mot.lower()
    return int(mot) if mot.isdigit() else NOMBRES[mot]


_REPETITION = re.compile(r"\bje\s+r[eé]p[eè]te\b\s*:?", re.IGNORECASE)


def recapitulatif(note):
    """Les quantités du récapitulatif final (« je répète : 3 fenêtres PVC, 1 porte-fenêtre »).

    C'est le dernier mot du commercial, après ses corrections : une quantité qu'il y donne
    une seule fois pour un type d'ouvrage fait foi. Pas de récapitulatif -> {}.
    """
    repetition = _REPETITION.search(note)
    if not repetition:
        return {}
    texte = note[repetition.end():]
    resultat = quantites(texte)
    for type_ouvrage_, par_materiau in _recap_par_materiau(texte).items():
        if type_ouvrage_ in resultat:
            resultat[type_ouvrage_]["par_materiau"] = par_materiau
    return resultat


def _recap_par_materiau(texte):
    """« 4 fen pvc, 1 fen bois » -> {"fenetre": {"pvc": 4, "bois": 1}}.

    Retenu seulement quand chaque morceau donne un seul nombre et un seul matériau pour
    l'ouvrage, et qu'un matériau n'est pas cité deux fois : sinon on ne sait pas trancher.
    """
    resultat, ambigus = {}, set()
    for morceau in _MORCEAUX.split(texte):
        if not morceau or not morceau.strip():
            continue
        cites = [nom for nom, motif in MATERIAUX.items() if re.search(motif, morceau, re.IGNORECASE)]
        for type_ouvrage_, lu in quantites(morceau).items():
            if not lu["sure"] or len(cites) != 1:
                continue
            par_materiau = resultat.setdefault(type_ouvrage_, {})
            if cites[0] in par_materiau:
                ambigus.add((type_ouvrage_, cites[0]))
            par_materiau[cites[0]] = lu["quantite"]
    for type_ouvrage_, matiere in ambigus:
        resultat[type_ouvrage_].pop(matiere, None)
    return {t: m for t, m in resultat.items() if m}


def quantites(note):
    """Les ouvrages cités, avec leur quantité quand elle est écrite juste avant.

    « 3 VR élec » -> volet_roulant : 3 ; « baie 240 alu » -> baie : quantité inconnue (None).
    La quantité n'est « sure » que si la note la donne une seule fois. Plusieurs nombres pour
    le même ouvrage (« quatre fenêtres… non pardon sur trois fenêtres ») peuvent être des
    corrections ou des rappels : leur somme n'est pas fiable, on ne s'en sert pas pour corriger.
    """
    repetition = re.search(r"\bje\s+r[eé]p[eè]te\b", note, re.IGNORECASE)
    texte = note[:repetition.start()] if repetition else note
    # « volets sur les 3 fenêtres » : les fenêtres disent où vont les volets, elles ne sont pas à changer
    texte = _SUR_LES_FENETRES.sub(lambda m: " " * len(m.group(0)), texte)
    resultat = {}
    for type_ouvrage, motif in OUVRAGES.items():
        avec_nombre = re.compile(rf"\b{NOMBRE}\s+(?:x\s*)?(?:{motif})", re.IGNORECASE)
        for m in avec_nombre.finditer(texte):
            ligne = resultat.setdefault(type_ouvrage, {"quantite": 0, "extraits": [], "nombres": []})
            ligne["quantite"] += _nombre(m.group(1))
            ligne["nombres"].append(_nombre(m.group(1)))
            ligne["extraits"].append(_extrait(texte, m.start(), m.end(), 0))
        texte_sans_nombres = avec_nombre.sub(lambda m: " " * len(m.group(0)), texte)
        for m in re.finditer(motif, texte_sans_nombres, re.IGNORECASE):
            ligne = resultat.setdefault(type_ouvrage, {"quantite": 0, "extraits": [], "nombres": []})
            ligne["quantite"] = None if ligne["quantite"] == 0 else ligne["quantite"]
            ligne["sans_nombre"] = True
            ligne["extraits"].append(_extrait(texte, m.start(), m.end(), 10))
        # On efface ce qui a été lu, pour ne pas compter « porte-fenêtre » aussi comme « fenêtre »
        texte = re.sub(rf"(?:{NOMBRE}\s+(?:x\s*)?)?(?:{motif})", lambda m: " " * len(m.group(0)),
                       texte, flags=re.IGNORECASE)
    for ligne in resultat.values():
        if ligne["quantite"] == 0:
            ligne["quantite"] = None
        ligne["sure"] = len(ligne["nombres"]) == 1 and not ligne.pop("sans_nombre", False)
    return resultat


_SUR_LES_FENETRES = re.compile(
    rf"\bsur\s+(?:les\s+|des\s+|ses\s+|ces\s+)?(?:{NOMBRE}\s+)?(?:autres\s+)?fen[eê]tres?\b", re.IGNORECASE)


# Une note se découpe en morceaux de phrase : un matériau ne qualifie que l'ouvrage de son morceau
_MORCEAUX = re.compile(r"[\n,;+]|\s/\s|\b(?:et puis|puis|plus|ainsi que)\b", re.IGNORECASE)


def materiaux_par_ouvrage(note):
    """Les matériaux cités avec chaque ouvrage : {"fenetre": ["bois", "pvc"], "baie": ["alu"]}.

    « 1 baie alu, 2 fenêtres pvc » -> la baie est en alu, les fenêtres en PVC.
    Un ouvrage cité sans matériau reçoit « non précisé » : on ne peut alors rien exclure.
    """
    repetition = re.search(r"\bje\s+r[eé]p[eè]te\b", note, re.IGNORECASE)
    texte = note[:repetition.start()] if repetition else note
    resultat = {}
    for morceau in _MORCEAUX.split(texte):
        materiaux = {nom for nom, motif in MATERIAUX.items() if re.search(motif, morceau, re.IGNORECASE)}
        reste = morceau
        for type_, motif in OUVRAGES.items():  # porte-fenêtre avant fenêtre, comme pour les quantités
            if re.search(motif, reste, re.IGNORECASE):
                resultat.setdefault(type_, set()).update(materiaux or {"non précisé"})
                reste = re.sub(motif, " ", reste, flags=re.IGNORECASE)
    return {type_: sorted(valeurs) for type_, valeurs in resultat.items()}


def materiau(designation):
    """Le matériau d'un produit d'après sa désignation (« Fenêtre alu 1 vantail » -> alu)."""
    for nom, motif in MATERIAUX.items():
        if re.search(motif, designation, re.IGNORECASE):
            return nom
    return None


def type_ouvrage(designation):
    """« Volet roulant électrique » -> « volet_roulant ». Sert à relier un produit à la note."""
    for type_ouvrage_, motif in OUVRAGES.items():
        if re.search(motif, designation, re.IGNORECASE):
            return type_ouvrage_
    return None


def extraire(note, aujourd_hui=None):
    """Toutes les informations à forme fixe de la note, avec leurs extraits."""
    aujourd_hui = aujourd_hui or date.today()
    faits, extraits = {}, {}

    def noter(cle, valeur, m):
        faits[cle] = valeur
        extraits[cle] = _extrait(note, m.start(), m.end())

    if m := ANNEE.search(note):
        noter("annee_construction", int(m.group(1)), m)
        faits["age_batiment_annees"] = aujourd_hui.year - int(m.group(1))
    if m := ETAGE.search(note):
        noter("etage", int(m.group(1)), m)
    if m := SANS_ASCENSEUR.search(note):
        noter("ascenseur", False, m)
    elif m := AVEC_ASCENSEUR.search(note):
        noter("ascenseur", True, m)
    if dims := list(DIMENSIONS.finditer(note)):
        faits["dimensions"] = [f"{m.group(1)}x{m.group(2)}" for m in dims]
        extraits["dimensions"] = "; ".join(_extrait(note, m.start(), m.end(), 10) for m in dims)
    if rals := list(RAL.finditer(note)):
        faits["ral"] = [m.group(1) for m in rals]
        extraits["ral"] = "; ".join(_extrait(note, m.start(), m.end()) for m in rals)
    if m := DEPOSE_TOTALE.search(note):
        noter("depose", "totale", m)
    elif m := DEPOSE.search(note):
        noter("depose", "mentionnée", m)  # « dépose ok » : totale ou rénovation ? à demander
    if m := HYPER_CENTRE.search(note):
        noter("hyper_centre", True, m)
    if m := ACCES_DIFFICILE.search(note):
        noter("acces_difficile", True, m)
    if m := BUDGET.search(note):
        noter("budget_ht", int(re.sub(r"\D", "", m.group(1))), m)

    logement, local = LOGEMENT.search(note), LOCAL.search(note)
    if logement and local:
        faits["usage"] = "mixte"
        extraits["usage"] = f"{_extrait(note, logement.start(), logement.end())} / " \
                            f"{_extrait(note, local.start(), local.end())}"
    elif logement:
        noter("usage", "logement", logement)
    elif local:
        noter("usage", "local", local)

    materiaux = [nom for nom, motif in MATERIAUX.items() if re.search(motif, note, re.IGNORECASE)]
    if materiaux:
        faits["materiaux"] = materiaux

    # Les doutes écrits par Bruno lui-même : « (?? demander kpro) », « M. ??? »
    doutes = [ligne.strip() for ligne in note.splitlines() if "?" in ligne and ligne.strip()]
    if doutes:
        faits["doutes_dans_la_note"] = doutes

    faits["ouvrages"] = quantites(note)
    faits["recapitulatif"] = recapitulatif(note)
    faits["materiaux_par_ouvrage"] = materiaux_par_ouvrage(note)
    faits["contraintes"] = contraintes(faits)
    faits["extraits"] = extraits
    return faits


def contraintes(faits):
    """Les codes de contrainte de chantier du graphe (nœuds ContrainteChantier) déclenchés.

    Seules les informations explicites comptent : « dépose ok » ne suffit pas pour une dépose totale.
    """
    codes = []
    if faits.get("ascenseur") is False and (faits.get("etage") or 0) >= 2:
        codes.append("ETAGE_SANS_ASCENSEUR")
    if faits.get("depose") == "totale":
        codes.append("DEPOSE_TOTALE")
    if faits.get("hyper_centre"):
        codes.append("HYPER_CENTRE")
    return codes


def faits_pour_claude(faits):
    """Les faits sûrs, en phrases courtes, à donner à Claude avec la note."""
    lignes = []
    if "annee_construction" in faits:
        lignes.append(f"Bâtiment construit en {faits['annee_construction']} "
                      f"({faits['age_batiment_annees']} ans).")
    if "usage" in faits:
        lignes.append(f"Usage repéré : {faits['usage']}.")
    for type_, ligne in faits.get("ouvrages", {}).items():
        quantite = ligne["quantite"] if ligne["quantite"] is not None else "quantité non écrite"
        lignes.append(f"Ouvrage cité : {type_.replace('_', ' ')} ({quantite}).")
    if "etage" in faits:
        lignes.append(f"Étage : {faits['etage']}.")
    if faits.get("ascenseur") is False:
        lignes.append("Sans ascenseur.")
    return lignes


# Mots d'un nom de client qui ne l'identifient pas : civilités, formes juridiques, articles
_MOTS_VIDES = {"m", "mme", "mr", "mlle", "madame", "monsieur", "mademoiselle", "et", "sci", "sarl", "sas", "eurl", "copro",
               "mairie", "de", "du", "des", "la", "le", "les", "l", "d"}
# Premiers mots d'une note qui ne sont pas un nom
_PAS_UN_NOM = {"visite", "rdv", "chantier", "client", "cliente", "appel", "note", "devis",
               "alors", "bon", "bonjour", "donc", "euh", "ok", "ce", "c", "il", "elle", "on"}


def _nom_proche(mot, nom_client):
    """« Paspier » est proche de « Mme Pasquier » : une ou deux lettres changent."""
    cible = "".join(_mots(mot))
    return len(cible) >= 4 and any(
        0.8 <= SequenceMatcher(None, cible, m).ratio() < 1  # identique : déjà vu par la recherche exacte
        for m in _mots(nom_client) if m not in _MOTS_VIDES and len(m) >= 4
    )


def _mots(texte):
    sans_accents = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", sans_accents.casefold())


def client(note, clients):
    """Retrouve le client de la note parmi les clients connus en base.

    Un client est reconnu si tous les mots qui l'identifient sont dans la note :
    « SCI Les Tilleuls » est reconnu par « Tilleuls », « M. et Mme Gaudin » par « Gaudin ».
    Sinon, le premier nom propre de la note est proposé comme nouveau client, à confirmer.
    """
    mots_note = set(_mots(note))
    trouves = []
    for c in clients:
        identifiants = [m for m in _mots(c["nom"]) if m not in _MOTS_VIDES]
        if identifiants and all(m in mots_note for m in identifiants):
            trouves.append({"id": c["id"], "nom": c["nom"]})

    if len(trouves) == 1:
        return {**trouves[0], "connu": True, "candidats": []}
    if len(trouves) > 1:
        return {"id": None, "nom": None, "connu": False, "candidats": [t["nom"] for t in trouves]}

    # Nom mal écrit (dictée, faute de frappe) : « Pascuie » est proche de « Mme Pasquier »
    for mot in re.findall(r"\b[A-ZÀ-Ý][\w'-]+", note):
        if _mots(mot) and _mots(mot)[0] not in _MOTS_VIDES | _PAS_UN_NOM:
            proches = [c["nom"] for c in clients if _nom_proche(mot, c["nom"])]
            if proches:
                return {"id": None, "nom": mot, "connu": False, "candidats": proches}

    # Nouveau client : le premier mot à majuscule de la première ligne utile
    for ligne in note.splitlines():
        if ligne.strip() and not ligne.lstrip().startswith("["):
            for nom in re.findall(r"\b[A-ZÀ-Ý][\w'-]+(?:\s+[A-ZÀ-Ý][\w'-]+)*", ligne):
                if _mots(nom) and _mots(nom)[0] not in _MOTS_VIDES | _PAS_UN_NOM:
                    return {"id": None, "nom": nom, "connu": False, "candidats": []}
            break
    return {"id": None, "nom": None, "connu": False, "candidats": []}


def main(chemins):
    for chemin in chemins:
        note = Path(chemin).read_text(encoding="utf-8")
        print(f"===== {Path(chemin).name}")
        print(json.dumps(extraire(note), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
