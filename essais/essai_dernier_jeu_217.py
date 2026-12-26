"""Le dernier jeu demandé à Jarvis, sur une bibliothèque entièrement fictive."""
import io, contextlib, sys, os
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_permissions as droits
c=b.c
ok=[]
def check(s,cond):
    ok.append(bool(cond))
    if not cond: print("NON",s)
def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""
jeu=("Étoile 3","steam://rungameid/123")
with patch.object(c,"_jeu_steam",return_value=jeu) as trouver, patch.object(c.os,"startfile") as ouvrir:
    for phrase in ("lance mon dernier jeu","quel est le dernier jeu auquel j'ai joué"):
        r=dit(phrase)
        check("sans historique "+phrase, "titre" in r and not ouvrir.called and not trouver.called)
    dit("lance Étoile 3 sur Steam")
    check("2.23 : rien avant le oui",not ouvrir.called and c.confirmation_en_attente())
    dit("oui")
    check("transmis",ouvrir.call_count==1 and ouvrir.call_args.args==(jeu[1],))
    ouvrir.reset_mock()
    r=dit("quel est le dernier jeu auquel j'ai joué")
    check("information",jeu[0] in r and "demand" in r and not ouvrir.called and not c.confirmation_en_attente())
    for reponse in ("non","oui","changement","session"):
        r=dit("relance mon dernier jeu")
        check("attente "+reponse, jeu[0] in r and c.confirmation_en_attente() and not ouvrir.called)
        if reponse=="changement": trouver.return_value=(jeu[0],"steam://rungameid/789")
        if reponse=="session": droits.changer_session()
        dit("non" if reponse=="non" else "oui")
        check("accord "+reponse, ouvrir.call_count==(1 if reponse=="oui" else 0))
        ouvrir.reset_mock()
        trouver.return_value=jeu
    check("nouvelle session", jeu[0] not in dit("lance mon dernier jeu") and not c.confirmation_en_attente())
    dit("lance Étoile 3 sur Steam")
    dit("oui")
    ouvrir.reset_mock()
    r=dit("lance mon dernier jeu sur Epic Games")
    check("plateforme",not ouvrir.called and not c.confirmation_en_attente() and jeu[0] not in r and "titre" in r)
    with patch.object(c.jarvis_extras,"invite",return_value=True):
        check("invité",jeu[0] not in dit("lance mon dernier jeu") and not ouvrir.called and not c.confirmation_en_attente())
    with patch.object(c.jarvis_enfant,"actif",return_value=True):
        check("enfant",jeu[0] not in dit("lance mon dernier jeu") and not ouvrir.called and not c.confirmation_en_attente())
print(sum(ok),len(ok))
assert all(ok)
