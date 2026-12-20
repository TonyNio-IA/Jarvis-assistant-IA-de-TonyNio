"""Questions de consultation, sans matériel, fichiers réels ou commandes système."""
import os, sys
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_sortie_windows as w, jarvis_sortie_audio as s, jarvis_permissions as droits
c=b.c
ok=[]
def check(p,v):
    ok.append(bool(v))
    if not v: print("NON",p)
def dit(p):
    return c.commande_instantanee([p]) or ""
f=Path(b.DOSSIER)/"memo-fictif.txt"
f.write_text("date : Cobalt fictif\n", encoding="utf8")
with patch.object(c,"FICHIER_NOTES",str(f)):
    for p in ("qu'est-ce que j'ai noté", "j'ai noté quoi ?", "qu'ai-je noté", "qu'est-ce que tu as noté pour moi", "lis mes notes"):
        check(p,"Cobalt" in dit(p))
    for p in ("qu'est-ce que j'ai noté sur Paris","je n'ai rien noté","si j'ai noté un rendez-vous","ne lis pas mes notes"):
        check(p,"Cobalt" not in dit(p))
    with patch.object(droits,"session_historique",return_value=None):
        check("session inconnue","Cobalt" not in dit("qu'ai-je noté"))
    check("intact",f.read_text(encoding="utf8")=="date : Cobalt fictif\n")
with patch.object(w,"_lire",return_value=([dict(id="HP1",nom="Salon fictif",etat=w.ACTIVE)],"HP1")) as lire, patch.object(w,"_restreint",return_value=False), patch.object(s,"_etat",return_value="Voix fictive"), patch.object(w,"demande",return_value="MODIFICATION") as modifier:
    for p in ("quel est le périphérique de sortie","quel est mon périphérique de sortie audio","quelle est la sortie audio de Windows","c'est quoi la sortie son du PC"):
        check(p,"Salon fictif" in dit(p))
    lire.reset_mock()
    for p in ("quelle est ta sortie audio","quel est le périphérique de sortie de ta voix"):
        check(p,"Voix fictive" in dit(p))
    with patch.object(w,"_restreint",return_value=True):
        check("restreint","Salon fictif" not in dit("quel est le périphérique de sortie"))
    check("pas de lecture Windows",not lire.called)
    lire.side_effect=OSError("test")
    check("panne","Windows" in dit("quel est le périphérique de sortie"))
    check("lecture seule",not modifier.called)
print(sum(ok),len(ok))
sys.exit(not all(ok))
