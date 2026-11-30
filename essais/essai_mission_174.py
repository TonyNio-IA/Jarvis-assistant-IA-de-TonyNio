# -*- coding: utf-8 -*-
"""Essai des missions en autonomie (jarvis_mission.py, 1.74) : sans Claude, sans micro, sans quota, dans un dossier jetable.
Claude et la voix sont remplacés par de faux appels ; les fichiers personnels du vrai Jarvis ne sont jamais touchés."""
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_mission as M  # noqa: E402

M._base_forcee = tempfile.mkdtemp(prefix="essai_mission_")
M.SYNCHRONE = True

ok = ko = 0
echecs = []


def verifier(nom, condition, detail=""):
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        echecs.append(f"{nom} {detail}")


dits = []
appels = []
scenario = {"plan": '["Lister les fichiers", "Les trier par type", "Ranger dans des dossiers", "Faire le bilan"]',
            "etapes": []}


def faux_claude(demande, delai=300, outils=None):
    appels.append((demande, outils))
    if demande.startswith("Découpe"):
        return scenario["plan"], False
    if scenario["etapes"]:
        return scenario["etapes"].pop(0)
    return "Fait.", False


M._claude = faux_claude
M._dire = lambda texte: dits.append(texte)
M._arreter_claude = lambda: dits.append("<<arrêt claude>>")


def repartir():
    M.effacer()
    dits.clear()
    appels.clear()
    scenario["plan"] = '["Lister les fichiers", "Les trier par type", "Ranger dans des dossiers", "Faire le bilan"]'
    scenario["etapes"] = []


def demander(phrase):
    """Renvoie (réponse, action de confirmation prévue)."""
    prevu = []
    r = M.commande(phrase, prevu.append)
    return r, (prevu[0] if prevu else None)


# --- 1. toutes les façons de lancer une mission
LANCER = ["mission range mon dossier téléchargements", "Mission : range mon dossier téléchargements",
          "Jarvis, mission : range mon dossier téléchargements", "lance une mission pour ranger mon dossier téléchargements",
          "lance la mission de ranger mon dossier téléchargements", "occupe-toi de ranger mon dossier téléchargements",
          "occupe toi de ranger mon dossier téléchargements", "charge-toi de ranger mon dossier téléchargements",
          "prends en charge le rangement de mon dossier téléchargements", "en autonomie, range mon dossier téléchargements",
          "travaille en autonomie sur le rangement de mon dossier téléchargements",
          "fais ça en autonomie : range mon dossier téléchargements", "je te confie la mission de ranger mes téléchargements",
          "Jarvis occupe-toi de ranger mon dossier téléchargements s'il te plaît"]
for phrase in LANCER:
    repartir()
    r, action = demander(phrase)
    verifier("lancer : " + phrase, r and "Dis oui" in r and callable(action) and "Étape 1" in r, str(r))
    d = M._lire()
    verifier("lancer : état plan " + phrase, d and d["etat"] == "plan" and len(d["etapes"]) == 4)

# --- 2. des phrases qui ne sont PAS une mission : Jarvis ne doit pas y toucher
PAS_UNE_MISSION = ["quelle est l'autonomie de la batterie", "mets mission impossible sur netflix",
                   "occupe-toi de la musique", "occupe-toi de ça", "ouvre le navigateur", "mission impossible",
                   "fais-moi un compte rendu", "quel temps fait-il", "range ça", "en autonomie", "mission",
                   "combien d'autonomie il me reste", "éteins l'ordinateur", "lance la musique"]
for phrase in PAS_UNE_MISSION:
    repartir()
    r, action = demander(phrase)
    verifier("hors mission : " + phrase, r is None and not appels, str(r))

# --- 3. déroulement complet : plan → oui → quatre étapes → compte rendu
repartir()
r, action = demander("mission range mon dossier téléchargements")
verifier("plan lu avec les 4 étapes", all(f"Étape {k}" in r for k in (1, 2, 3, 4)) and "sensibles" in r, r)
verifier("plan : Claude sans outil agissant", appels[0][1] == "Read", str(appels[0][1]))
verifier("rien n'est lancé avant le oui", len(appels) == 1)
scenario["etapes"] = [("J'ai listé 120 fichiers.", False), ("Triés en 5 types.", False),
                      ("Rangés dans 5 dossiers.", False), ("Bilan : tout est rangé.", False)]
r = action()
verifier("lancement : réponse", "C'est parti" in r, r)
d = M._lire()
verifier("mission terminée", d["etat"] == "terminee" and d["i"] == 4 and len(d["resultats"]) == 4, str(d))
verifier("compte rendu dit", dits and dits[-1].startswith(("Mission terminée", "Mission exécutée")) and "Étape 4" in dits[-1], str(dits))
verifier("rapport écrit", os.path.exists(os.path.join(M._base_forcee, "mission_rapport.txt")))
verifier("chaque étape reçoit son numéro et ce qui est déjà fait",
         "étape 2 sur 4" in appels[2][0] and "J'ai listé 120 fichiers." in appels[2][0], appels[2][0][:200])
verifier("étape : outils habituels (pas de restriction)", appels[1][1] is None)
for phrase in ["fais-moi le compte rendu de la mission", "donne-moi le bilan de la mission", "compte rendu de la mission",
               "quel est le résultat de la mission", "fais-moi un compte rendu"]:
    r, _ = demander(phrase)
    verifier("rapport : " + phrase, r and ("Mission terminée" in r or "Mission exécutée" in r) and "Étape 1" in r, str(r))
for phrase in ["où en est la mission", "où en est la mission ?", "et la mission, ça avance ?", "où en es-tu de la mission",
               "donne-moi l'état de la mission"]:
    r, _ = demander(phrase)
    verifier("état terminée : " + phrase, r and ("terminée" in r or "exécutée" in r), str(r))

# --- 4. une étape bloquée : pause, puis reprise après autorisation
repartir()
r, action = demander("mission range mon dossier téléchargements")
scenario["etapes"] = [("J'ai listé les fichiers.", False), ("BLOQUÉ : la suppression est interdite.", False)]
action()
d = M._lire()
verifier("pause à l'étape 2", d["etat"] == "pause" and d["i"] == 1, str(d))
verifier("pause annoncée", dits and "oui, j'autorise" in dits[-1] and "étape 2 sur 4" in dits[-1], str(dits))
for phrase in ["où en est la mission", "et la mission ?"]:
    r, _ = demander(phrase)
    verifier("état en pause : " + phrase, r and "en pause" in r and "reprends la mission" in r, str(r))
r, _ = demander("lance une mission pour nettoyer mon bureau")
verifier("une seule mission à la fois", r and "déjà en cours" in r, str(r))
scenario["etapes"] = [("Rangés.", False), ("Bilan fait.", False)]
r, _ = demander("reprends la mission")
d = M._lire()
verifier("reprise : terminée", "Je reprends" in r and d["etat"] == "terminee" and d["i"] == 4, str((r, d)))
verifier("reprise : l'étape bloquée est refaite (étape 2)", any("étape 2 sur 4" in a[0] for a in appels[2:]))
for phrase in ["continue la mission", "relance la mission", "reprends la mission"]:
    r, _ = demander(phrase)
    verifier("reprise sans pause : " + phrase, r == "Aucune mission en pause.", str(r))

# --- 5. Claude ne répond pas : pause, jamais d'invention
repartir()
r, action = demander("mission range mon dossier téléchargements")
scenario["etapes"] = [("Claude ne m'a pas répondu.", True)]
action()
d = M._lire()
verifier("erreur Claude : pause", d["etat"] == "pause" and d["i"] == 0 and not d["resultats"], str(d))
verifier("erreur Claude : annoncée", dits and "reprends la mission" in dits[-1], str(dits))

# --- 6. arrêter
for phrase in ["arrête la mission", "annule la mission", "stoppe la mission", "abandonne la mission"]:
    repartir()
    demander("mission range mon dossier téléchargements")
    r, _ = demander(phrase)
    verifier("annuler un plan : " + phrase, r and "annule" in r and M._lire()["etat"] == "annulee", str(r))
repartir()
r, action = demander("mission range mon dossier téléchargements")
scenario["etapes"] = [("Étape un faite.", False), ("BLOQUÉ : envoi interdit.", False)]
action()
r, _ = demander("arrête la mission")
d = M._lire()
verifier("arrêt en pause", r == "La mission est arrêtée." and d["etat"] == "arretee", str((r, d)))
verifier("arrêt : Claude coupé", "<<arrêt claude>>" in dits)
r, _ = demander("arrête la mission")
verifier("arrêt sans mission", r == "Aucune mission en cours.", str(r))

# --- 7. arrêt demandé PENDANT une étape
repartir()
r, action = demander("mission range mon dossier téléchargements")
etat_appel = {"n": 0}


def claude_qui_se_fait_arreter(demande, delai=300, outils=None):
    if demande.startswith("Découpe"):
        return scenario["plan"], False
    etat_appel["n"] += 1
    if etat_appel["n"] == 2:
        M.commande("arrête la mission")
    return "Fait.", False


M._claude = claude_qui_se_fait_arreter
action()
d = M._lire()
verifier("arrêt pendant l'étape 2 : s'arrête là", d["etat"] == "arretee" and d["i"] < 4, str(d))
M._claude = faux_claude

# --- 8. mise en pause à la demande
repartir()
r, action = demander("mission range mon dossier téléchargements")
etat_appel["n"] = 0


def claude_qui_se_fait_pauser(demande, delai=300, outils=None):
    if demande.startswith("Découpe"):
        return scenario["plan"], False
    etat_appel["n"] += 1
    if etat_appel["n"] == 2:
        M.commande("mets la mission en pause")
    return "Fait.", False


M._claude = claude_qui_se_fait_pauser
action()
d = M._lire()
verifier("pause demandée : pause et non arrêt", d["etat"] == "pause" and d["i"] in (1, 2), str(d))
M._claude = faux_claude

# --- 9. lecture du plan de Claude : formats variés
verifier("plan JSON", M._lire_plan('["a bcd", "e fgh"]') == ["a bcd", "e fgh"])
verifier("plan JSON entouré de texte", M._lire_plan('Voici :\n```json\n["Ouvrir le dossier", "Trier"]\n```') == ["Ouvrir le dossier", "Trier"])
verifier("plan en liste numérotée", M._lire_plan("1. Ouvrir le dossier\n2) Trier les fichiers\n- Faire le bilan") ==
         ["Ouvrir le dossier", "Trier les fichiers", "Faire le bilan"])
verifier("plan limité à 6 étapes", len(M._lire_plan(json.dumps([f"étape numéro {k}" for k in range(10)]))) == 6)
verifier("plan vide", M._lire_plan("désolé, je ne sais pas") == [] and M._lire_plan("") == [] and M._lire_plan(None) == [])
repartir()
scenario["plan"] = "Je ne sais pas."
r, action = demander("mission range mon dossier téléchargements")
verifier("plan incompréhensible : rien n'est lancé", "pas compris" in r and action is None and M._lire() is None, str(r))
repartir()
M._claude = lambda demande, delai=300, outils=None: ("Claude ne m'a pas répondu.", True)
r, action = demander("mission range mon dossier téléchargements")
verifier("Claude absent au moment du plan", "Claude ne m'a pas répondu" in r and action is None, str(r))
M._claude = faux_claude

# --- 10. plan non confirmé : oublié après 10 minutes ; mission interrompue par un redémarrage : en pause, jamais relancée
repartir()
demander("mission range mon dossier téléchargements")
d = M._lire()
d["cree"] -= 700
M._ecrire(d)
verifier("plan périmé", M.etat()["etat"] == "annulee")
r, _ = M._lancer(), None
verifier("plan périmé : « oui » ne lance rien", "plus de plan" in r and not [a for a in appels if not a[0].startswith("Découpe")], r)
repartir()
M._fil = None                      # Jarvis vient de redémarrer : plus aucun fil de mission
M._ecrire({"objectif": "ranger", "etapes": ["a", "b"], "resultats": ["x"], "i": 1, "etat": "en cours", "cree": 0})
d = M.etat()
verifier("redémarrage : en pause", d["etat"] == "pause" and "redémarré" in d["raison"], str(d))
verifier("redémarrage : rien ne repart seul", not appels)

# --- 11. fichier personnel : jamais dans le dossier de Jarvis pendant l'essai
verifier("essai : dossier jetable", M._base_forcee != RACINE and M._base_forcee in M._fichier())
verifier("essai : vrai mission.json intact", not os.path.exists(os.path.join(RACINE, "mission.json")))

print(f"Mission : {ok} bons, {ko} échecs")
for e in echecs:
    print("ÉCHEC :", e)
sys.exit(1 if ko else 0)
