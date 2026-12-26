from unittest.mock import patch
from pathlib import Path
import json,os,sys,contextlib
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
resultats=[]
import jarvis_commandes as c,jarvis_web
base=Path(b.DOSSIER)
steam=base/'client'
apps=steam/'steamapps'
(apps/'common'/'Orbite').mkdir(parents=True)
(apps/'appmanifest_876.acf').write_text('"appid" "876"\n"name" "Orbite"\n"StateFlags" "4"\n"installdir" "Orbite"\n')
epic=base/'Epic/EpicGamesLauncher/Data/Manifests'
epic.mkdir(parents=True)
(epic/'orbite.item').write_text(json.dumps(dict(DisplayName="Orbite",AppName="test",CatalogNamespace="jeu",CatalogItemId="id")))
nav=[]
garde=[]
_demander=c.demander_confirmation
def _garder(action):
    garde.append(action);_demander(action)
c.demander_confirmation=_garder
import jarvis_profils_navigateur as N
with contextlib.ExitStack() as pile:
    def mock(*a,**k):return pile.enter_context(patch.object(*a,create=True,**k))
    mock(c,"_dossier_steam",return_value=str(steam))
    mock(c,"_menu_demarrer",return_value={})
    mock(c,"_store",{})
    mock(c,"_lire_registre",return_value={})
    mock(jarvis_web,"navigateur_installe",return_value="fictif.exe")
    if N:
        mock(N,"profils",return_value=[("p1","Atlas"),("p2","Atlas Nord"),("p3","Atlas Sud")])
        mock(N,"lancer",side_effect=lambda prog,dossier,*a,**k:nav.append(prog+"/"+dossier) or True)
    pile.enter_context(patch.dict(os.environ,{"ProgramData":str(base)}))
    ouvrir=mock(os,"startfile")
    steamurl="steam://rungameid/876"
    epicurl="com.epicgames.launcher://apps/jeu%3Aid%3Atest?action=launch&silent=true"
    for t,att in [
        ("ouvre chrome avec le profil Atlas Nord","chrome/p2"),
        ("lance Firefox sur mon profil Atlas Sud","firefox/p3"),
        ("ouvre le profil Atlas de Chrome","chrome/p1"),
        ("ouvre chrome avec le profil Atlas Ouest",None),
        ("lance Chrome avec le profil Atlas Nord, non plutôt Atlas Sud","chrome/p3"),
        ("lance Firefox avec le profil Atlas, non merci",None),
        ("lance le jeu Orbite sur Steam",steamurl),
        ("ouvre Orbite via Epic Games",epicurl),
        ("sur Steam lance Orbite",steamurl),
        ("lance Orbite sur Epic Games, non plutôt Steam",steamurl),
        ("ouvre Orbite sur Steam, en fait non",None),
        ("lance Orbite sur Steam et pas sur Epic",steamurl),
        ("sur Steam, ouvre le jeu Orbite sur Epic",None),
        ("sur Epic Games, ne lance pas Orbite",None),
        ("ouvre Orbite sur Steam et pas sur Steam",None),
        ("lance Orbite via Epic et pas sur Epic Games",None),
        ("lance Orbite sur Steam, non plutôt Firefox",None),
        ("ouvre Chrome avec le profil Atlas Nord, non plutôt Atlas Ouest",None),
        ("lance Orbite sur Steam, non plutôt annule",None),
        ("ouvre Chrome avec le profil Atlas Nord, non plutôt ferme Firefox",None),
        ("sur Epic, ouvre Orbite",epicurl),
        ("via Steam, lance-moi Orbite",steamurl),
        ("ouvre Orbite sur Steam, pardon Epic Games",epicurl),
        ("sur Steam, ne démarre surtout pas le jeu Orbite",None),
        ("sur Epic Games, je ne veux pas ouvrir Orbite",None),
        ("sur Steam, annule et ouvre Orbite",None),
        ("dans Epic Games, si je dis lance Orbite",None)]:
        ouvrir.reset_mock();nav.clear()
        local,r,a=b.essayer(t)
        if att and att.startswith("steam:"):       # 2.23 (n° 385) : un « oui » avant de lancer un jeu Steam
            assert not ouvrir.called,t
            garde.pop()()
            a=[]
        appels=nav+[str(x.args[0]) for x in ouvrir.call_args_list]+a
        ok=local and not str(r).startswith("ERREUR") and appels==([att] if att else [])
        resultats.append(ok)
        if not ok:print("CAS",json.dumps([t,bool(ok),r,str(appels)[:105]],ensure_ascii=False),flush=True)
print(sum(resultats),len(resultats))
sys.exit(not all(resultats))
