# -*- coding: utf-8 -*-
"""15/12/2026 - rappels.json partagé par Jarvis et la tâche de secours de Windows (jarvis_fichier_partage).
Deux programmes qui écrivent en même temps : aucun rappel perdu. Fichier abîmé : mis de côté, jamais pris pour « aucun
rappel ». Erreur de lecture : Jarvis dit qu'il n'a pas pu, rien n'est effacé. Tâche de secours : affiche le rappel une
seule fois, reprogramme un rappel répété, ne fait rien si Jarvis l'a déjà dit. Tout se passe dans un dossier provisoire :
les vrais rappels et le Planificateur de tâches ne sont jamais touchés."""
import glob, json, os, subprocess, sys, tempfile, textwrap, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_fichier_partage as FP
import jarvis_commandes as C
import jarvis_rappels_windows as RW

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


D = tempfile.mkdtemp(prefix="essai_rappels_")
import jarvis_incidents                       # le carnet des incidents va dans le dossier provisoire, pas le vrai
jarvis_incidents._chemin = lambda: os.path.join(D, "incidents.json")
jarvis_incidents._incidents = None
F = os.path.join(D, "rappels.json")
C.FICHIER_RAPPELS = RW.FICHIER_RAPPELS = F
RW._actif = False                                   # jamais de vraie tâche Windows
RW.creer = lambda r: True
RW.supprimer = lambda ident: True
RW.jarvis_en_vie = lambda: False


def lire():
    return json.load(open(F, encoding="utf-8")) if os.path.exists(F) else []


# --- 1. deux programmes en même temps : Jarvis ajoute, un autre programme (comme la tâche Windows) réécrit
autre = textwrap.dedent(f"""
    import sys, time
    sys.path.insert(0, {RACINE!r})
    import jarvis_fichier_partage as FP
    F = {F!r}
    for i in range(40):
        with FP.verrou(F):
            l = FP.lire_liste(F)
            time.sleep(0.005)                       # lire, réfléchir, réécrire : la fenêtre où l'on perdait des rappels
            l.append({{"quand": 4e9 + i, "message": "W" + str(i)}})
            FP.ecrire_liste(F, l)
""")
p = subprocess.Popen([sys.executable, "-c", autre])
for i in range(40):
    C._ajouter_rappel(4.1e9 + i, "J" + str(i))
p.wait(timeout=120)
messages = {r["message"] for r in lire()}
verifier(len([m for m in messages if m.startswith("W")]) == 40 and len([m for m in messages if m.startswith("J")]) == 40,
         f"écritures simultanées : 80 rappels attendus, {len(messages)} trouvés")
verifier(not glob.glob(os.path.join(D, "*.tmp")), "aucun fichier provisoire laissé")

# --- 2. fichier abîmé : mis de côté, pas écrasé
open(F, "w", encoding="utf-8").write('[{"quand": 4e9, "message": "ancien"')            # coupé en plein milieu
C._ajouter_rappel(4.2e9, "nouveau")
cotes = glob.glob(F + ".abime-*")
verifier([r["message"] for r in lire()] == ["nouveau"], "fichier abîmé : le nouveau rappel est enregistré")
verifier(len(cotes) == 1 and "ancien" in open(cotes[0], encoding="utf-8").read(), "l'ancien contenu est gardé de côté")

# --- 3. erreur de lecture (pas un fichier abîmé) : rien n'est effacé, Jarvis le dit
C._ecrire_rappels([{"quand": 4.3e9, "message": "à garder"}])
vrai = FP.lire_liste
FP.lire_liste = lambda chemin: (_ for _ in ()).throw(PermissionError("fichier occupé"))
try:
    C._ajouter_rappel(4.4e9, "x")
    leve = False
except C.RappelNonEnregistre:
    leve = True
verifier(leve, "lecture impossible : le rappel n'est pas annoncé comme noté")
r = C._commande_minuteur("mets un minuteur de 5 minutes", lambda t: None)
verifier("pas pu enregistrer" in str(r), "minuteur : « je n'ai pas pu » dit à la personne : " + str(r))
verifier(C._lire_rappels() == [], "lecture simple (sans réécriture) : liste vide, sans erreur")
FP.lire_liste = vrai
verifier([x["message"] for x in lire()] == ["à garder"], "rien n'a été effacé")

# --- 4. la tâche de secours de Windows
montres = []
passe = {"quand": time.time() - 30, "message": "Rappel : sortir le linge."}
repete = {"quand": time.time() - 30, "message": "Rappel : médicaments.", "repete": [0, 1, 2, 3, 4, 5, 6]}
C._ecrire_rappels([passe, repete, {"quand": 4.5e9, "message": "plus tard"}])
t = RW.secours(RW.empreinte(passe), attente=0.2, afficher=lambda texte, quand: montres.append(texte))
verifier(t == "Rappel : sortir le linge." and montres == [t], "secours : le rappel est affiché une fois")
verifier(not any(r["message"] == "Rappel : sortir le linge." for r in lire()), "secours : le rappel dit est retiré")
t = RW.secours(RW.empreinte(repete), attente=0.2, afficher=lambda texte, quand: montres.append(texte))
suivants = [r for r in lire() if r["message"] == "Rappel : médicaments."]
verifier(len(suivants) == 1 and suivants[0]["quand"] > time.time(), "secours : un rappel répété est reprogrammé")
verifier(any(r["message"] == "plus tard" for r in lire()), "secours : les autres rappels sont gardés")
# Jarvis le dit pendant que la tâche attend : rien n'est affiché
deja = {"quand": time.time() - 30, "message": "Rappel : déjà dit."}
C._ecrire_rappels(lire() + [deja])
appels = {"n": 0}
vrai_lire = RW._lire


def lire_puis_jarvis(strict=False):
    appels["n"] += 1
    if appels["n"] == 1:
        liste = vrai_lire(strict)
        with C._verrou_rappels:                         # Jarvis retire le rappel juste après
            C._ecrire_rappels([x for x in C._lire_rappels(strict=True) if x["message"] != "Rappel : déjà dit."])
        return liste
    return vrai_lire(strict)


RW._lire = lire_puis_jarvis
n_avant = len(montres)
t = RW.secours(RW.empreinte(deja), attente=0.2, afficher=lambda texte, quand: montres.append(texte))
RW._lire = vrai_lire
verifier(t is None and len(montres) == n_avant, "secours : rien d'affiché si Jarvis vient de le dire")
# fichier illisible pendant l'attente : la tâche ne conclut pas que le rappel a été dit
RW._lire = lambda strict=False: (_ for _ in ()).throw(PermissionError("occupé")) if strict else None
t = RW.secours("introuvable", attente=0.3, afficher=lambda texte, quand: montres.append(texte))
RW._lire = vrai_lire
verifier(t is None and len(montres) == n_avant, "secours : fichier illisible, rien d'inventé")

# --- 5. synchronisation avec Windows : un fichier illisible ne fait retirer aucune tâche
retirees = []
RW.existantes = lambda: {"a1", "b2"}
RW.supprimer = lambda ident: retirees.append(ident) or True
RW._lire = lambda strict=False: (_ for _ in ()).throw(PermissionError("occupé")) if strict else None
RW._erreur_dite = True
verifier(RW.synchroniser() is None and retirees == [], "synchronisation : rien retiré quand le fichier est illisible")
RW._lire = vrai_lire

# --- 6. le verrou attend l'autre programme, puis abandonne sans rien écrire
garde = textwrap.dedent(f"""
    import sys, time
    sys.path.insert(0, {RACINE!r})
    import jarvis_fichier_partage as FP
    with FP.verrou({F!r}):
        print("pris", flush=True)
        time.sleep(3)
""")
p = subprocess.Popen([sys.executable, "-c", garde], stdout=subprocess.PIPE, text=True)
p.stdout.readline()
debut = time.time()
try:
    with FP.verrou(F, delai=0.5):
        attendu = False
except TimeoutError:
    attendu = True
verifier(attendu and time.time() - debut < 2, "verrou gardé par un autre programme : abandon au bout du délai")
p.wait(timeout=20)
with FP.verrou(F, delai=2):
    verifier(True, "verrou libéré quand l'autre programme a fini")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
