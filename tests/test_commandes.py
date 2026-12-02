from datetime import datetime, timedelta
from pathlib import Path

import pytest

from serveur_mcp_pme.commandes import ErreurCommande, Ligne, chercher, confirmer, creer_base, jeton, lister, preparer

T0 = datetime(2026, 10, 15, 9, 0)
CATALOGUE = Path(__file__).resolve().parents[1] / "demo" / "catalogue.json"


@pytest.fixture
def base(tmp_path):
    chemin = tmp_path / "commandes.db"
    creer_base(chemin, CATALOGUE)
    return chemin


def test_preparer_calcule_totaux(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    art = chercher(base, "DOU-E27")[0]
    assert b.total_ht == round(20 * art["prix_ht"], 2)
    assert b.total_ttc == round(b.total_ht * 1.20, 2)
    assert b.expire == T0 + timedelta(minutes=10)
    assert b.fournisseur == art["fournisseur"]
    assert b.lignes[0]["total_ht"] == b.total_ht


def test_reference_inconnue_refusee(base):
    with pytest.raises(ErreurCommande):
        preparer(base, [Ligne("XXX", 1)], T0)


@pytest.mark.parametrize("quantite", [0, -3, 1001])
def test_quantite_hors_bornes_refusee(base, quantite):
    with pytest.raises(ErreurCommande):
        preparer(base, [Ligne("DOU-E27", quantite)], T0)


def test_plusieurs_fournisseurs_refuses(base):
    with pytest.raises(ErreurCommande):
        preparer(base, [Ligne("DOU-E27", 1), Ligne("VER-SOUF-A", 1)], T0)


def test_confirmer_avec_bon_jeton(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    c = confirmer(base, b.id, jeton("s", b.id), "s", T0 + timedelta(minutes=1))
    assert c["statut"] == "a_transmettre" and c["numero"] == "CMD-2026-0001"
    assert len(lister(base)) == 1


def test_mauvais_jeton_refuse(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    with pytest.raises(ErreurCommande):
        confirmer(base, b.id, jeton("autre", b.id), "s", T0)
    assert lister(base) == []


def test_jeton_absent_refuse_si_secret(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    with pytest.raises(ErreurCommande):
        confirmer(base, b.id, None, "s", T0)
    assert lister(base) == []


def test_sans_secret_pas_de_jeton_exige(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    assert confirmer(base, b.id, None, None, T0)["statut"] == "a_transmettre"


def test_brouillon_expire_refuse(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    with pytest.raises(ErreurCommande):
        confirmer(base, b.id, jeton("s", b.id), "s", T0 + timedelta(minutes=10, seconds=1))
    confirmer(base, preparer(base, [Ligne("DOU-E27", 1)], T0).id, None, None, T0 + timedelta(minutes=10))


def test_brouillon_inconnu_refuse(base):
    with pytest.raises(ErreurCommande):
        confirmer(base, "nimporte", None, None, T0)


def test_double_confirmation_refusee(base):
    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    confirmer(base, b.id, jeton("s", b.id), "s", T0)
    with pytest.raises(ErreurCommande):
        confirmer(base, b.id, jeton("s", b.id), "s", T0)
    assert len(lister(base)) == 1


def test_nouveau_brouillon_annule_le_precedent(base):
    b1 = preparer(base, [Ligne("DOU-E27", 20)], T0)
    preparer(base, [Ligne("DOU-E14", 5)], T0)
    with pytest.raises(ErreurCommande):
        confirmer(base, b1.id, jeton("s", b1.id), "s", T0)


def test_numeros_croissants_et_liste_recente_d_abord(base):
    for i in range(2):
        b = preparer(base, [Ligne("DOU-E27", 1)], T0)
        confirmer(base, b.id, None, None, T0 + timedelta(minutes=i))
    assert [c["numero"] for c in lister(base)] == ["CMD-2026-0002", "CMD-2026-0001"]


def test_chercher_sans_accents(base):
    assert chercher(base, "verre souffle")
    assert chercher(base, "DOUILLE e27")
    assert len(chercher(base, "led", limite=3)) == 3
    assert chercher(base, "zzzz") == []


def test_deux_confirmations_simultanees_une_seule_enregistree(base, monkeypatch):
    # Claude Desktop exécute les outils dans des fils : deux confirmations lisent le brouillon
    # « ouvert » en même temps, puis écrivent. Une seule doit passer.
    import hmac as hmac_module
    import threading

    from serveur_mcp_pme import commandes

    b = preparer(base, [Ligne("DOU-E27", 20)], T0)
    rendez_vous = threading.Barrier(2, timeout=5)
    vrai_compare = hmac_module.compare_digest

    def compare_apres_rendez_vous(a, b_):
        rendez_vous.wait()  # les deux fils ont lu le statut avant que l'un d'eux n'écrive
        return vrai_compare(a, b_)

    monkeypatch.setattr(commandes.hmac, "compare_digest", compare_apres_rendez_vous)
    resultats: list = []

    def confirmer_dans_un_fil():
        try:
            resultats.append(confirmer(base, b.id, jeton("s", b.id), "s", T0 + timedelta(minutes=1)))
        except ErreurCommande as e:
            resultats.append(e)

    fils = [threading.Thread(target=confirmer_dans_un_fil) for _ in range(2)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(10)
    assert len(lister(base)) == 1
    assert sum(isinstance(r, ErreurCommande) for r in resultats) == 1
    assert sum(isinstance(r, dict) for r in resultats) == 1
