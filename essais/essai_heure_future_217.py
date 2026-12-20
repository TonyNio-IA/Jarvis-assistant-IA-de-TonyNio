# -*- coding: utf-8 -*-
"""2.17 (objectifs 1 et 2) : « quelle heure il sera dans trois heures » rend l'heure qu'il SERA (avant : l'heure qu'il
est, donc une réponse fausse) ; « deux cents grammes en kilos » est converti (le nombre en lettres de plusieurs mots
était coupé). Horloge fixée, bac à sable, aucun réseau."""
import contextlib, datetime, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_eventail as E, jarvis_pratique as P
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(b.essayer(q)[1])


T = datetime.datetime(2026, 12, 19, 21, 50)
for q, attendu in [("quelle heure il sera dans trois heures", "Dans 3 heures, il sera 0 heure 50, demain."),
                   ("il sera quelle heure dans vingt minutes", "Dans 20 minutes, il sera 22 heures 10."),
                   ("quelle heure sera-t-il dans une heure et demie", "Dans 1 heure et demie, il sera 23 heures 20."),
                   ("dis-moi quelle heure il sera dans 10 minutes", "Dans 10 minutes, il sera 22 heures."),
                   ("quelle heure il sera dans 2 h 15", "Dans 2 heures 15, il sera 0 heure 05, demain."),
                   ("quelle heure il sera dans quarante-huit heures", "Dans 48 heures, il sera 21 heures 50, après-demain.")]:
    r = E.commande(q, q, maintenant=T)
    verifier(r == attendu, f"« {q} » → {attendu}", r)
for q in ["quelle heure il sera dans longtemps", "quelle heure il sera dans zéro minute", "quelle heure il sera dans trois semaines", "quelle heure il sera demain",
          "il sera quelle heure à tokyo dans une heure", "quelle heure il sera dans dix mille heures"]:
    verifier(E._heure_dans(E._phrase(q), T) is None, f"« {q} » : pas de calcul d'heure", E._heure_dans(E._phrase(q), T))
r = moteur("quelle heure il sera dans trois heures")
verifier(r.startswith("Dans 3 heures, il sera "), "moteur : l'heure future, plus l'heure actuelle", r)
r = moteur("il sera quelle heure dans vingt minutes")
verifier(r.startswith("Dans 20 minutes, il sera "), "moteur : « il sera quelle heure dans vingt minutes »", r)
for q in ["quelle heure est-il", "il est quelle heure", "dis-moi l'heure", "quelle heure il est"]:
    r = moteur(q)
    verifier(r.startswith("Il est "), f"moteur : « {q} » → l'heure actuelle, comme avant", r)

for q, attendu in [("convertis deux cents grammes en kilos", "0,2"), ("combien font deux cent cinquante grammes en kilos", "0,25"),
                   ("convertis mille cinq cents mètres en kilomètres", "1,5"), ("convertis trois kilomètres en mètres", "3000"),
                   ("convertis 500 grammes en kilos", "0,5"), ("convertis trente-cinq centimètres en millimètres", "350")]:
    r = P.commande_conversion(q)
    verifier(r and attendu in r.replace("\u202f", "").replace(" 000", "000"), f"« {q} » → {attendu}", r)
for q, attendu in [("convertis vingt et un centimètres en millimètres", "210"), ("convertis trente et un kilomètres en mètres", "31000"),
                   ("combien font soixante et un grammes en kilos", "0,061"), ("convertis cent vingt et un mètres en kilomètres", "0,121")]:
    r = P.commande_conversion(q)
    verifier(r and attendu in r.replace("\u202f", "").replace(" 000", "000"), f"« {q} » → {attendu}", r)
for q in ["convertis vingt et un chats en chiens", "convertis et un mètre en kilomètres"]:
    verifier(P.commande_conversion(q) is None, f"« {q} » : pas une conversion", P.commande_conversion(q))
for q in ["convertis deux chats en chiens", "convertis cents grammes", "mets deux cents grammes en avant"]:
    verifier(P.commande_conversion(q) is None, f"« {q} » : pas une conversion", P.commande_conversion(q))
r = moteur("convertis deux cents grammes en kilos")
verifier("0,2" in r, "moteur : « convertis deux cents grammes en kilos »", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
