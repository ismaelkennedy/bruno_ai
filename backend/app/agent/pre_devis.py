import json
from backend.app.rag.rag import demander, lire

def pre_devis(note):
    produits = lire("MATCH (p:Produit) RETURN p.ref AS ref, p.nom AS nom")
    brut = demander(f"Produits : {produits}\nNote : {note}\n"
        'Réponds seulement en JSON : {"age": null, "usage": "logement ou local", '
        '"lignes": [{"ref": "", "quantite": 1}], "questions": []}. '
        "N'invente rien : si une info manque, ajoute une question.")
    info = json.loads(brut[brut.find("{"):brut.rfind("}") + 1])

    lignes = []
    for l in info["lignes"]:
        res = lire("""
            MATCH (p:Produit {ref:$ref})
            OPTIONAL MATCH (p)-[:DE_FAMILLE]->()<-[:S_APPLIQUE_A]-(r:Regle)
              WHERE p.uw <= r.seuil
            RETURN p.nom AS nom, p.prix AS prix, r.code AS regle, r.tva AS tva""",
            ref=l["ref"])
        if not res:
            info["questions"].append(f"Produit introuvable : {l['ref']}")
            continue
        p = res[0]
        if info["age"] is None:
            tva, source = None, None
        elif info["usage"] != "logement" or info["age"] < 2:
            tva, source = 20, None
        elif p["regle"]:
            tva, source = p["tva"], p["regle"]
        else:
            tva, source = 10, None
        lignes.append({"ref": l["ref"], "designation": p["nom"],
            "quantite": l["quantite"], "prix_unitaire": p["prix"],
            "total_ht": round(p["prix"] * l["quantite"], 2),
            "tva": tva, "source_tva": source})

    return {"statut": "brouillon", "lignes": lignes, "questions": info["questions"]}

if __name__ == "__main__":
    note = "Maison de 1978. Une baie coulissante alu 240."
    print(json.dumps(pre_devis(note), indent=2, ensure_ascii=False))