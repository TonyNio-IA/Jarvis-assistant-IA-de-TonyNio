"""Même souvenir et même action dans les deux styles et après changement de préférence de ton."""
import contextlib
import io
import os
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ.pop("JARVIS_STYLE_ESSAI",None)
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_memoire as mem
    import jarvis_caractere as style
    import jarvis_personnalite as perso

ok = []
def controle(nom, bon):
    ok.append(bool(bon))
    if not bon:
        print("RATÉ", nom)

def dit(texte):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.c.commande_instantanee([texte]) or ""

if not Path(mem.FICHIER).resolve().is_relative_to(Path(b.DOSSIER).resolve()):
    sys.exit("Mémoire non isolée")
controle("ton par défaut",style.actif() and style.vouvoie())
dit("retiens que mon chien s'appelle Pixel")
controle("proposition polie", "vous aimez le café sans sucre" in dit("j'aime le café sans sucre"))
controle("attente",not any("café" in f["texte"] for f in mem._charger()["faits"]))
dit("oui")
avant=[f["texte"] for f in mem._charger()["faits"]]
controle("contenu", "j'aime le café sans sucre" in avant and "mon chien s'appelle Pixel" in avant)
for mode,choix,attendu in [("naturel",None,False),("majordome",None,True),("majordome",False,False),("naturel",True,True)]:
    with patch.dict(os.environ,JARVIS_STYLE_ESSAI=mode),patch.object(perso,"reglages",return_value={"vous":choix}):
        chien=dit("comment s'appelle mon chien")
        gout=dit("quelles sont mes préférences")
        controle((mode,choix,"chien"),("votre chien" if attendu else "ton chien")+" s'appelle pixel" in chien.lower())
        controle((mode,choix,"goût"), ("vous aimez" if attendu else "tu aimes")+" le café sans sucre" in gout)
        controle((mode,choix,"invariance"),avant==[f["texte"] for f in mem._charger()["faits"]])
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
