"""Essai 1.85 : memoire effacee, micro rallume et touches envoyees ne disent « c'est fait » que si c'est controle."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude
import jarvis_commandes as C
import jarvis_memoire

echecs = []
NON_VERIFIE = "Je l'ai lancé, mais je ne peux pas le confirmer."


def verifier(nom, ok, detail=""):
    print(("OK   " if ok else "ECHEC"), nom, detail if not ok else "")
    if not ok:
        echecs.append(nom)


touches = []
C._touche = lambda code: touches.append(code)

# memoire : jamais « c'est fait » si le disque n'a pas ete mis a jour (aucune vraie memoire touchee : tout est simule)
vrai = jarvis_memoire.tout_effacer
try:
    jarvis_memoire.tout_effacer = lambda: True
    r = C._executer_alimentation("effacer_memoire")
    verifier("memoire vidée : c'est fait", r == "C'est fait, ma mémoire est vide.", r)
    jarvis_memoire.tout_effacer = lambda: False
    r = C._executer_alimentation("effacer_memoire")
    verifier("memoire non vidée : echec dit", "pas réussi" in r and "C'est fait" not in r, r)
finally:
    jarvis_memoire.tout_effacer = vrai

# micro : on regarde l'etat reel
vieux = (jarvis_claude.regler_micro, jarvis_claude.micro_coupe)
try:
    jarvis_claude.micro_coupe = True
    jarvis_claude.regler_micro = lambda coupe: setattr(jarvis_claude, "micro_coupe", bool(coupe))
    r = C.commande_micro("rallume le micro")
    verifier("micro rallume : c'est fait", r is not None and "C'est fait" in r, r)
    jarvis_claude.micro_coupe = True
    jarvis_claude.regler_micro = lambda coupe: None          # le micro reste coupe malgre l'ordre
    r = C.commande_micro("rallume le micro")
    verifier("micro toujours coupe : echec dit", r is not None and "toujours coupé" in r and "C'est fait" not in r, r)
finally:
    jarvis_claude.regler_micro, jarvis_claude.micro_coupe = vieux

# touches : phrase validee, jamais « c'est fait »
r = C._commande_lecture("mets pause à la musique") if hasattr(C, "_commande_lecture") else None
r2 = C._commande_dictee("appuie sur entrée", "appuie sur entrée")
verifier("Entree : non verifie", r2 == NON_VERIFIE, r2)
verifier("touche Entree envoyee", 0x0D in touches)

print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
