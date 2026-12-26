"""Questions d'état locales et restitution d'un onglet sur un PC simulé."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent))
import bac_a_sable as b
import jarvis_musique as musique
import jarvis_web as web
import jarvis_pratique as pratique
c=b.c
ok=[]
def check(n,v):
    ok.append(bool(v))
    if not v:print("RATÉ",n)
def dit(q):
    _,r,effets=b.essayer(q)
    check("aucun effet externe "+q,not effets)
    return str(r or "").lower()
with patch.object(musique,"_lire",return_value=[dict(etat="Playing",titre="Brume bleue",artiste="Lune",appli="Spotify",courante=True)]) as lectures,patch.object(musique,"_son",return_value=[]),patch.object(web,"navigateur_actif",return_value=True) as actif,patch.object(pratique,"_premiere_fenetre",return_value=42) as fenetre,patch.object(pratique,"touches",return_value=6) as touches,patch.object(pratique,"_plus_tard") as differe:
    for mode in [True,False]:
        with patch.object(c,"MODE_LEGER",mode):
            for q in ["est-ce que tu es en mode léger","tu es en mode léger ?","quel mode de reconnaissance utilises-tu","est-ce que le mode léger est activé","es-tu en mode normal"]:
                r=dit(q)
                check((q,r),("mode léger" if mode else "mode normal") in r)
    for q in ["qu'est-ce qui est en train de jouer","quelle musique est en cours de lecture","quel morceau est en train de passer","quel titre joue en ce moment","qu'est-ce qui joue"]:
        r=dit(q)
        check((q,r),"brume bleue" in r)
    for q in ["qu'est-ce qui est en train de jouer à la télé","qui est en train de jouer au foot","quelle musique est en cours de lecture demain","qu'est-ce qui est en train de jouer dans le jardin"]:
        check(q,musique.commande(q) is None)
    for q in ["rouvre l'onglet que je viens de fermer","rétablis le dernier onglet fermé","restaure l'onglet fermé par erreur","rouvre l'onglet que j'ai fermé"]:
        touches.reset_mock()
        r=dit(q)
        check((q,r),touches.call_count==1 and touches.call_args.args==(pratique.CTRL,pratique.MAJ,0x54))
    touches.reset_mock()
    with patch.object(pratique,"_premiere_fenetre",side_effect=__import__("itertools").cycle([11,12])):
        dit("rouvre l'onglet fermé")
    check("fenêtre différente",not touches.called)
    for module, champ in [(c.jarvis_enfant,"actif"),(c.jarvis_extras,"invite")]:
        with patch.object(module,champ,return_value=True):
            pratique.restaurer_onglet("rouvre l'onglet fermé")
            check("confidentialité",not touches.called)
    actif.return_value=False
    touches.reset_mock()
    r=dit("rouvre l'onglet que je viens de fermer")
    check(("sans navigateur",r),"navigateur" in r and not touches.called and not differe.called)
    for q in ["ne rouvre pas l'onglet que je viens de fermer","comment restaurer un onglet fermé","rouvre l'onglet fermé sur l'autre PC"]:
        check(q,pratique.commande_raccourci(q) is None)
    check("aucune touche",not touches.called and not differe.called)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
