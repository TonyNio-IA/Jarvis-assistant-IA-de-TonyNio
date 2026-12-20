"""Pas de bascule globale quand un lecteur précis est demandé. Windows simulé."""
import sys, types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_musique as m, jarvis_demandes1412 as d
c=b.c
ok=[]
def verifier(q,res):
    ok.append(bool(res))
    if not res: print("RATÉ",q)
def tour(q):
    b.bloque.clear()
    r=c.commande_instantanee([q],annoncer=lambda *a,**k:None)
    return str(r)
with patch.object(c,"_touche") as globale, patch.object(d,"_touche") as touche, patch.object(d,"_etat_son",return_value="muet"), patch.object(m,"_piloter_session",create=True,return_value="confirme") as pilote:
    for phrase,lecteur,action in [
        ("mets Spotify en pause","spotify","pause"),("mets la musique en pause sur Deezer","deezer","pause"),
        ("reprends la lecture sur VLC","vlc","lecture"),("sur Spotify, mets en pause","spotify","pause"),
        ("reprends Apple Music","apple music","lecture"),("mets en pause la musique sur Spotify","spotify","pause"),
        ("sur Deezer reprends la lecture","deezer","lecture"),("pause sur VLC","vlc","pause")]:
        pilote.reset_mock()
        r=tour(phrase)
        verifier((phrase,r[:55]),pilote.call_count==1 and pilote.call_args.args==(lecteur,action) and not b.bloque and not touche.called and not globale.called and "confirm" in r.lower())
        touche.reset_mock()
        globale.reset_mock()
    for etat,fragment in [("absent","identifi"),("ambigu","plusieurs"),("deja","déjà"),("refuse","refus"),("incertain","confirmer"),("erreur","vérifier")]:
        pilote.return_value=etat
        pilote.reset_mock()
        r=tour("mets la musique en pause sur Spotify")
        verifier((etat,r[:70]),fragment in r.lower() and pilote.call_count==1 and not touche.called and not globale.called and not b.bloque)
    for q in ["ne mets pas Spotify en pause","comment mettre Spotify en pause","si tu mets Spotify en pause","mets une chanson sur Spotify","mets la télé en pause","sur Spotify, mets en pause puis éteins le PC"]:
        pilote.reset_mock()
        verifier(q,m.lecture_ciblee(q) is None and not pilote.called)
    for mod, nom in [(c.jarvis_extras,"invite"),(c.jarvis_enfant,"actif")]:
        with patch.object(mod,nom,return_value=True):
            pilote.reset_mock()
            r=tour("mets la musique en pause sur Deezer")
            verifier("profil protégé",not pilote.called and not touche.called and not globale.called and not b.bloque)
    with patch.object(d,"_etat_son",return_value="ferme"), patch.object(d,"_ouverture",{"service":"","quand":0}):
        pilote.return_value="absent"
        appels=[]
        for _ in range(2):
            r=m.lecture_ciblee("lance la musique sur Spotify",relancer=lambda p: appels.append(p) or "Ouverture demandée.")
            verifier("pas de lecture inventée","Lecture confirmée" not in r and not touche.called and not globale.called)
        verifier("une seule ouverture",appels==["ouvre spotify"])
        m.lecture_ciblee("pause sur Deezer",relancer=appels.append)
        verifier("ne pas ouvrir en pause",appels==["ouvre spotify"])
    for service in m._LECTEURS_CIBLES:
        for action,methode in [("pause","TryPauseAsync"),("lecture","TryPlayAsync")]:
            script=m._script_session(service,action)
            verifier(service, methode in script and "TryToggle" not in script and "__LECTEUR__" not in script)
with patch.object(m.subprocess,"run") as run:
    run.return_value=types.SimpleNamespace(returncode=0,stdout=b"JARVIS-SESSION:confirme")
    verifier("réponse",m._piloter_session("spotify","lecture")=="confirme")
    run.return_value=types.SimpleNamespace(returncode=1,stdout=b"JARVIS-SESSION:confirme")
    verifier("échec",m._piloter_session("spotify","lecture")=="erreur")
    run.side_effect=m.subprocess.TimeoutExpired("fictif",11)
    verifier("délai",m._piloter_session("spotify","lecture")=="erreur")
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
