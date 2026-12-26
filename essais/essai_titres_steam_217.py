"""Bibliothèque locale fictive et titres arbitraires. Pas de client ni de registre réels."""
from pathlib import Path
import os, sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
c = bac.c
base = Path(bac.DOSSIER)
apps = base / "steamapps"
(apps / "common" / "Fictif").mkdir(parents=True)
f = apps / "appmanifest_515.acf"

def installer(titre, etat=4):
    f.write_text(f'"appid" "515"\n"name" "{titre}"\n"StateFlags" "{etat}"\n"installdir" "Fictif"\n',
                 encoding="utf-8")

erreurs = []
with patch.object(c, "_lire_registre", return_value={}), \
     patch.object(c, "_menu_demarrer", return_value={}), patch.object(c, "_store", {}), \
     patch.object(c, "applications_connues", return_value={}), \
     patch.object(c, "_programme_sans_raccourci", return_value=None), \
     patch.object(c, "_application_windows", return_value=None), \
     patch.object(c, "_dossier_steam", return_value=str(base)), \
     patch.object(c.jarvis_enfant,"actif",return_value=False) as enfant, \
     patch.object(c.jarvis_extras,"invite",return_value=False), \
     patch.dict(os.environ, {"ProgramData": str(base)}), \
     patch.object(c.os,"startfile") as ouvrir, patch.object(c.subprocess,"Popen") as processus:
    def tester(t, lancement=False):
        ouvrir.reset_mock()
        processus.reset_mock()
        c._attente = None
        c._commande_ouvrir(t)
        if ouvrir.called or processus.called:                     # 2.23 (n° 385) : rien avant le « oui »
            erreurs.append((t, "lancé sans accord"))
        if c.confirmation_en_attente():
            c._attente[0]()
        appels = [a.args[0] for a in ouvrir.call_args_list + processus.call_args_list]
        if appels != (["steam://rungameid/515"] if lancement else []):
            erreurs.append((t, appels))
    installer("Orbite 2")
    tester("lance orbite 2", True)
    tester("ouvre mon jeu orbite 2", True)
    tester("lance orbite 2 sur steam", True)
    tester("ouvre orbite 20")
    tester("ouvre orbite 2 avec epic")
    enfant.return_value = True
    tester("ouvre orbite 2")
    enfant.return_value = False
    installer("Orbite 2", 2)
    tester("lance orbite 2")
    installer("東京 2")
    tester("lance 東京 2 sur steam", True)
    tester("lance 京都 2 sur steam")
    tester("lance 2 sur steam")
    installer("Équinoxe")
    tester("ouvre equinoxe sur steam", True)
    installer("Aube")
    tester("lance aube", True)
    f.unlink()
    tester("lance aube")
assert not erreurs, erreurs
print("OK 13 contrôles bibliothèque Steam fictive")

