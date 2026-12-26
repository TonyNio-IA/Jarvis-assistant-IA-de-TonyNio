# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 2) : envoi des rapports.
- deux envois en même temps (manuel + automatique), avec des événements ajoutés PENDANT la transmission :
  aucun événement perdu, aucun envoyé deux fois ;
- panne réseau prolongée : le journal ne dépasse pas sa taille, mais il n'est plus effacé en entier (les plus récents
  sont gardés).
Rien ne part sur Internet : l'envoi est remplacé par une fausse fonction. Dossier provisoire."""
import json
import os
import sys
import tempfile
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_rapports_envoi_")
sys.path.insert(0, RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_rapports as R

rep = tempfile.mkdtemp(prefix="essai_rapports_envoi_j_")
R.JOURNAL = os.path.join(rep, "rapports_journal.jsonl")
R.FICHIER = os.path.join(rep, "rapports.json")
R.choisir_niveau("complet")                     # 2.23 : rien ne part avant un choix
R.regler("compteur", False)
ok = total = 0


def verifier(cond, texte, detail=""):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK   " if cond else "RATÉ ") + texte + ("" if cond else f"  [{detail}]"))


def lignes():
    try:
        return [json.loads(l) for l in open(R.JOURNAL, encoding="utf-8") if l.strip()]
    except OSError:
        return []


from unittest.mock import patch, MagicMock

fige = list(R._blocages_gardien(["[gardien 21/12 13:15:12] Jarvis est figé (son affichage ne bat plus depuis 305 s) : arrêt",
                                  "Entendu : Jarvis est figé (son affichage ne bat plus depuis 540 s)"]))
verifier(fige == [dict(heure_incident="21/12 13:15:12", sans_battement_s=305)], "blocage réel du gardien uniquement")
traces = R._chronologie([dict(t=i, genre="reponse", par="local", demande="secret", duree_s=0.1)
                         for i in range(2999)] + [dict(t=3000, genre="blocage", **fige[0])])
verifier(len(traces) == 3000 and "secret" not in str(traces) and traces[-1]["sans_battement_s"] == 305,
         "3000 événements sans texte personnel")
def retour(d):
    m = MagicMock()
    m.__enter__.return_value.read.return_value = json.dumps(d).encode()
    return m

gros = dict(genre="rapport", niveau="complet", chronologie=traces, conversations=["é"*1200]*1000+["récente"])
R._ajuster_rapport(gros, R._BUDGET_RAPPORT)
with patch.object(R, "DEPOT", "https://exemple.invalid"), patch.object(R, "ouvrir_relais",
        side_effect=[retour(dict(ok=False, raison="trop gros")), retour(dict(ok=True))]) as relais:
    verifier(R._envoyer(gros), "ancien dépôt accepte le repli")
    a, b = [appel.args[0].data for appel in relais.call_args_list]
    verifier(1024**2 < len(a) <= R._BUDGET_RAPPORT and len(b) <= R._BUDGET_ANCIEN
             and json.loads(b)["format_reduit"] and json.loads(b)["conversations"][-1] == "récente"
             and "format_reduit" not in gros, "plafonds en octets et conservation du dernier échange")
with patch.object(R, "DEPOT", "https://exemple.invalid"), patch.object(R, "ouvrir_relais",
        return_value=retour(dict(ok=False, raison="id"))) as relais:
    verifier(not R._envoyer(gros) and relais.call_count == 1, "aucun repli sur un autre refus")

envois = []


def construire():                     # le rapport = la liste des numéros d'événements présents dans le journal
    ks = [e["k"] for e in lignes() if "k" in e]
    return {"genre": "rapport", "ks": ks}, len(ks)


def lent(d):                          # un envoi qui prend du temps (réseau lent)
    time.sleep(0.6)
    envois.append(list(d.get("ks") or []))
    return True


R.construire_rapport = construire
R._envoyer = lent
k = [0]


def ajouter(n):
    for _ in range(n):
        R.noter("essai", k=k[0])
        k[0] += 1


# ---- 1. deux envois en même temps, et des événements ajoutés pendant la transmission
ajouter(20)
t1 = threading.Thread(target=R.envoyer_rapport, kwargs={"force": True})
t2 = threading.Thread(target=R.envoyer_rapport, kwargs={"force": True})
t1.start()
time.sleep(0.1)
t2.start()
pendant = threading.Thread(target=lambda: [ajouter(1) or time.sleep(0.05) for _ in range(10)])
pendant.start()
for t in (t1, t2, pendant):
    t.join()
R._envoyer = lambda d: envois.append(list(d.get("ks") or [])) or True
R.envoyer_rapport(force=True)                    # un dernier envoi : tout ce qui restait
envoyes = [x for e in envois for x in e]
restants = [e["k"] for e in lignes() if "k" in e]
verifier(sorted(set(envoyes) | set(restants)) == list(range(k[0])), "aucun événement perdu",
         sorted(set(range(k[0])) - set(envoyes) - set(restants)))
verifier(len(envoyes) == len(set(envoyes)), "aucun événement envoyé deux fois",
         sorted(x for x in set(envoyes) if envoyes.count(x) > 1))
verifier(not restants, "à la fin, le journal est vide (tout est parti)", restants)

# ---- 2. panne réseau prolongée : le journal est limité, mais garde les plus récents
envois.clear()
R._envoyer = lambda d: False
R._dernier_envoi["refus"] = False
gros = "x" * 400
with open(R.JOURNAL, "w", encoding="utf-8") as f:
    for i in range(6000):                         # ~2,5 Mo
        f.write(json.dumps({"genre": "essai", "k": 100000 + i, "t": 0, "texte": gros}) + "\n")
avant = os.path.getsize(R.JOURNAL)
R.envoyer_rapport(force=True)
apres = os.path.getsize(R.JOURNAL) if os.path.exists(R.JOURNAL) else 0
ks = [e["k"] for e in lignes()]
verifier(avant > 2_000_000 and 0 < apres <= 2_000_000, "panne prolongée : journal réduit sans être effacé",
         (avant, apres))
verifier(ks and ks[-1] == 105999 and ks == sorted(ks), "les événements les plus récents sont gardés, dans l'ordre",
         ks[-1:] if ks else ks)
verifier(all(isinstance(e, dict) for e in lignes()), "le journal réduit se relit ligne à ligne (aucune ligne coupée)")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
