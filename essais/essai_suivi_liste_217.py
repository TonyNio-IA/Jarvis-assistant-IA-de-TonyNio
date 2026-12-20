"""Suites de liste, uniquement sur le profil et les fichiers temporaires du banc."""
import os, sys, tempfile, contextlib, io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_pratique as P, jarvis_liste_dictee as L, jarvis_contexte as ctx
assert Path(P.FICHIER_LISTE).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
def dit(*phrases):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.c.commande_instantanee(list(phrases)) or ""
ok=[]
def check(n, cond):
    ok.append(bool(cond))
    if not cond: print("NON",n,P._lire_listes())
def neuf():
    ctx.nouvelle_conversation()
    P._ecrire_listes({"courses":["du pain"],"tâches":["lire"]})
for demande in ("ajoute du lait à ma liste de courses","ajoute à la liste de courses du lait"):
    neuf()
    dit(demande)
    check("ajout", len(P._lire_listes()["courses"])==2)
    r=dit("enlève-le")
    check("retrait",bool(r) and P._lire_listes()=={"courses":["du pain"],"tâches":["lire"]})
    dit("enlève-le")
    check("voisin",P._lire_listes()["courses"]==["du pain"])
for demande in ("ajoute à ma liste de tâches lire le journal","ajoute lire le journal à la liste de tâches"):
    neuf()
    dit(demande)
    dit("ajoute trier")
    check("tâches",P._lire_listes()=={"courses":["du pain"],"tâches":["lire","lire le journal","trier"]})
    check("lecture","trier" in dit("relis-la"))
    ctx.nouvelle_conversation()
    dit("ajoute du beurre")
    check("séparation",P._lire_listes()["courses"]==["du pain"])
for suite in ("doublon","autre","ambigu","modification","fin","multiple"):
    neuf()
    dit("ajoute du lait à ma liste de courses" if suite!="multiple" else "ajoute du lait et du café à ma liste de courses")
    if suite=="doublon": dit("ajoute du lait à ma liste de courses")
    if suite=="autre": dit("quelle heure est-il")
    if suite=="fin": ctx.nouvelle_conversation()
    if suite=="modification": P._ecrire_listes({"courses":["du pain","du lait","du sucre"]})
    avant=P._lire_listes()
    dit("enlève-le","garde-le") if suite=="ambigu" else dit("enlève-le")
    check(suite,P._lire_listes()==avant)
c = b.c
note = Path(b.DOSSIER)/"essai-retour"/"notes.txt"
note.parent.mkdir(exist_ok=True)
c.FICHIER_NOTES = str(note)
initiale = "01/01/2026 10:00 : témoin\n"
for suite in ("oui","non","modification","fin","ambigu","apres"):
    ctx.nouvelle_conversation()
    note.write_text(initiale, encoding="utf-8")
    dit("note acheter du fromage")
    avant=note.read_bytes()
    check("écriture "+suite,b"fromage" in avant)
    if suite=="modification":
        with note.open("a",encoding="utf-8") as f: f.write("01/01/2026 12:00 : autre\n")
    if suite=="fin": ctx.nouvelle_conversation()
    avant=note.read_bytes()
    r=dit("en fait non, efface ça","ne touche à rien") if suite=="ambigu" else dit("en fait non, efface ça")
    prevu = suite in ("oui","non","apres")
    check("attente "+suite, note.read_bytes()==avant and c.confirmation_en_attente()==prevu and ("fromage" in r)==prevu)
    if suite=="apres":
        with note.open("a",encoding="utf-8") as f: f.write("01/01/2026 12:00 : autre\n")
        avant=note.read_bytes()
    dit("non" if suite=="non" else "oui")
    check("après "+suite, note.read_text(encoding="utf-8")==initiale if suite=="oui" else note.read_bytes()==avant)
for depart in ("ajoute du lait à ma liste de courses", "fais une liste de courses"):
    for cible in ("ajoute Alex comme membre du foyer", "ajoute Camille à la famille"):
        neuf()
        dit(depart)
        avant = P._lire_listes()
        rep = dit(cible)
        check("membre hors liste " + cible, avant == P._lire_listes() and "profil" in rep.lower())
        L.etat["dictee"] = False
print(sum(ok),len(ok))
assert all(ok)
