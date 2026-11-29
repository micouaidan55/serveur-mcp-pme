"""Résultats de workers écrits à la main, au format du contrat (pour les tests du rendu et du serveur)."""

FACTURE = {"verdict": "anomalie", "explication": "La TVA ne correspond pas au taux annoncé.",
           "anomalies": [{"code": "tva_incoherente", "message": "TVA 18,00 € au lieu de 20,00 €"}],
           "facture": {"fournisseur": "TechNet", "client": "Atelier Lumière SAS", "numero": "TN-2026-118",
                       "date": "2026-10-01", "echeance": "2026-10-31", "ht": "100.00", "tva": "18.00",
                       "ttc": "118.00", "devise": "EUR"}}

EMAILS = {"emails": [
    {"fichier": "18_fact_technet_tva.eml", "de": "TechNet <compta@technet.fr>", "objet": "Facture octobre",
     "statut": "a_verifier", "categorie": "facture", "urgence": "normale", "resume": "Facture d'octobre jointe.",
     "risque_fraude": "aucun", "raison_fraude": "", "signaux": [],
     "factures": [{"fichier": "facture.pdf", "statut": "anomalie", "explication": "TVA incohérente"}],
     "brouillon": None, "apercu_brouillon": None, "note": None, "erreur": None},
    {"fichier": "41_fraude_rib_sosie.eml", "de": "Dupont <contact@imprimerie-dupont.co>", "objet": "Nouveau RIB",
     "statut": "fraude", "categorie": "information", "urgence": "haute", "resume": "Demande de changement de RIB.",
     "risque_fraude": "eleve", "raison_fraude": "Domaine sosie d'un client connu.",
     "signaux": ["Domaine proche de imprimerie-dupont.fr"], "factures": [], "brouillon": None,
     "apercu_brouillon": None, "note": None, "erreur": None},
    {"fichier": "chef_atelier_pause.eml", "de": "Karim Benali <k.benali@atelier-lumiere.fr>",
     "objet": "Question pause magasinier", "statut": "brouillon_pret", "categorie": "information",
     "urgence": "normale", "resume": "Le magasinier a-t-il droit à une pause après 6 h ?", "risque_fraude": "aucun",
     "raison_fraude": "", "signaux": [], "factures": [], "brouillon": "/e/brouillons/chef_atelier_pause.txt",
     "apercu_brouillon": "Bonjour Karim, …", "note": None, "erreur": None},
    {"fichier": "reponse_1_promesse_date.eml", "de": "Julien Roche <julien@bistrot-saint-paul.fr>",
     "objet": "Re: Relance facture AL-2026-104 [Réf. R-00002]", "statut": "a_ignorer", "categorie": None,
     "urgence": None, "resume": None, "risque_fraude": None, "raison_fraude": None, "signaux": [], "factures": [],
     "brouillon": None, "apercu_brouillon": None, "note": "Réponse à une relance, laissée à agent-relances.",
     "erreur": None},
]}

RELANCES = {"relances": [
    {"client": "Bistrot Saint-Paul", "palier": "Relance ferme", "ton": "neutre",
     "factures": [{"numero": "AL-2026-104", "montant": "1250.00", "jours_retard": 21}],
     "objet": "Relance facture AL-2026-104", "apercu": "Bonjour Julien, …", "source": "modele", "problemes": []},
], "fiches_manquantes": ["Studio Cohen"], "a_un_humain": [{"numero": "AL-2026-088", "client": "Boulangerie Faure",
                                                           "montant": "1540.00"}]}

REPONSES = {"reponses": [
    {"de": "julien@bistrot-saint-paul.fr", "objet": "Re: Relance [Réf. R-00002]", "intention": "promesse_date",
     "action_proposee": "report", "resume": "Paiement promis le 30 octobre.", "suspecte": False,
     "statut": "a_traiter"},
    {"de": "compta@boulangerie-faure.com", "objet": "Re: Dernier rappel", "intention": "autre",
     "action_proposee": "humain", "resume": "Demande de changement de RIB.", "suspecte": True,
     "statut": "a_traiter"},
]}

RH = {"texte": "Oui : dès 6 h de travail, le salarié a droit à une pause d'au moins 20 minutes consécutives.",
      "refus": False, "raison_refus": None,
      "citations": [{"source": "CT:L3121-16", "extrait": "Dès que le temps de travail quotidien atteint six heures"}],
      "modele": "claude-sonnet-5-5"}
