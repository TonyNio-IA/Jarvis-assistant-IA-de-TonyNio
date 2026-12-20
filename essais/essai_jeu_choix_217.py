"""Les lanceurs partagent un titre fictif. Aucun démarrage ni accès au registre."""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
c = bac.c
base = Path(bac.DOSSIER)
jeu = base / "Nova"
jeu.mkdir()
exe = jeu / "nova.exe"
exe.touch()
client = base / "client.exe"
client.touch()
riot = base / "Riot Games"
(riot / "Metadata" / "valorant.live").mkdir(parents=True)
(riot / "RiotClientInstalls.json").write_text(json.dumps({"rc_default":str(client)}))
ubi = {"123":{"InstallDir":str(jeu)}}
gog = {"456":{"gameName":"Nova","exe":str(exe)}}
reg = {r"SOFTWARE\Ubisoft\Launcher\Installs":ubi, r"SOFTWARE\GOG.com\Games":gog}
os.environ["ProgramData"] = str(base)
erreurs = []
with patch.object(c, "_lire_registre", side_effect=lambda cle:reg.get(cle,{})), \
     patch.object(c, "_menu_demarrer", return_value={}), patch.object(c, "_store", {}), \
     patch.object(c, "applications_connues", return_value={}), \
     patch.object(c, "_programme_sans_raccourci", return_value=None), \
     patch.object(c, "_application_windows", return_value=None), \
     patch.object(c, "_dossier_steam", return_value=None), \
     patch.object(c.jarvis_enfant,"actif",return_value=False) as enfant, \
     patch.object(c.jarvis_extras,"invite",return_value=False) as invite, \
     patch.object(c.os,"startfile") as ouvrir, patch.object(c.subprocess,"Popen") as processus:
    def tester(t, cible=None, passage=False):
        ouvrir.reset_mock()
        processus.reset_mock()
        if passage:
            _, r, effets = bac.essayer(t)
            assert not effets, effets
        else:
            r = c._commande_ouvrir(t)
        appels = [a.args[0] for a in ouvrir.call_args_list + processus.call_args_list]
        if appels != ([] if cible is None else [cible]) or not r:
            erreurs.append((t, appels, str(r)[:60]))
    tester("lance nova")
    tester("lance nova sur gog",str(exe))
    tester("ouvre mon jeu nova via gog galaxy",str(exe))
    tester("lance nova avec ubisoft connect","uplay://launch/123/0")
    tester("lance nova sur riot")
    tester("lance nova sur steam")
    tester("lance nova sur epic")
    tester("ouvre valorant avec riot client",[str(client),"--launch-product=valorant","--launch-patchline=live"])
    tester("lance nova sur gog",str(exe),True)
    tester("ouvre nova avec ubisoft","uplay://launch/123/0",True)
    enfant.return_value = True
    tester("lance nova sur gog")
    enfant.return_value = False
    invite.return_value = True
    tester("ouvre nova avec ubisoft")
    invite.return_value = False
    gog["457"] = {"gameName":"Nova","exe":str(client)}
    tester("ouvre nova avec gog")
    gog.clear()
    tester("lance nova sur gog")
    tester("lance nova","uplay://launch/123/0")
    tester("lance nova avec ea app")
    tester("lance nova sur battle.net")
    tester("ouvre nova sur xbox")
    ubi.clear()
    gog["100"] = {"gameName":"Orbite 2","exe":str(exe)}
    assert not c._jeu_lanceurs("orbite 3")
    assert not c._jeu_lanceurs("orbite 20")
    assert c._jeu_lanceurs("orbite 2")[1] == str(exe)
    manifestes = base / "Epic/EpicGamesLauncher/Data/Manifests"
    manifestes.mkdir(parents=True)
    for i in ("1","2"):
        (manifestes / (i + ".item")).write_text(json.dumps({
            "DisplayName":"Orbite 2", "AppName":"jeu"+i, "CatalogNamespace":"jeu", "CatalogItemId":i}))
    tester("lance orbite 2")
    tester("lance orbite 2 sur epic")
    tester("lance orbite 2 sur gog",str(exe))
    assert not c._jeu_epic("orbite 3")
    (riot / "Metadata" / "valorant.beta").mkdir()
    tester("ouvre valorant avec riot client")
    tester("lance nova avec riot games")
for e in erreurs:
    print("ECHEC", e)
assert not erreurs, len(erreurs)
print("OK titres partagés, choix explicite, profils et plateformes absentes")

