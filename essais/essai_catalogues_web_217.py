"""Catalogues locaux fictifs. Un défaut de lecture ne doit pas choisir le seul profil restant."""
import sys, tempfile, os, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jarvis_profils_navigateur as p
ok = []
def verifier(nom, bon):
    ok.append(bool(bon))
    if not bon:
        print("RATÉ", nom)
with tempfile.TemporaryDirectory() as dossier, patch.dict(os.environ, {"LOCALAPPDATA":dossier,"APPDATA":dossier}), \
        patch.object(p,"_restreint",return_value=False), patch.object(p.jarvis_web,"navigateur_installe",return_value="test.exe"), \
        patch.object(p.jarvis_web,"lancer_navigateur",return_value=True) as ouvrir:
    base=Path(dossier,p.CHROMIUM["chrome"][1])
    base.mkdir(parents=True)
    state=base/"Local State"
    def controler(cas,q):
        ouvrir.reset_mock()
        try:
            r=p.commande(q)
        except Exception as exc:
            verifier((cas,type(exc).__name__),False)
        else:
            verifier(cas,bool(r) and not ouvrir.called)
    for i,brut in enumerate([[],None,{"profile":True},{"profile":{"info_cache":["Default"]}}]):
        state.write_text(json.dumps(brut),encoding="utf8")
        controler(i,"ouvre Chrome avec mon profil pro")
    for i,info in enumerate([None,3,["B"],{"name":["Pro"]},{"name":"Travail\nBureau"},{"name":False}]):
        state.write_text(json.dumps({"profile":{"info_cache":{"Default":{"name":"Travail"},"Profile 1":info}}}),encoding="utf8")
        controler(("partiel",i),"ouvre Chrome avec le profil Travail")
    ff=Path(dossier,"Mozilla","Firefox","profiles.ini")
    ff.parent.mkdir(parents=True)
    for i,fin in enumerate(["Name=SansChemin","Path=Profil2","Name=50% pro\nPath=abc\n[Section","Name=Nom\nPath="]):
        ff.write_text("[Profile0]\nName=Travail\nPath=abc\n[Profile1]\n"+fin,encoding="utf8")
        controler(("firefox",i),"ouvre Firefox avec le profil Travail")
    ff.write_text("[Profile0]\nName=50% pro\nPath=abc\n",encoding="utf8")
    try:
        verifier("nom avec pourcentage",p.profils("firefox")==[("abc","50% pro")])
    except Exception:
        verifier("nom avec pourcentage",False)
    for nom in ["Opera","Opéra","Opera GX","Internet Explorer"]:
        for q in ["ouvre {} avec le profil Travail","liste les profils de {}","ouvre Gmail dans {} avec mon profil pro"]:
            controler(q.format(nom),q.format(nom))
    verifier("hors profil",p.commande("ouvre Opera") is None)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
