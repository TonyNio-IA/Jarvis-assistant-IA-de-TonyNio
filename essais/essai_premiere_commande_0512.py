# -*- coding: utf-8 -*-
"""Essai (05/12/2026, 2.06) : les programmes de Jarvis sont préparés d'avance en arrière-plan, pour que la première
commande après une installation ou une mise à jour ne soit pas ralentie. Tout se passe dans un dossier provisoire."""
import importlib.util, os, shutil, sys, tempfile, time
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis-essai-premiere-"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_commandes

reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


dossier = tempfile.mkdtemp(prefix="jarvis-essai-programmes-")
try:
    for nom, texte in (("jarvis_un.py", "A = 1\n"), ("jarvis_deux.py", "B = 2\n"), ("jarvis_abime.py", "def (:\n"),
                       ("autre.py", "C = 3\n")):
        with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
            f.write(texte)
    pret = lambda nom: os.path.isfile(importlib.util.cache_from_source(os.path.join(dossier, nom)))

    print("1. Dossier jamais lancé : les programmes de Jarvis sont préparés")
    vus = jarvis_commandes.preparer_programmes(dossier, pause=0)
    verifier("les trois programmes jarvis_ sont vus", vus == 3, str(vus))
    verifier("jarvis_un est prêt", pret("jarvis_un.py"))
    verifier("jarvis_deux est prêt", pret("jarvis_deux.py"))
    verifier("un fichier abîmé ne bloque rien et n'est pas préparé", not pret("jarvis_abime.py"))
    verifier("un fichier qui n'est pas à Jarvis n'est pas touché", not pret("autre.py"))

    print("2. Déjà prêts : rien n'est refait")
    cache = importlib.util.cache_from_source(os.path.join(dossier, "jarvis_un.py"))
    avant = os.path.getmtime(cache)
    time.sleep(1.1)
    jarvis_commandes.preparer_programmes(dossier, pause=0)
    verifier("le programme déjà prêt n'est pas réécrit", os.path.getmtime(cache) == avant)

    print("3. Programme changé par une mise à jour : il est préparé de nouveau")
    with open(os.path.join(dossier, "jarvis_un.py"), "w", encoding="utf-8") as f:
        f.write("A = 10\nD = 4\n")
    jarvis_commandes.preparer_programmes(dossier, pause=0)
    verifier("le programme mis à jour est refait", os.path.getmtime(cache) > avant)

    print("4. Cas impossibles : jamais d'erreur")
    try:
        nul = jarvis_commandes.preparer_programmes(os.path.join(dossier, "nexiste_pas"), pause=0)
        verifier("dossier absent : zéro programme, pas d'erreur", nul == 0, str(nul))
    except Exception as erreur:
        verifier("dossier absent : zéro programme, pas d'erreur", False, repr(erreur))

    print("5. Branché au démarrage, en arrière-plan")
    import inspect
    source = inspect.getsource(jarvis_commandes._prechauffer)
    verifier("la préparation fait partie des tâches d'après démarrage", "preparer_programmes" in source)
    debut = time.time()
    jarvis_commandes.preparer_programmes(dossier)
    verifier("une petite pause entre deux programmes (l'écoute n'est pas gênée)", time.time() - debut >= 0.05,
             f"{time.time() - debut:.2f} s")
finally:
    shutil.rmtree(dossier, ignore_errors=True)

print(f"{reussis} réussis, {len(rates)} ratés.")
if rates:
    print("Ratés :", " | ".join(rates))
    sys.exit(1)
