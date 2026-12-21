# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : « Ouvrons, Gestionnaire de tâches. » (rapport du PC 4c2f22) ouvre bien le Gestionnaire des
tâches, et les ordres au « nous » sont compris. Rien n'est lancé pour de vrai : programmes, fichiers et navigateur
sont remplacés par des faux qui notent ce qu'on leur demande (dossier provisoire, mkdtemp)."""
import os
import subprocess
import sys
import tempfile
import webbrowser

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_gestionnaire_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates, lances = [], []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


class _FauxProcessus:
    pid, returncode = 0, 0

    def __init__(self, *a, **k):
        lances.append(str(a[0] if a else k.get("args")))

    def __getattr__(self, nom):
        return lambda *a, **k: (b"", b"")


def _fausse_execution(*a, **k):
    # Quand WMI est indisponible, platform interroge « ver » en mode texte.
    # Respecter aussi le mode binaire par défaut, sans lancer le moindre processus.
    lances.append(str(a[0] if a else k.get("args")))
    texte = k.get("text") or k.get("universal_newlines") or k.get("encoding") or k.get("errors")
    vide = "" if texte else b""
    return subprocess.CompletedProcess(a, 0, vide, vide)


subprocess.Popen = _FauxProcessus
subprocess.run = _fausse_execution
verifie("sortie texte demandée par platform", subprocess.check_output("ver", text=True) == "")
verifie("sortie binaire par défaut", subprocess.check_output("ver") == b"")
subprocess.call = lambda *a, **k: lances.append(str(a[0] if a else "")) or 0
os.startfile = lambda *a, **k: lances.append(str(a[0]))
webbrowser.open = lambda *a, **k: lances.append("web " + str(a[0])) or True

import jarvis_commandes_base as B

for phrase in ("Ouvrons, Gestionnaire de tâches.", "ouvre le gestionnaire de tâches", "ouvre le gestionnaire des taches",
               "Jarvis, ouvre le gestionnaire du tâches", "ouvrez le gestionnaire des tâches"):
    lances.clear()
    reponse = B.ouvrir_application(phrase) if hasattr(B, "ouvrir_application") else None
    if reponse is None:
        import jarvis_commandes as C
        reponse = C.commande_instantanee([phrase])
    verifie(f"« {phrase} » : le Gestionnaire des tâches", "gestionnaire des tâches" in str(reponse).lower()
            and any("taskmgr" in x.lower() for x in lances) and not any("skype" in x.lower() for x in lances),
            f"{reponse} | {lances}")

import jarvis_commandes as C
import jarvis_web
jarvis_web.ouvrir_devant = lambda *a, **k: lances.append("web " + str(a[0] if a else "")) or True
for phrase in ("J'aimerais que tu m'ouvres une page web.", "ouvre une page internet", "ouvre un site web",
               "Jarvis, ouvre une page web s'il te plaît"):
    lances.clear()
    reponse = C.commande_instantanee([phrase])
    verifie(f"« {phrase} » (rapport 35565d) : le navigateur, sans l'IA",     # (son nom : Chrome, Edge, Firefox...)
            reponse and str(reponse).startswith(("J'ouvre", "Bien entendu")) and "J'ouvre" in str(reponse) and lances,
            f"{reponse} | {lances}")
lances.clear()
reponse = C.commande_instantanee(["ouvre la page web de la CAF"])
verifie("« ouvre la page web de la CAF » : pas le navigateur vide", "le navigateur" not in str(reponse or "").lower(), reponse)

for phrase, attendu in (("ouvrons firefox", "ouvre firefox"), ("lançons spotify", "lance spotify"),
                        ("jarvis, éteignons la lumière", "jarvis, éteins la lumière"), ("ouvre, le bloc-notes", "ouvre le bloc-notes"),
                        ("ouvrez firefox", "ouvre firefox"), ("nous ouvrons le magasin demain", "nous ouvrons le magasin demain")):
    verifie(f"« {phrase} » devient « {attendu} »", B._sans_remplissage(phrase) == attendu, B._sans_remplissage(phrase))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
