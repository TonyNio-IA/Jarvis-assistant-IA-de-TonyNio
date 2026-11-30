# -*- coding: utf-8 -*-
"""Essai de la vérification indépendante des missions (jarvis_verif_mission.py + jarvis_mission.py, 1.82).
Sans Claude, sans micro, sans quota, dans des dossiers jetables : aucun fichier personnel n'est touché."""
import json
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_mission as M  # noqa: E402
import jarvis_verif_mission as V  # noqa: E402

TMP = tempfile.mkdtemp(prefix="essai_verif_")
M._base_forcee = os.path.join(TMP, "etat")
os.makedirs(M._base_forcee)
M.SYNCHRONE = True
BUREAU = os.path.join(TMP, "Bureau")
os.makedirs(BUREAU)
V.dossiers_forces = {"bureau": BUREAU, "documents": os.path.join(TMP, "Docs"), "utilisateur": TMP}

bons = mauvais = 0
echecs = []


def verifier(nom, condition, detail=""):
    global bons, mauvais
    if condition:
        bons += 1
    else:
        mauvais += 1
        echecs.append(f"{nom} {detail}")


# ---------- 1. le contrôleur lui-même
f1 = os.path.join(BUREAU, "rapport.txt")
open(f1, "w", encoding="utf-8").write("La liste : du lait, du pain.")
os.makedirs(os.path.join(BUREAU, "Vacances"))
for i in range(3):
    open(os.path.join(BUREAU, "Vacances", f"p{i}.jpg"), "w").write("x")
vide = os.path.join(BUREAU, "vide.txt")
open(vide, "w").close()

ok, _ = V.verifier({"type": "fichier_existe", "chemin": "{Bureau}\\rapport.txt"})
verifier("fichier_existe : présent", ok is True)
ok, d = V.verifier({"type": "fichier_existe", "chemin": "{Bureau}\\absent.txt"})
verifier("fichier_existe : absent -> False avec détail", ok is False and "introuvable" in d, d)
verifier("dossier_existe", V.verifier({"type": "dossier_existe", "chemin": "{Bureau}/Vacances"})[0] is True)
verifier("dossier_contient min 3", V.verifier({"type": "dossier_contient", "chemin": "{Bureau}/Vacances", "min": 3})[0] is True)
verifier("dossier_contient min 4 -> False", V.verifier({"type": "dossier_contient", "chemin": "{Bureau}/Vacances", "min": 4})[0] is False)
verifier("dossier_contient avec motif", V.verifier({"type": "dossier_contient", "chemin": "{Bureau}/Vacances", "motif": "*.jpg", "min": 3})[0] is True)
verifier("dossier_contient mauvais motif -> False", V.verifier({"type": "dossier_contient", "chemin": "{Bureau}/Vacances", "motif": "*.png"})[0] is False)
verifier("fichier_non_vide", V.verifier({"type": "fichier_non_vide", "chemin": "{Bureau}/rapport.txt"})[0] is True)
verifier("fichier_non_vide : fichier vide -> False", V.verifier({"type": "fichier_non_vide", "chemin": "{Bureau}/vide.txt"})[0] is False)
verifier("fichier_contient (sans tenir compte des accents/majuscules)", V.verifier({"type": "fichier_contient", "chemin": "{Bureau}/rapport.txt", "texte": "DU LAIT"})[0] is True)
verifier("fichier_contient : texte absent -> False", V.verifier({"type": "fichier_contient", "chemin": "{Bureau}/rapport.txt", "texte": "fromage"})[0] is False)
verifier("absent : n'existe pas -> True", V.verifier({"type": "absent", "chemin": "{Bureau}/brouillon.txt"})[0] is True)
verifier("absent : existe -> False", V.verifier({"type": "absent", "chemin": "{Bureau}/rapport.txt"})[0] is False)
verifier("raccourci {Utilisateur}", V.resoudre("{Utilisateur}\\x") == os.path.normpath(os.path.join(TMP, "x")))
verifier("raccourci en anglais {Desktop}", V.resoudre("{Desktop}\\x") == os.path.normpath(os.path.join(BUREAU, "x")))
verifier("raccourci inconnu -> chemin refusé", V.resoudre("{Inconnu}\\x") is None)
for bizarre in (None, {}, [], "texte", 5, {"type": "n'importe quoi", "chemin": "{Bureau}"}, {"type": "absent"},
                {"type": "fichier_existe", "chemin": ""}, {"type": "fichier_existe", "chemin": "a\x00b"}):
    try:
        r = V.verifier(bizarre)
        verifier("critère bizarre sans erreur : " + repr(bizarre)[:40], r[0] is None, str(r))
    except Exception as e:
        verifier("critère bizarre sans erreur : " + repr(bizarre)[:40], False, str(e))
verifier("nettoyer : type inconnu refusé", V.nettoyer({"type": "supprimer", "chemin": "C:\\"}) is None)
verifier("nettoyer : critère valide gardé", V.nettoyer({"type": "dossier_contient", "chemin": "{Bureau}", "min": "2"})["min"] == 2)
avant = sorted(os.listdir(BUREAU))
for _ in range(3):
    V.verifier({"type": "absent", "chemin": "{Bureau}/rien.txt"})
verifier("lecture seule : rien n'est créé ni supprimé", sorted(os.listdir(BUREAU)) == avant)

# ---------- 2. lecture du plan
plan_json = json.dumps([
    "Lister les photos",
    {"etape": "Ranger dans Vacances", "verification": {"type": "dossier_contient", "chemin": "{Bureau}/Vacances", "min": 3}},
    {"etape": "Écrire la liste", "verification": {"type": "supprimer_tout", "chemin": "C:\\"}},
], ensure_ascii=False)
etapes, verifs = M._lire_plan_verifs(plan_json)
verifier("plan : 3 étapes", len(etapes) == 3, str(etapes))
verifier("plan : un seul critère retenu (le type interdit est écarté)", [bool(v) for v in verifs] == [False, True, False], str(verifs))
etapes, verifs = M._lire_plan_verifs('["Étape une", "Étape deux"]')
verifier("ancien plan de simples phrases accepté", etapes == ["Étape une", "Étape deux"] and verifs == [None, None])
etapes, verifs = M._lire_plan_verifs("1. Première chose\n2. Deuxième chose")
verifier("plan en liste numérotée accepté", len(etapes) == 2 and verifs == [None, None])
verifier("plan vide -> rien", M._lire_plan_verifs("") == ([], []))

# ---------- 3. missions complètes avec faux Claude
dits = []
appels = []
scenario = {"plan": "", "actions": []}


def faux_claude(demande, delai=300, outils=None):
    appels.append(demande)
    if demande.startswith("Découpe"):
        return scenario["plan"], False
    action = scenario["actions"].pop(0) if scenario["actions"] else (lambda: None)
    action()
    return "Fait.", False


M._claude = faux_claude
M._dire = lambda texte: dits.append(texte)
M._arreter_claude = lambda: None


def repartir(plan, actions):
    M.effacer()
    dits.clear()
    appels.clear()
    scenario["plan"], scenario["actions"] = plan, list(actions)


def creer(chemin, contenu="ok"):
    def faire():
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        open(chemin, "w", encoding="utf-8").write(contenu)
    return faire


def lancer(objectif="range mes photos de vacances"):
    prevu = []
    r = M.commande("mission " + objectif, prevu.append)
    if prevu:
        prevu[0]()
    return r


def plan_de(*elements):
    return json.dumps(list(elements), ensure_ascii=False)


# 3a. tout est vérifié -> « terminée et vérifiée »
a = os.path.join(BUREAU, "a.txt")
b = os.path.join(BUREAU, "b.txt")
repartir(plan_de({"etape": "Créer a", "verification": {"type": "fichier_existe", "chemin": a}},
                 {"etape": "Créer b", "verification": {"type": "fichier_existe", "chemin": b}}),
         [creer(a), creer(b)])
r = lancer()
verifier("plan lu : annonce les étapes vérifiées par Jarvis", r and "Je vérifierai moi-même 2 étapes" in r, str(r))
d = M._lire()
verifier("3a : terminée, vérification complète", d["etat"] == "terminee" and d["verification"] == "complete" and d["controles"] == ["ok", "ok"], str(d))
verifier("3a : annonce « terminée et vérifiée »", dits and dits[-1].startswith("Mission terminée et vérifiée"), str(dits))
verifier("3a : le rapport marque chaque étape", M._lire()["rapport"].count("[vérifié par Jarvis]") == 2)

# 3b. Claude dit « fait » mais rien n'existe : une seconde chance, puis pause. JAMAIS « terminée ».
c = os.path.join(BUREAU, "c.txt")
repartir(plan_de({"etape": "Créer c", "verification": {"type": "fichier_existe", "chemin": c}}), [lambda: None, lambda: None])
lancer()
d = M._lire()
verifier("3b : mission en pause, pas terminée", d["etat"] == "pause" and d["i"] == 0 and not d["resultats"], str(d))
verifier("3b : la pause dit pourquoi", "Je ne retrouve pas" in d["raison"] and "c.txt" in d["raison"], d.get("raison", ""))
verifier("3b : annonce honnête, sans « terminée »", dits and "j'ai contrôlé" in dits[-1] and "terminée" not in dits[-1], str(dits))
verifier("3b : Claude a eu une seconde chance avec le résultat du contrôle", len(appels) == 3 and "contrôler moi-même" in appels[-1], str(len(appels)))

# 3c. la seconde chance répare
repartir(plan_de({"etape": "Créer c", "verification": {"type": "fichier_existe", "chemin": c}}), [lambda: None, creer(c)])
os.remove(c) if os.path.exists(c) else None
lancer()
d = M._lire()
verifier("3c : réparé à la seconde chance -> terminée et vérifiée", d["etat"] == "terminee" and d["controles"] == ["ok"], str(d))

# 3d. vérification partielle
e = os.path.join(BUREAU, "e.txt")
repartir(plan_de("Réfléchir au contenu", {"etape": "Créer e", "verification": {"type": "fichier_existe", "chemin": e}}), [lambda: None, creer(e)])
lancer()
d = M._lire()
verifier("3d : partielle", d["etat"] == "terminee" and d["verification"] == "partielle" and d["controles"] == ["nv", "ok"], str(d))
verifier("3d : annonce « exécutée » avec le nombre d'étapes vérifiées", dits and dits[-1].startswith("Mission exécutée") and "1 étape sur 2" in dits[-1], str(dits))
verifier("3d : jamais « terminée et vérifiée » ici", "vérifiée" not in dits[-1].split(".")[0], dits[-1])
verifier("3d : compte rendu parlé honnête", "vérifiée en partie" in M.commande("fais-moi le compte rendu de la mission"), str(M.commande("fais-moi le compte rendu de la mission")))

# 3e. rien de vérifiable
repartir('["Chercher les prix", "Comparer"]', [])
lancer()
d = M._lire()
verifier("3e : aucune vérification", d["etat"] == "terminee" and d["verification"] == "aucune", str(d))
verifier("3e : l'annonce le dit franchement", dits and "rien pu vérifier" in dits[-1] and not dits[-1].startswith("Mission terminée"), str(dits))
verifier("3e : « où en est la mission » ne dit pas « terminée » toute seule", "non vérifiée" in M.commande("où en est la mission"), str(M.commande("où en est la mission")))

# 3f. étape qui doit SUPPRIMER quelque chose
g = os.path.join(BUREAU, "g.txt")
open(g, "w").write("x")
repartir(plan_de({"etape": "Supprimer g", "verification": {"type": "absent", "chemin": g}}), [lambda: os.remove(g)])
lancer()
verifier("3f : suppression vérifiée", M._lire()["controles"] == ["ok"], str(M._lire()))

# 3g. ancienne mission sans critères (fichier d'avant la 1.82) : aucune erreur
M.effacer()
M._ecrire({"objectif": "ancienne", "etapes": ["a", "b"], "resultats": ["x"], "i": 1, "etat": "pause", "cree": 0, "raison": "test"})
dits.clear()
scenario["actions"] = []
r = M.commande("reprends la mission")
d = M._lire()
verifier("3g : ancienne mission reprise sans erreur", d["etat"] == "terminee" and d["verification"] == "aucune", str(d))

# 3h. le fichier de compte rendu garde la trace
rapport = open(os.path.join(M._base_forcee, "mission_rapport.txt"), encoding="utf-8").read()
verifier("3h : le fichier de compte rendu indique la vérification", "Vérification par Jarvis : aucune" in rapport, rapport[:120])

print(f"Vérification des missions : {bons} bons, {mauvais} échecs")
for x in echecs:
    print("ÉCHEC :", x)
sys.exit(1 if mauvais else 0)

