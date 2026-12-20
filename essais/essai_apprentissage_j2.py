# -*- coding: utf-8 -*-
"""Jarvis 2 : Jarvis apprend tout seul des reformulations (bac à sable : rien n'est fait sur le PC)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
sys.stdout.reconfigure(encoding="utf-8")
# 2.17 : la redirection héritée du lanceur (JARVIS_DONNEES_ESSAI) est retirée dans CE processus seulement : le bac range
# tout dans son propre dossier provisoire, et le contrôle ci-dessous vérifie ce chemin exact (avis de Codex, Q-C217-007)
os.environ.pop("JARVIS_DONNEES_ESSAI", None)
import bac_a_sable as b
import jarvis_apprentissage as a
c = b.c
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


def dire(phrase):
    return c.commande_instantanee([phrase])


def ia_fait(phrase):                  # comme une ligne « FAIRE: » écrite par l'IA
    with a.depuis_ia:
        return dire(phrase)


verifier(os.path.dirname(a.jarvis_donnees._plein(a.FICHIER)) == b.DOSSIER, "apprentissage rangé dans le bac à sable")
A = "c'est beaucoup trop fort là"
N = a.normaliser(A)
verifier(dire(A) is None, "phrase inconnue : pas comprise en local (elle part vers l'IA)")
r = ia_fait("baisse le son")
verifier(r and "Au fait" not in r, "l'IA la traduit en « baisse le son » : faite, sans question")
verifier(N not in a.appris(), "une seule fois : pas encore apprise")
dire(A)
ia_fait("baisse le son")
verifier(a.appris().get(N) == "baisse le son", "deux fois : apprise toute seule")
r = dire(A)
verifier(r and ("son" in r.lower() or "volume" in r.lower()), f"la phrase est maintenant comprise SANS IA -> {str(r)[:60]}")
dire("non pas ça")
verifier(N not in a.appris(), "« non, pas ça » juste après : désapprise")

# question sans rapport après une réponse de l'IA : jamais reliée
a._dernier.update(phrase="", quand=0)
dire("qui a inventé l'imprimerie")          # part vers l'IA (qui répond bien)
r = dire("monte le son")
verifier("Au fait" not in str(r) and "qui a invente l'imprimerie" not in a.appris(), "demande sans rapport : rien appris, aucune question")

# échec franc de Jarvis, puis reformulation qui ressemble : une seule question, et « oui » la retient
a._dernier.update(phrase="", quand=0)
a._dernier.update(phrase="mets plus fort le son de la musique", echec=True, echec_local=True, local=False, quand=time.time())
r = dire("monte le son")
verifier(r and "Au fait" in r, f"reformulation après un échec : Jarvis propose de retenir -> {str(r)[-90:]}")
r = dire("oui")
verifier(a.appris().get("mets plus fort le son de la musique") == "monte le son", f"« oui » : retenu -> {str(r)[:70]}")

# garde-fous
verifier(not a._apprenable("ferme", "ferme chrome"), "un mot seul n'est jamais appris")
verifier(not a._apprenable("oui merci", "oui"), "réponses courtes jamais apprises")
verifier("retenu" not in a.retenir("non", "monte le son"), "« non » ne peut pas être appris")
r = dire("qu'est-ce que tu as appris")
verifier(r and "appris" in r, f"liste à la voix -> {str(r)[:80]}")
r = dire("oublie ce que tu as appris")
dire("oui")
verifier(not a.appris(), "tout oublier (après confirmation)")
# « Tu voulais dire : « X » ? » puis « oui » : compté sans 2e question, appris à la 2e confirmation
c._attente = None
P = "monte le sang"
r1 = dire(P)
r2 = dire("oui")
verifier(r1 and "voulais dire" in r1 and r2 and "Au fait" not in r2, f"proposition confirmée : pas de 2e question -> {str(r2)[:60]}")
verifier(a.normaliser(P) not in a.appris(), "une confirmation : pas encore apprise")
c._attente = None
dire(P)
dire("oui")
verifier(a.appris().get(a.normaliser(P)) == "monte le son", f"deux confirmations : apprise -> {a.appris().get(a.normaliser(P))}")
r = dire(P)
verifier(r and "voulais dire" not in r, f"comprise directement -> {str(r)[:50]}")
r = dire("non")
verifier(r and "confondrai plus" in r and a.normaliser(P) not in a.appris(), f"« non » juste après -> oubliée et dit -> {str(r)[:70]}")
from unittest.mock import patch
src = "tu peux envoyer le rapport de stage a dominique"
for autre in ("est ce que tu peux envoyer un rapport", "envoie le rapport de stage a camille", "ouvre le rapport"):
    verifier(not a._apprenable(src, autre), "aucune substitution de document, destinataire ou action")
    with patch.object(a, "_lire", return_value={"appris": {src: autre}}):
        verifier(a.reecrire([src]) == [src], "ancienne association incompatible ignorée")
verifier(a._apprenable(src, "envoie le rapport de stage a dominique"), "reformulation identique conservée")
for avant, apres in [
    ("mets la musique sur deezer", "mets la musique sur spotify"),
    ("allume la lampe du salon", "allume la lampe du bureau"),
    ("monte le son de cinq points", "monte le son de vingt points"),
    ("ouvre chrome", "ferme chrome"),
    ("oui c'est ca", "apprends ma voix"),
]:
    verifier(not a._apprenable(avant, apres), "pas de substitution contradictoire")
    with patch.object(a, "_lire", return_value={"appris": {avant: apres}}):
        verifier(a.reecrire([avant]) == [avant], "ancienne substitution ignorée")
print(f"{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
