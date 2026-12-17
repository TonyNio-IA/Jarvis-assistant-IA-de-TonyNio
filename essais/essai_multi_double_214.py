# -*- coding: utf-8 -*-
"""2.14 (audit du 17/12) points 1 et 2 : jarvis_multi.executer face aux exceptions.
  1. une étape qui produit son effet PUIS lève une exception n'est jamais « non comprise » : la phrase ne part pas
     vers l'assistant (risque de double exécution) ;
  2. si le contrôle des confirmations en attente lève une exception, les étapes suivantes sont suspendues."""
import os, sys
ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ici)
sys.path.insert(0, os.path.dirname(ici))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_multi as M

ok = []


def verifier(bon, quoi):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + quoi)


def plan(*etapes):
    return {"type": "plan", "ignorees": [], "etapes": [{"t": t, "libre": False, "depend": d} for t, d in etapes]}


effets = []


def effet_puis_erreur(t):
    effets.append(t)                     # l'effet a eu lieu...
    raise RuntimeError("panne après l'effet")   # ...puis l'exception


# 1a. une seule étape : effet puis exception
rep, n = M.executer(plan(("allume la télé", None)), effet_puis_erreur)
verifier(rep is not None, "effet puis exception : la phrase n'est PAS renvoyée à l'assistant (pas de double exécution)")
verifier(rep and "une erreur est survenue" in rep and "vérifiez" in rep, "la réponse dit qu'on ne sait pas si c'est fait")
verifier(effets == ["allume la télé"] and n == 0, "l'effet n'a eu lieu qu'une fois ; aucune action comptée comme réussie")

# 1b. deux étapes indépendantes : la seconde est quand même faite
effets.clear()
journal = []


def mixte(t):
    if t == "a":
        return effet_puis_erreur(t)
    journal.append(t)
    return "Fait " + t + "."


rep, n = M.executer(plan(("a", None), ("b", None)), mixte)
verifier(journal == ["b"] and n == 1 and "Fait b" in rep and "erreur" in rep, "étape suivante indépendante faite, erreur annoncée")

# 1c. étape dépendante de l'étape en erreur : sautée
journal.clear()
rep, n = M.executer(plan(("a", None), ("b", 0)), mixte)
verifier(journal == [] and "je ne l'ai pas fait" in rep, "étape dépendante de l'étape en erreur : sautée")

# 1d. contrôle : une étape non comprise (sans exception) part toujours vers l'assistant quand rien n'est fait
rep, n = M.executer(plan(("x", None)), lambda t: None)
verifier(rep is None and n == 0, "témoin : étape simplement non comprise -> l'assistant peut la traiter")

# 2. le contrôle des confirmations lève une exception : on suspend
lances = []


def faire(t):
    lances.append(t)
    return "Fait " + t + "."


def controle_en_panne():
    raise OSError("lecture impossible")


rep, n = M.executer(plan(("a", None), ("b", None), ("c", None)), faire, controle_en_panne)
verifier(lances == ["a"], f"contrôle en panne : seule la 1re étape est lancée ({lances})")
verifier(rep and "après votre réponse" in rep and "« b »" in rep and "« c »" in rep, "les étapes suspendues sont annoncées")
lances.clear()
rep, n = M.executer(plan(("a", None), ("b", None)), faire, lambda: False)
verifier(lances == ["a", "b"], "témoin : contrôle normal, tout est fait")

print(f"{sum(ok)} / {len(ok)} essais réussis.")
sys.exit(0 if all(ok) else 1)
