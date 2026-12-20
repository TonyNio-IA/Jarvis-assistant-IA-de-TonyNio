"""Une correction change le plan avant toute action, sur des outils et des profils fictifs."""
import os, sys
from unittest.mock import Mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_multi as M
import jarvis_profils_navigateur as nav
import jarvis_web
from copy import deepcopy

nav.profils = lambda p: [("a", "Travail Nord"), ("b", "Atelier 1"), ("c", "Maison")]
jarvis_web.navigateur_installe = lambda p: True
initial = deepcopy(b.c.jarvis_comprendre._sujet)
erreurs = []
total = 0
for nom in ("Chrome", "Firefox", "Brave"):
    x = f"{nom} sur le profil Maison"
    for q, voulu in [
        (f"ouvre {x}, merci", "c"), (f"peux-tu ouvrir {x} ?", "c"),
        (f"ouvre {x}, non merci", None), (f"ouvre {x} enfin non", None),
        (f"ouvre {x}, attends", None), (f"ouvre {x}, non !", None),
        (f"si je dis ouvre {x} que se passe-t-il ?", None),
        (f"comment ouvrir {x} ?", None),
        (f"ouvre {x}, à la place ouvre {nom} sur le profil Atelier 1", "b"),
        (f"ouvre {x}, non ouvre {nom} sur le profil Travail Nord", "a"),
        (f"ne lance pas {x}", None), (f"ouvre {x}, finalement laisse tomber", None)
    ]:
        b.c.jarvis_comprendre._sujet = deepcopy(initial)
        nav.lancer = Mock(return_value=True)
        ok, rep, effets = b.essayer(q)
        appels = [(a.args[0], a.args[1]) for a in nav.lancer.call_args_list]
        total += 1
        if appels != ([(nav._programme(nom), voulu)] if voulu else []) or effets:
            erreurs.append((q, appels, str(rep)[:55], effets))
print("Parcours", total, "erreurs", len(erreurs))
for ligne in erreurs[:6]:
    print(ligne)
assert not erreurs

for action in ("ouvre YouTube et cherche la météo", "allume la télé et monte son volume",
               "lance Satellite sur GOG", "mets le volume à 30", "éteins le salon"):
    for fin in (" non", ", non merci beaucoup", " attends", ", enfin non !"):
        plan = M.analyser(action + fin, None)
        assert plan and plan["type"] == "reponse" and "annule" in plan["texte"], (action, fin, plan)
    remplace = M.analyser(action.split(" et ")[0] + ", à la place ouvre Firefox", None)
    assert [e["t"] for e in remplace["etapes"]] == ["ouvre firefox"], remplace
for libre in ("dicte non merci", "écris à Alex non merci", "ouvre « Non merci »"):
    assert M.analyser(libre, None)["type"] == "libre"
for simple in ("ouvre le dossier à la place de celui-ci", "ouvre la place du marché", "ouvre mon fichier non signé"):
    plan = M.analyser(simple, None)
    assert not plan or plan["type"] != "reponse" or "annule" not in plan["texte"]
print("OK retraits, substitutions, contenus libres")

