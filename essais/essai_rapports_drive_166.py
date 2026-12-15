# -*- coding: utf-8 -*-
"""Les vraies phrases des rapports du Drive (27/11) qui partaient vers Claude, rejouées dans le bac à sable."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
c = b.c
import jarvis_claude as jc
import jarvis_reglages_ui
jarvis_reglages_ui.ouvrir = lambda *a, **k: b.noter("réglages ouverts")
ok = []


def cas(phrase, attendu, action=None):
    traitee, r, actions = b.essayer(phrase)
    bon = bool(r) and re.search(attendu, str(r), re.I) is not None and (action is None or any(re.search(action, a) for a in actions))
    ok.append(bon)
    print(("OK   " if bon else "ÉCHEC") + f" « {phrase} » -> {str(r)[:85]}  {actions[:1]}")


cas("Ouvrez Firefox.", r"Firefox")
cas("Offrir Spotify.", r"Spotify", r"spotify")
bon = c._sans_remplissage("quel fait t il") == "quel temps fait-il"   # (la météo elle-même a besoin d'Internet)
ok.append(bon)
print(("OK   " if bon else "ÉCHEC") + " « quel fait t il » compris « quel temps fait-il »")
cas("Metteur à jour.", r"jour|version|GitHub")
cas("Relier, Claude.", r"(onglet|page) Assistants", r"réglages ouverts")
cas("Baissez le son", r"Volume à 40")
cas("Mettez de la musique", r"YouTube|musique")
cas("Fermez la calculatrice", r"calculatrice")
cas("dites-moi l'heure", r"Il est")
for phrase in ("Thanks, thank you.", "Thank you.", "Thanks for watching!"):
    bon = bool(jc._HALLUCINATION.search(phrase))
    ok.append(bon)
    print(("OK   " if bon else "ÉCHEC") + f" phrase inventée écartée : « {phrase} »")
for phrase in ("merci beaucoup", "ouvre l'application Thank You Notes"):
    bon = not jc._HALLUCINATION.search(phrase)
    ok.append(bon)
    print(("OK   " if bon else "ÉCHEC") + f" vraie phrase gardée : « {phrase} »")
r = c._propre("jarvis ma ville et toulouse")
bon = bool(re.match(c._VILLE, r))
ok.append(bon)
print(("OK   " if bon else "ÉCHEC") + f" « jarvis ma ville et toulouse » reconnu comme une ville")
# ne doivent pas changer de sens
for phrase, interdit in (("offre-moi un café", r"J'ouvre"), ("quel fait divers aujourd'hui", r"degr"), ("ouvrez la porte", r"porte\.$")):
    traitee, r, actions = b.essayer(phrase)
    bon = not re.search(interdit, str(r or ""))
    ok.append(bon)
    print(("OK   " if bon else "ÉCHEC") + f" (sens gardé) « {phrase} » -> {str(r)[:70]}")
print(f"\n{sum(ok)} / {len(ok)} essais réussis.")
