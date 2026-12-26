# -*- coding: utf-8 -*-
"""Chantier 10 (1.85) : sauvegarde à chaque étape, précision en cours de route, « c'est bon, écris-le », reprise après arrêt
sur la session gardée. Avec un faux Claude (essais/faux_claude_flux.py) : aucun quota, rien sur Internet."""
import os, sys, tempfile, time, json
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
D = tempfile.mkdtemp(prefix="taches_etapes_")
os.environ["FAUX_CLAUDE_DOSSIER"] = D
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
import jarvis_taches as tf
import jarvis_local as _jl; _jl._claude_installe = lambda: True      # Claude simulé : sans IA branchée, la recherche approfondie est refusée (2.23)
import jarvis_dossier_rapports as RAP
tf.FICHIER = os.path.join(D, "taches_fond.json")
RAP.enregistrer = lambda tache, texte: True
dits = []
tf.configurer(os.path.join(ICI, "faux_claude_flux.py"), "sonnet", "WebSearch,WebFetch", "auto", [], D,
              lambda texte, erreur: dits.append((texte, erreur)), delai=60)
tf._prefixe = [sys.executable]
BONS, RATES = [], []


def verif(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if detail and not cond else "")


def attendre(n=1, maxi=20):
    fin = time.time() + maxi
    while len(dits) < n and time.time() < fin:
        time.sleep(0.1)
    time.sleep(0.2)


def demarree(maxi=20):
    """Attend que la tâche de fond ait vraiment démarré (sa session est notée sur le disque)."""
    fin = time.time() + maxi
    while time.time() < fin:
        if any(v.get("session") and v.get("etapes", 0) >= 1 for v in tf._lire().values()):
            return True
        time.sleep(0.05)
    return False


def appels():
    p = os.path.join(D, "appels.txt")
    return open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else []


def remise():
    dits.clear()
    p = os.path.join(D, "appels.txt")
    if os.path.exists(p):
        os.remove(p)


# ---------- phrases ----------
for p in ["précision pour ma recherche : moins de 300 euros", "précision : seulement en France",
          "petite précision, il faut qu'il soit silencieux", "pour ma recherche : en occasion seulement",
          "ajoute à ma recherche qu'il doit être noir", "Jarvis, précise à ta tâche de fond que c'est pour deux personnes",
          "dans ma recherche, tiens compte du budget de 500 euros"]:
    verif(f"précision reconnue : {p}", bool(tf._PRECISION.match(p.lower())))
for p in ["c'est bon, écris-le", "c'est bon écris le", "ça suffit, rédige-le", "stop, écris-moi ça",
          "arrête de chercher et rédige", "écris-le maintenant", "donne-moi ce que tu as déjà trouvé", "Jarvis, c'est bon, écris-le"]:
    verif(f"« écris-le » reconnu : {p}", bool(tf._ECRIRE.search(p.lower())))
for p in ["écris un mail à paul", "c'est bon merci", "précisément quelle heure est-il", "écris le mot bonjour dans word",
          "c'est bon", "note que j'ai rendez-vous demain"]:
    verif(f"pas pris pour la tâche de fond : {p}", not tf._ECRIRE.search(p.lower()) and not tf._PRECISION.match(p.lower()))
verif("précision sans tâche", tf.commande(["précision pour ma recherche : moins de 300 euros"]) == "Aucune tâche de fond n'est en cours.")
verif("« écris-le » sans tâche : laissé aux autres commandes", tf.commande(["c'est bon, écris-le"]) is None)

# ---------- 1. tâche normale : chaque étape sauvegardée ----------
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "5", "0.4"
r = tf.commande(["Jarvis, en tâche de fond, compare les trois meilleurs aspirateurs robots"])
verif("lancée", r and r.startswith("C'est parti"), r)
_fin = time.time() + 20          # 13/12/2026 : on attend la 2e étape (PC lent ou chargé), au lieu d'une durée fixe
while time.time() < _fin and not any(v.get("etapes", 0) >= 2 for v in tf._lire().values()):
    time.sleep(0.1)
sauve = list(tf._lire().values())
verif("étapes sauvegardées sur le disque pendant le travail", sauve and sauve[0].get("etapes", 0) >= 2 and sauve[0].get("session"), sauve)
etat = tf.commande(["où en est ma recherche ?"])
verif("« où en est » dit les étapes", etat and "étape" in etat and "J'y travaille encore" in etat, etat)
attendre()
verif("résultat annoncé, sans markdown", dits and "Résultat" in dits[0][0] and "**" not in dits[0][0] and not dits[0][1], dits)
verif("fini : plus rien de gardé", tf._lire() == {})
verif("une nouvelle session (pas de reprise)", appels() and appels()[0].startswith("NOUVEAU "), appels())

# ---------- 2. précision en cours de route ----------
remise()
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "6", "0.3"
tf.commande(["Jarvis, en tâche de fond, trouve-moi un aspirateur robot"])
demarree()
r = tf.commande(["précision pour ma recherche : moins de 300 euros"])
verif("précision acceptée", r and "j'ajoute ta précision" in r, r)
attendre()
a = appels()
verif("Claude repris sur sa session avec la précision", len(a) == 2 and a[1].startswith("RESUME ") and "moins de 300 euros" in a[1], a)
verif("même session", len(a) == 2 and a[0].split()[1] == a[1].split()[1], a)
verif("le résultat tient compte de la précision et du début",
      dits and "moins de 300 euros" in dits[0][0] and "trouve-moi un aspirateur robot" in dits[0][0], dits)

# ---------- 3. « c'est bon, écris-le » ----------
remise()
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "60", "0.3"
debut = time.time()
tf.commande(["Jarvis, en tâche de fond, fais une liste des meilleurs films de 2026"])
demarree()
r = tf.commande(["c'est bon, écris-le"])
verif("« écris-le » accepté", r and "j'écris le résultat" in r, r)
attendre()
a = appels()
verif("Claude repris sans outils (il rédige, ne cherche plus)", len(a) == 2 and a[1].startswith("RESUME ") and "|  |" in a[1], a)
verif("résultat rédigé vite avec ce qui avait été trouvé", dits and "Rédigé avec" in dits[0][0]
      and "meilleurs films" in dits[0][0] and time.time() - debut < 10, (dits, time.time() - debut))

# ---------- 4. arrêt de Jarvis puis reprise avec accord ----------
remise()
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "40", "0.2"
tf.commande(["Jarvis, en tâche de fond, cherche des idées de sorties en famille"])
demarree()
garde = tf._lire()
for info in list(tf._taches.values()):           # Jarvis « s'arrête » : le processus meurt, le fichier reste
    tf._tuer(info["proc"])
tf._taches.clear()
time.sleep(0.5)
tf._ecrire(garde)
dits.clear()
phrase = tf.reprise_au_demarrage()
verif("au démarrage : question posée, avec les étapes déjà faites", phrase and "Je la relance ?" in phrase and "étape" in phrase, phrase)
verif("rien de relancé sans accord", not tf._taches)
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "2", "0.1"
r = tf.commande(["oui"])
verif("relancée après le oui", r and "relance" in r, r)
attendre(2)
a = appels()
verif("reprise sur la même session", a and a[-1].startswith("RESUME ") and "interrompu" in a[-1]
      and a[-1].split()[1] == a[0].split()[1], a)
verif("le résultat garde le début du travail", dits and "sorties en famille" in dits[-1][0] and "interrompu" in dits[-1][0], dits)

# ---------- 5. session impossible à reprendre : on repart de zéro, avec les précisions ----------
remise()
tf._ecrire({"x1": {"tache": "compare deux vélos électriques", "debut": time.time(), "session": "inconnue-123",
                   "etapes": 3, "precisions": ["pour moins de 1000 euros"]}})
tf.reprise_au_demarrage()
tf.commande(["vas-y"])
attendre(2)
a = appels()
verif("reprise impossible : nouvelle session avec la tâche et la précision", len(a) == 2 and a[1].startswith("NOUVEAU ")
      and "compare deux vélos" in a[1] and "1000 euros" in a[1], a)
verif("résultat quand même", dits and "Résultat" in dits[-1][0], dits)

# ---------- 6. annulation pendant le travail ----------
remise()
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "40", "0.2"
tf.commande(["Jarvis, en tâche de fond, compare les forfaits mobiles"])
demarree()
verif("annulée", tf.commande(["annule la tâche de fond"]) == "D'accord, j'annule la tâche de fond.")
time.sleep(1.5)
verif("rien d'annoncé après l'annulation", not dits, dits)
verif("plus rien de gardé après l'annulation", tf._lire() == {})

# ---------- 7. recherche approfondie : même moteur ----------
remise()
os.environ["FAUX_ETAPES"], os.environ["FAUX_PAUSE"] = "2", "0.1"
txt = tf._claude_brut("les pompes à chaleur", "consigne", 30)
verif("approfondie : texte de Claude rendu", "les pompes à chaleur" in txt, txt)
print("\n%d OK, %d ECHEC" % (len(BONS), len(RATES)))
sys.stdout.flush()
if any("garde_controle" in str(a) for a in getattr(sys, "orig_argv", [])):
    sys.exit(0 if not RATES else 1)      # sous le contrôle « comme un utilisateur » : la garde écrit son bilan, puis sort
os._exit(0 if not RATES else 1)
