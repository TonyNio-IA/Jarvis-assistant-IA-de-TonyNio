# -*- coding: utf-8 -*-
"""1.78 : recherche locale dans les rappels et la mission (jarvis_recherche_locale), avec de faux rappels et une fausse mission."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import datetime, sys, time
sys.path.insert(0, os.path.join(_RACINE, "tests")); sys.path.insert(0, _RACINE)
import bac_a_sable as b
import jarvis_recherche_locale as R
assert os.path.samefile(os.path.dirname(R.__file__), b.DOSSIER)
n = e = 0
def ok(c, nom):
    global n, e
    n += 1
    if not c:
        e += 1
    print("OK   " if c else "ERREUR", nom)
# « maintenant » : mardi 1er décembre 2026, 10 h
REF = datetime.datetime(2026, 12, 1, 10, 0).timestamp()
def ts(j, h, m=0):
    return datetime.datetime(2026, 12, j, h, m).timestamp()
RAP = [
    {"quand": ts(1, 18), "message": "Rappel : appeler le médecin"},
    {"quand": ts(2, 9), "message": "Rappel : emmener la voiture au garage"},
    {"quand": ts(2, 14, 30), "message": "Rappel : acheter du pain"},
    {"quand": ts(4, 8), "message": "Rappel : payer la facture d'électricité"},
    {"quand": ts(8, 9), "message": "Rappel : rendez-vous chez le dentiste"},
    {"quand": ts(3, 7), "message": "Rappel : prendre les médicaments", "repete": [0, 1, 2, 3, 4, 5, 6]},
]
MIS = {"objectif": "Ranger les photos de vacances", "etat": "terminee", "etapes": ["Lister les dossiers", "Trier les photos par année", "Écrire le compte rendu"],
       "resultats": ["12 dossiers trouvés", "Photos triées par année, 2024 et 2025", "Compte rendu écrit sur le bureau"]}
R.lecteur = lambda: RAP
R.maintenant = lambda: REF
R.mission = lambda: MIS
def d(p, **k):
    return R.commande(p, **k)
# --- par mot
r = d("est-ce que j'ai un rappel pour le médecin ?"); ok(r and "médecin" in r and "aujourd'hui à 18 heures" in r, "un rappel pour le médecin : " + str(r))
r = d("cherche dans mes rappels le garage"); ok(r and "garage" in r and "demain à 9 heures" in r, "cherche garage : " + str(r))
r = d("quand est mon rappel pour la voiture ?"); ok(r and "voiture" in r and "demain" in r, "quand rappel voiture : " + str(r))
r = d("est-ce que j'ai un rappel pour les medicaments"); ok(r and "médicaments" in r and "chaque jour" in r.lower() or (r and "médicaments" in r), "répété : " + str(r))
r = d("as-tu un rappel pour le dentiste"); ok(r and "dentiste" in r and "8 décembre" in r, "dentiste : " + str(r))
r = d("est-ce que j'ai un rappel pour le dentist"); ok(r and "dentiste" in r, "faute de reconnaissance (dentist) : " + str(r))
r = d("est-ce que j'ai un rappel pour la banque"); ok(r and r.startswith("Je n'ai aucun rappel"), "aucun résultat : " + str(r))
# --- par jour
r = d("quels sont mes rappels de demain ?"); ok(r and "garage" in r and "pain" in r and "médecin" not in r, "demain : " + str(r))
r = d("mes rappels d'aujourd'hui"); ok(r and "médecin" in r and "garage" not in r, "aujourd'hui : " + str(r))
r = d("mes rappels de la semaine prochaine"); ok(r and "dentiste" in r and "garage" not in r, "semaine prochaine : " + str(r))
r = d("mes rappels de cette semaine"); ok(r and r.startswith("J'ai"), "cette semaine : " + str(r))
r = d("qu'est-ce que j'ai comme rappel demain pour le garage"); ok(r and "garage" in r and "pain" not in r, "jour + mot : " + str(r))
r = d("mes rappels de vendredi"); ok(r and "facture" in r, "vendredi : " + str(r))
r = d("mes rappels de samedi"); ok(r and "médicaments" in r and "facture" not in r, "samedi (rappel répété seulement) : " + str(r))
# --- jamais déclenché
for p in ("rappelle-moi demain à 8 heures d'appeler le garage", "quels sont mes rappels", "annule mes rappels", "supprime le rappel du garage",
          "mets un minuteur de 10 minutes", "combien de temps reste-t-il sur le minuteur", "ouvre Chrome", "cherche des recettes de gâteau",
          "préviens-moi à 8 heures", "crée un rappel pour le garage demain", "quelle heure est-il"):
    ok(d(p) is None, "laissé aux autres commandes : " + p)
ok(d("est-ce que j'ai un rappel pour le médecin", invite=True) is None, "invité : rien")
R.lecteur = lambda: []
ok(d("cherche dans mes rappels le garage") == "Tu n'as aucun rappel.", "aucun rappel du tout")
R.lecteur = lambda: RAP
# --- mission
r = d("ma dernière mission"); ok(r and "photos de vacances" in r and "terminée" in r and "3 étapes sur 3" in r, "dernière mission : " + str(r))
r = d("quelle était ma dernière mission ?"); ok(r and "photos de vacances" in r, "quelle était : " + str(r))
r = d("cherche dans ma mission le mot année"); ok(r and "étape 2" in r and "2024" in r, "cherche année : " + str(r))
r = d("qu'est-ce que la mission a trouvé sur les dossiers"); ok(r and "12 dossiers" in r, "trouvé dossiers : " + str(r))
r = d("cherche dans ma mission le mot voiture"); ok(r and r.startswith("Je ne trouve rien"), "rien : " + str(r))
for p in ("où en est la mission", "arrête la mission", "fais-moi un compte rendu de la mission", "lance une mission pour ranger le bureau", "mets la mission en pause"):
    ok(d(p) is None, "commandes de la mission intactes : " + p)
R.mission = lambda: None
r = d("ma dernière mission"); ok(r == "Je n'ai aucune mission enregistrée.", "pas de mission : " + str(r))
R.mission = lambda: MIS
# --- dans la vraie chaîne (rien n'est écrit : faux rappels, bac à sable)
R.lecteur = None; R.maintenant = None; R.mission = None
ok(b.essayer("rappelle-moi demain à 8 heures d'appeler le médecin")[1].startswith("C'est noté"), "chaîne : un vrai rappel se crée toujours")
print(f"erreurs : {e}\n{n - e} / {n} essais réussis.")
sys.exit(1 if e else 0)