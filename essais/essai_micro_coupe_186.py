"""Essai 1.86 : « coupe le micro » coupe vraiment ; 2 « rallume le micro » rates affichent l'aide en haut."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude
import jarvis_commandes as C

echecs = []
def verifier(nom, ok, detail=""):
    print(("OK   " if ok else "ECHEC"), nom, detail if not ok else "")
    if not ok:
        echecs.append(nom)

vieux = (jarvis_claude.regler_micro, jarvis_claude.micro_coupe, jarvis_claude.sous_titre)
try:
    jarvis_claude.micro_coupe = False
    # 2.20 : la voix coupe entièrement (total=True) : le faux réglage tient les deux états
    def _faux(coupe, total=False):
        jarvis_claude.micro_coupe = bool(coupe)
        jarvis_claude.micro_total = bool(coupe and total)
    jarvis_claude.regler_micro = _faux
    for phrase in ("coupe le micro", "jarvis, coupe le micro", "éteins ton micro", "coupe ton micro", "mets le micro en muet", "arrête d'écouter"):
        jarvis_claude.micro_coupe = False
        r = C.commande_micro(phrase)
        verifier("coupe : " + phrase, jarvis_claude.micro_coupe and jarvis_claude.micro_total and r and "C'est fait" in r
                 and "clic droit" in r and "plus de moi-même" in r and "dis « Jarvis, rallume" not in r, r)
    r = C.commande_micro("coupe le micro")
    verifier("deja coupe", r and "déjà entièrement coupé" in r and "clic droit" in r, r)
    jarvis_claude.regler_micro = lambda coupe, total=False: None
    jarvis_claude.micro_coupe = jarvis_claude.micro_total = False
    r = C.commande_micro("coupe le micro")
    verifier("coupure ratee dite", r and "pas marché" in r and "C'est fait" not in r, r)
    r = C.commande_micro("comment couper le micro")
    verifier("question : explication", r and "clic droit" in r and not jarvis_claude.micro_coupe, r)
    # 2 essais rates
    jarvis_claude._essais_rallumer.clear()
    verifier("1er essai raté : rien", jarvis_claude._essai_rallumer_rate() is False)
    verifier("2e essai raté : aide", jarvis_claude._essai_rallumer_rate() is True)
    verifier("compteur remis a zero", jarvis_claude._essai_rallumer_rate() is False)
    verifier("regex essai", jarvis_claude._ESSAI_RALLUMER.search("jarvis rallume le micro") and not jarvis_claude._ESSAI_RALLUMER.search("quelle heure est il"))
    verifier("aide cite le clic droit", "clic droit" in jarvis_claude._AIDE_MICRO)
finally:
    jarvis_claude.regler_micro, jarvis_claude.micro_coupe, jarvis_claude.sous_titre = vieux
    jarvis_claude.micro_total = False
print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
