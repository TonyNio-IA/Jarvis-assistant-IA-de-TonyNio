# -*- coding: utf-8 -*-
"""1.85 : après l'installation automatique d'Obsidian, le raccourci posé sur le Bureau est retiré
(un raccourci qui existait déjà est gardé). Bureaux inventés dans un dossier temporaire."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_obsidian_auto as A
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


D = tempfile.mkdtemp(prefix="obs_raccourci_")
perso, commun = os.path.join(D, "Bureau"), os.path.join(D, "Public")
os.makedirs(perso); os.makedirs(commun)
bureaux = [perso, commun]


def poser(dossier, nom):
    open(os.path.join(dossier, nom), "w").close()


verifier("bureaux vides : rien", A._raccourcis_obsidian(bureaux) == set())
avant = A._raccourcis_obsidian(bureaux)
poser(perso, "Obsidian.lnk"); poser(perso, "Chrome.lnk"); poser(commun, "Obsidian.lnk")
r = A.retirer_raccourci_bureau(avant, bureaux)
verifier("les deux raccourcis Obsidian neufs sont retirés", len(r) == 2 and not os.path.exists(os.path.join(perso, "Obsidian.lnk"))
         and not os.path.exists(os.path.join(commun, "Obsidian.lnk")), r)
verifier("les autres raccourcis restent", os.path.exists(os.path.join(perso, "Chrome.lnk")))
poser(perso, "Obsidian.lnk")
avant = A._raccourcis_obsidian(bureaux)
r = A.retirer_raccourci_bureau(avant, bureaux)
verifier("un raccourci Obsidian déjà là avant est gardé", r == [] and os.path.exists(os.path.join(perso, "Obsidian.lnk")), r)
verifier("la liste des Bureaux du PC ne plante pas", isinstance(A._bureaux(), list))

# installer() : le raccourci posé par l'installation est retiré, avec les vrais appels remplacés
A._bureaux = lambda: bureaux
os.remove(os.path.join(perso, "Obsidian.lnk"))
A._lire = lambda: {}
A._noter = lambda **k: None
A._dire = lambda t: None


class R:
    returncode = 0


def lancer(commande):
    poser(perso, "Obsidian.lnk")                 # ce que fait l'installateur d'Obsidian
    return R()


ok = A.installer(lancer=lancer, verifier=lambda: True, pause=lambda s: None)
verifier("installer() : Obsidian installé", ok is True)
verifier("installer() : plus de raccourci Obsidian sur le Bureau", not os.path.exists(os.path.join(perso, "Obsidian.lnk")))

print(f"\n{len(BONS)} OK, {len(RATES)} raté(s)")
sys.exit(1 if RATES else 0)
