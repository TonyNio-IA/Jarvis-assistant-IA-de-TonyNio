"""Une recherche située ne doit jamais ouvrir un homonyme hors du dossier demandé."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_demandes175 as doc
base=Path(b.DOSSIER)
lieux={"Desktop":"sur mon bureau","Downloads":"dans mes téléchargements","Documents":"dans mes documents"}
racines=[str(base/d) for d in lieux]
for d in lieux:
    (base/d).mkdir(exist_ok=True)
ok=[]
with patch.object(doc,"_racines",return_value=racines),patch.object(doc,"_ouvrir_chemin",return_value=True) as ouvrir,patch.object(doc,"_proposer",wraps=doc._proposer) as choix:
    for d,lieu in lieux.items():
        autre=next(x for x in lieux if x!=d)
        cible=base/d/"azur.pdf"
        voisin=base/autre/"azur.pdf"
        voisin.touch()
        for present in (False,True):
            if present:
                cible.touch()
            ouvrir.reset_mock()
            choix.reset_mock()
            r=doc.ouvrir_par_nom("ouvre le fichier azur "+lieu)
            bon=(ouvrir.call_count==1 and Path(ouvrir.call_args.args[0])==cible) if present else (not ouvrir.called and choix.call_count==1 and "azur.pdf" in r and "?" in r and doc._choix_fichier["liste"]==[str(voisin)])
            ok.append(bon)
            print(d,present,bon,r)
            if not present:
                doc.choix_fichier("non")
                doc.choix_fichier("oui")
                ok.append(not ouvrir.called)
                doc.ouvrir_par_nom("ouvre le fichier azur "+lieu)
                doc.choix_fichier("oui")
                ok.append(ouvrir.call_count==1 and Path(ouvrir.call_args.args[0])==voisin)
            else:
                ok.append(not choix.called)
        cible.unlink()
        voisin.unlink()
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
