"""Ne jamais fermer un processus entier pour une demande limitée à une fenêtre."""
import os, sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_fenetres as f
import jarvis_commandes_base as base

ok = []
def cas(phrase, liste, attendu, envoi=True, courant=None, reste=False):
    with patch.object(f,"_constate",return_value=not reste), patch.object(f,"fenetres",return_value=liste), patch.object(f,"_programme",return_value=courant if courant is not None else (liste[0][2] if liste else "")), patch.object(f.user32,"PostMessageW",return_value=envoi) as msg, patch.object(base.subprocess,"run") as proc:
        b.c._attente = None
        r = b.c.commande_instantanee([phrase])
        bon = bool(r) and not proc.called and msg.call_count == int(attendu is not None)
        if attendu is not None:
            bon = bon and msg.call_args.args == (attendu, 16, 0, 0)
        if reste:
            bon = bon and "encore ouverte" in str(r)
        elif attendu and envoi:
            bon = bon and "fermée" in str(r)
        if not envoi:
            bon = bon and "pas" in str(r)
        ok.append(bon)
        if not bon:
            print("NON", phrase, r, msg.call_args_list, proc.call_count)
a = (11,"Dossier de vacances","firefox")
b2 = (12,"Autre fenêtre","Firefox")
c = (13,"Firefox – Google Chrome","chrome")
p = "ferme la fenêtre de Firefox"
cas(p,[a],11)
cas(p,[a,c],11)
cas(p,[a,b2],None)
cas(p,[c],None)
cas(p,[],None)
cas(p,[a],None,courant="chrome")
cas(p,[a],11,envoi=False)
cas(p,[a],11,reste=True)
cas("ferme les deux fenêtres de Firefox",[a,b2],None)
cas("ferme la fenêtre de Microsoft Firefox",[a],None)
cas("ferme la fenêtre de Google Chrome",[c],13)
cas("ferme la fenetre du bloc-notes",[(21,"Lettre","notepad")],21)
cas("ferme la fenêtre de Firefox du profil travail",[a],None)
cas("ne ferme pas la fenêtre de Firefox",[a],None)
print(sum(ok), "/",len(ok))
sys.exit(0 if all(ok) else 1)

