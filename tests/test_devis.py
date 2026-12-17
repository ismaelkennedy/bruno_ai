"""Vérifie les règles de nettoyage du suivi des devis."""
from datetime import date, datetime

import pandas as pd
import pytest

import devis


@pytest.mark.parametrize("ecrit, attendu", [
    ("D2026-001", "D2026-001"), ("D4", "D2026-004"), ("2026/7", "D2026-007"),
])
def test_numero(ecrit, attendu):
    assert devis.nettoyer_numero(ecrit) == attendu


@pytest.mark.parametrize("ecrit, attendu", [
    ("11/10", date(2026, 10, 11)), ("17-10-26", date(2026, 10, 17)),
    ("17/02/2026", date(2026, 2, 17)), (datetime(2026, 3, 5), date(2026, 3, 5)),
])
def test_date(ecrit, attendu):
    assert devis.nettoyer_date(ecrit) == attendu


@pytest.mark.parametrize("ecrit, attendu", [
    (7920, 7920), ("8 330€", 8330), ("~2150", 2150), ("1 250,50 €", 1250.5),
])
def test_montant(ecrit, attendu):
    assert devis.nettoyer_montant(ecrit) == attendu


@pytest.mark.parametrize("ecrit, attendu", [
    ("5,5 RGE", 5.5), ("5.5%", 5.5), ("10%", 10), (20, 20), ("?", None), (None, None),
])
def test_tva(ecrit, attendu):
    assert devis.nettoyer_tva(ecrit) == attendu


@pytest.mark.parametrize("statut, relance, attendu", [
    ("SIGNE", None, "signé"), ("ok", None, "signé"),
    ("perdu", None, "refusé"), ("à refaire", None, "refusé"),
    ("envoyé", None, "envoyé"), ("envoyé", "oui", "relancé"),
    ("en attente", None, "à compléter"),
    (None, "x", "relancé"), (None, None, "inconnu"), ("mot nouveau", None, "inconnu"),
])
def test_statut(statut, relance, attendu):
    assert devis.nettoyer_statut(statut, relance) == attendu


def test_un_client_garde_un_seul_nom():
    noms = devis.nettoyer_clients(pd.Series(["MME PASQUIER", "Mme Pasquier"]))
    assert noms == ["Mme Pasquier", "Mme Pasquier"]
