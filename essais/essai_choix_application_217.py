"""Choix dans un catalogue fictif, fenêtre et exécution neutralisées."""
import sys
from pathlib import Path
from unittest.mock import patch, call
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_contexte as ctx
import jarvis_demandes175 as doc
c = b.c
a = ("Novara Pro","a.lnk")
z = ("Novara Max","z.lnk")
menu = {"novara pro":a,"novara max":z}
ok = []
def dit(q):
    return str(c.commande_instantanee([q]) or "")
def ver(n, condition):
    ok.append(bool(condition))
    if not condition: print("NON",n)
with patch.object(c,"_menu_demarrer",return_value=menu), patch.object(c,"_store",{}), \
        patch.object(c,"applications_connues",return_value={}), patch.object(c,"_application_windows",return_value=None), \
        patch.object(c,"_programme_sans_raccourci",return_value=None), patch.object(c,"_apprendre"), \
        patch.object(c.os,"startfile") as ouv, patch.object(c,"_profil_ctx",return_value="A") as profil:
    def proposer():
        ouv.reset_mock()
        r = dit("ouvre Novara")
        ver("liste", "Novara Pro" in r and "Novara Max" in r and not ouv.called)
        return a if r.find(a[0])<r.find(z[0]) else z
    premier = proposer()
    autre = z if premier == a else a
    r = dit("le deuxième")
    ver("deuxième",ouv.call_args_list==[call(autre[1])] and autre[0] in r)
    dit("le premier")
    ver("choix consommé",ouv.call_count==1)
    proposer()
    dit("non")
    dit("le premier")
    ver("annulation",not ouv.called)
    proposer()
    profil.return_value="B"
    dit("le premier")
    ver("changement",not ouv.called)
    proposer()
    dit("quelle heure est-il")
    dit("le premier")
    ver("autre sujet",not ouv.called)
    proposer()
    dit("oui")
    ver("oui insuffisant",not ouv.called)
    proposer()
    ctx.invalider_choix()
    dit("le premier")
    ver("invalidation",not ouv.called)
    premier = proposer()
    menu[premier[0].lower()] = (premier[0],"remplace.lnk")
    dit("le premier")
    ver("remplacement",not ouv.called)
    menu[premier[0].lower()] = premier
    proposer()
    dit("la version pro")
    ver("édition",ouv.call_args_list==[call(a[1])])
    proposer()
    dit("le dernier")
    ver("dernier",ouv.call_args_list==[call(autre[1])])
    proposer()
    with patch.object(c.time,"monotonic",return_value=0):
        dit("le deuxième")
    ver("délai invalide",not ouv.called)
    proposer()
    with patch.object(c.jarvis_enfant,"actif",return_value=True):
        dit("le deuxième")
    ver("enfant",not ouv.called)
    proposer()
    with patch.object(c.jarvis_extras,"invite",return_value=True):
        dit("le premier")
    ver("invité",not ouv.called)
    for i in range(3,6):
        menu[f"novara v{i}"]=(f"Novara V{i}", f"{i}.lnk")
    proposer()
    dit("le quatrième")
    ver("quatrième",ouv.call_args_list==[call("4.lnk")])
    menu["novara v6"]=("Novara V6","6.lnk")
    ouv.reset_mock()
    dit("ouvre Novara")
    dit("le premier")
    ver("trop de candidats",not ouv.called)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

