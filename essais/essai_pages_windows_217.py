"""Paramètres du PC et de Jarvis sur des destinations factices."""
import os, sys
from unittest.mock import patch, call
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_demandes175 as d

ok = []
def verifier(valide, detail):
    ok.append(bool(valide))
    if not valide:
        print("NON",detail)

with patch.object(os, "startfile") as ouvre, patch.object(d, "_reglages") as perso:
    for phrase, cible in [
        ("ouvre les paramètres du Bluetooth","bluetooth"),
        ("affiche les réglages Bluetooth","bluetooth"),
        ("montre-moi les options de son","sound"),
        ("ouvre les paramètres de son de Windows","sound"),
        ("ouvre les paramètres des imprimantes","printers"),
        ("ouvre les réglages du stockage","storagesense"),
        ("ouvre les paramètres Windows du Bluetooth","bluetooth"),
        ("ouvre les paramètres des applications par défaut","defaultapps"),
        ("ouvre les paramètres de Windows",""),
        ("va dans les paramètres de l’audio", "sound"),
        ("montre les réglages de la date et de l'heure","dateandtime"),
        ("ouvre les paramètres du mode avion","network-airplanemode"),
        ("ouvre les paramètres Windows Update","windowsupdate"),
    ]:
        ouvre.reset_mock()
        perso.reset_mock()
        b.c._attente = None
        r = b.c.commande_instantanee([phrase])
        verifier(r and ouvre.call_args_list == [call("ms-settings:" + cible)] and not perso.called,
                 (phrase, r, ouvre.call_args_list, perso.call_count))
    for p in ("ouvre tes réglages", "affiche les paramètres de Jarvis"):
        ouvre.reset_mock()
        perso.reset_mock()
        verifier(d.reglages(d._simple(p)) and perso.call_count == 1 and not ouvre.called, p)
    for p in ("n'ouvre pas les paramètres du Bluetooth", "ouvre pas les paramètres du son",
              "ouvre les paramètres du Bluetooth de ma télé", "ouvre les paramètres de son de Spotify"):
        ouvre.reset_mock()
        perso.reset_mock()
        b.c._attente = None
        r = b.c.commande_instantanee([p])
        verifier(not ouvre.called and not perso.called and ("pas " in p or "?" in str(r)), (p, r))
    ouvre.side_effect = OSError("essai")
    r = d.reglages("ouvre les parametres du bluetooth")
    verifier(ouvre.called and "arrive pas" in str(r) and not perso.called,r)
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)

