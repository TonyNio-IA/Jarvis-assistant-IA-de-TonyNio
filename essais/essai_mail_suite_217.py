# -*- coding: utf-8 -*-
"""2.17 (objectifs 1 et 3) : un mail commencé (« envoie un mail à mon patron ») n'avale plus la demande suivante quand
elle commence par « mets » (« mets à jour Windows », « mets la musique »). « mets que… », « mets-lui… », « dis-lui… »
restent le texte du mail. Aucune boîte reliée, aucun envoi, aucun réseau : bac à sable."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_mails as M
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def apres_brouillon(q):
    M._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
    b.c._derniere_locale.clear(); b.c._attente = None
    tours = []
    for phrase in ("envoie un mail à mon patron", q):
        del b.bloque[:]
        with contextlib.redirect_stdout(io.StringIO()):
            r = b.c.commande_instantanee([phrase], annoncer=lambda *a, **k: None)
        tours.append(str(r))
    b.c._attente = None
    return tours


def seul(q):
    M._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
    with contextlib.redirect_stdout(io.StringIO()):
        return str(b.essayer(q)[1])


MAIL = ("boîte mail", "mail", "patron")
for q in ["mets à jour windows", "mets le son à 30", "mets pause", "mets un minuteur de cinq minutes", "mets la suivante", "mets-toi en veille"]:
    t = apres_brouillon(q)
    verifier("écrive" in t[0], f"la question du mail est posée avant « {q} »", t)
    verifier(t[1] == seul(q) or not any(m in t[1] for m in ("boîte mail", "relie mes mails", "patron")), f"brouillon en attente : « {q} » garde sa réponse habituelle", (t[1], seul(q)))
for q in ["mets que je serai en retard demain", "mets-lui que je suis malade", "dis-lui que la réunion est décalée", "mets : je passerai lundi matin",
          "le message c'est je suis en route", "écris-lui que tout va bien"]:
    t = apres_brouillon(q)
    verifier(any(m in t[1] for m in MAIL) and t[1] != seul(q), f"« {q} » reste le texte du mail", (t[1], seul(q)))
M._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
for q in ["mets à jour windows", "mets le son à 30"]:
    verifier("mail" not in seul(q), f"sans brouillon : « {q} » → réponse habituelle", seul(q))

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
