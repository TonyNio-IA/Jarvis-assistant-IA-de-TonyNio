"""Ne jamais transformer un pronom sans contexte en Ctrl+X. Aucun clavier réel."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_pratique as p, jarvis_contexte as ctx, jarvis_commandes as c
ok=[]
def check(v,q):
    ok.append(bool(v))
    print("OK" if v else "RATE",q)
with patch.object(p,"_plus_tard") as clavier,patch.object(p,"touches") as touches:
    for q in ("coupe ça","coupe ca","couper ça","coupe","coupe cela"):
        ctx.nouvelle_conversation()
        clavier.reset_mock()
        local,r,effets=b.essayer(q)
        check(local and "?" in str(r) and not effets and not clavier.called and not touches.called,(q,r,effets))
    for q in ("coupe le texte","coupe la sélection"):
        clavier.reset_mock()
        b.essayer(q)
        check(clavier.call_count==1 and clavier.call_args.args==(p.CTRL,0x58),q)
    clavier.reset_mock()
    b.essayer("monte le volume")
    local,r,effets=b.essayer("coupe ça")
    check(local and not clavier.called and "son : coupé" in effets,("volume",r,effets))
    for q in ("coupe ça","coupe-le"):
        check(ctx.reecrire(q,"monte le son de la télé",3,"a","a")==("commande","coupe le son de la télé"),q)
    for reset in (ctx.invalider_choix,ctx.nouvelle_conversation):
        p.commande_calcul("combien font 6 fois 7")
        reset()
        check(p.commande_calcul("fois deux") is None,reset.__name__)
        c._derniere_locale.update(media="fictif",piece_maison="fictif",navigateur="fictif",contexte_nav={"profil":"x"})
        reset()
        check(not any(c._derniere_locale.get(k) for k in ("media","piece_maison","navigateur","contexte_nav")),reset.__name__)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
