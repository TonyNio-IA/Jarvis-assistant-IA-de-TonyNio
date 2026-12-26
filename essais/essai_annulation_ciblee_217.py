"""Annulation ciblée sur liste fictive partagée."""
import sys, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
c = b.c
now = time.time()
def entree(n, message, pour="A"):
    return dict(pour=pour, debut=now+n-100, quand=now+1000-n, message=message)
a = entree(1, "Rappel : garage.")
d = dict(entree(2, "Rappel : fleurs."), repete=[1])
z = entree(3, "Rappel : secret.", "B")
m = entree(4, "Le minuteur du riz.", "B")
t = entree(5, "Le minuteur du riz.")
l = entree(6, "Il est huit heures, c'est l'heure de te réveiller.")
base = [d,a,z,m,t,l]
ok = []
def controle(q, retires, liste=base):
    with patch.object(c, "_pour_qui", return_value="A"), patch.object(c, "_lire_rappels", return_value=list(liste)), patch.object(c, "_ecrire_rappels") as e:
        _, reponse, effets = b.essayer(q)
        valide = (e.call_count == 1 and e.call_args.args[0] == [r for r in liste if r not in retires]) if retires else not e.called
        ok.append(valide and not effets and bool(reponse))
        if not ok[-1]:
            print("RATÉ", q, reponse, e.call_count)
for q, cible in [
    ("supprime mon dernier rappel", [d]), ("annule le prochain rappel", [d]),
    ("annule mon rappel", []), ("annule tous mes rappels", []),       # 2.23 : tout effacer demande un « oui »
    ("efface mes rappels", []), ("annule ma dernière alarme", [l]),
    ("supprime le rappel du garage", [a]), ("supprime le rappel du jardin", []),
    ("ne supprime pas mon rappel", []), ("annule mes rappels sauf le garage", []),
    ("supprime le rappel de demain", []), ("annule les minuteurs", [t]),
    ("annule le minuteur", [t]), ("supprime mes alarmes", [l])]:
    controle(q, cible)
controle("supprime mon dernier rappel", [], [a,dict(d,debut=a["debut"])])
controle("supprime mon dernier rappel", [], [a,dict(d,debut=None)])
controle("annule mon rappel", [a], [a,m,z])
controle("annule le minuteur", [], [m])
controle("supprime mon dernier rappel", [a], [a,dict(d,quand=now-20)])
controle("supprime mon dernier rappel", [d], [d,dict(a,quand=now+5)])
controle("annule mon prochain rappel", [a], [a,dict(d,quand=now+1800)])
with patch.object(c, "_lire_rappels", return_value=base), patch.object(c, "_ecrire_rappels") as e:
    for phrase, action in [("annule tous mes rappels", c._commande_rappel), ("annule les minuteurs", c._arret_minuteur)]:
        with patch.object(c, "_pour_qui", side_effect=["A","B"]):
            ok.append("annul" in action(phrase) and not e.called)
    with patch.object(c, "_pour_qui", return_value="A"):
        r = c._commande_rappel("quels sont mes rappels")
        ok.append("secret" not in r and "garage" in r and not e.called)
demain = c.datetime.datetime.now() + c.datetime.timedelta(days=1)
def a_heure(h):
    return demain.replace(hour=h, minute=0, second=0, microsecond=0).timestamp()
cinq = dict(a, quand=a_heure(5))
neuf = dict(a, quand=a_heure(9))
autre = dict(z, quand=a_heure(9))
controle("peux-tu supprimer le rappel de 5 heures demain matin", [cinq], [cinq, neuf])
controle("désactive le rappel de neuf heures", [neuf], [neuf, autre])
controle("désactive le rappel de neuf heures", [], [neuf, dict(neuf, message="autre")])
controle("désactive le rappel de neuf heures", [], [autre])
hebdo = dict(neuf, repete=[1])            # 2.23 : un seul rappel à cette heure : il est retiré, et sa répétition est dite
controle("désactive le rappel de neuf heures", [hebdo], [hebdo])
with patch.object(c, "_lire_rappels", return_value=[]), patch.object(c, "_ecrire_rappels") as e:
    _, rep, effets = b.essayer("lance-moi un rappel pour neuf heures")
    ok.append(e.called and time.localtime(e.call_args.args[0][-1]["quand"])[3:5] == (9,0))
    if not ok[-1]:
        print("RATÉ heure", rep)
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
