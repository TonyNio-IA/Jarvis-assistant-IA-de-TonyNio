# -*- coding: utf-8 -*-
"""Essai des « oui » de confirmation dans la vraie chaîne de commandes (1.74) : permissions, historique, conversations.
Tout se passe dans le bac à sable (copie des programmes, rien d'agissant sur le PC, fichiers personnels jamais touchés)."""
import os
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import bac_a_sable as bs  # noqa: E402  (copie les programmes, bloque tout ce qui agit)

c = bs.c
import jarvis_permissions as P  # noqa: E402   (la copie du bac à sable)
import jarvis_memoire as M  # noqa: E402

# ici, c'est la copie du bac à sable : on peut écrire dans son historique
P.activer_historique()

ok = ko = 0
echecs = []


def verifier(nom, condition, detail=""):
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        echecs.append(f"{nom} {detail}")


def dire(phrase):
    r = c.commande_instantanee([phrase], annoncer=lambda *a, **k: None)
    return str(r).replace("Dites oui", "Dis oui").replace("sans vous demander", "sans te demander") if r else r      # 2.23 : « vous » par défaut


# permissions : ajouter une protection ne demande rien
r = dire("interdis les installations")
verifier("interdire : tout de suite", P.niveau("installation") == "interdit" and "interdites" in str(r), str(r))
# permissions : enlever une protection demande un oui
r = dire("demande-moi avant d'installer")
verifier("enlever : question", "Dis oui pour confirmer" in str(r) and P.niveau("installation") == "interdit", str(r))
r = dire("oui")
verifier("enlever : après le oui", P.niveau("installation") == "confirmer" and "demanderai" in str(r), f"{P.niveau('installation')} {r}")
r = dire("tu peux installer sans me demander")
verifier("libre : question", "sans te demander" in str(r) and P.niveau("installation") == "confirmer", str(r))
r = dire("non")
verifier("libre : refusé", P.niveau("installation") == "confirmer", f"{P.niveau('installation')} {r}")
r = dire("oui")
verifier("un oui plus tard ne change rien", P.niveau("installation") == "confirmer", str(r))
r = dire("tu peux installer sans me demander")
r = dire("oui")
verifier("libre : après le oui", P.niveau("installation") == "libre" and "libres" in str(r), f"{P.niveau('installation')} {r}")
r = dire("interdis-toi d'envoyer des mails")
verifier("envoi interdit", P.niveau("envoi") == "interdit" and "interdits" in str(r), str(r))
r = dire("quelles sont tes permissions")
verifier("liste", "installations : libre" in str(r) and "envois de messages : interdit" in str(r), str(r))

# historique : une action locale est notée, puis effacée avec confirmation
r = dire("monte le son")
verifier("action locale", "Volume" in str(r), str(r))
r = dire("qu'est-ce que tu as fait")
verifier("historique : l'action est notée", "Volume" in str(r) or "volume" in str(r), str(r))
r = dire("annule ta dernière action")
verifier("annulation du volume", "défait" in str(r) and "volume" in str(r), str(r))
r = dire("efface ton historique")
verifier("effacer historique : question", "Dis oui pour confirmer" in str(r), str(r))
r = dire("oui")
verifier("effacer historique : après le oui", "effacé" in str(r) and P.dernieres(5) == [], f"{r} {P.dernieres(5)}")

# conversations : effacer garde les faits
dire("retiens que mon chat s'appelle Moka")
M.noter_echange("mon chat dort sur le canapé", "Il est mignon.")
r = dire("de quoi on avait parlé sur le canapé")
verifier("conversation retrouvée", "canapé" in str(r) and "retrouvé" in str(r), str(r))
r = dire("efface nos conversations")
verifier("effacer conversations : question", "Dis oui pour confirmer" in str(r), str(r))
r = dire("oui")
verifier("effacer conversations : après le oui", "effacé le souvenir" in str(r), str(r))
r = dire("de quoi on avait parlé sur le canapé")
verifier("conversation : plus rien", "rien retrouvé" in str(r), str(r))
r = dire("qu'est-ce que tu as retenu sur mon chat")
verifier("les faits sont restés", "Moka" in str(r), str(r))
r = dire("efface toute ta mémoire")
verifier("tout effacer : question", "Dis oui pour confirmer" in str(r), str(r))
r = dire("oui")
verifier("tout effacer : après le oui", "ma mémoire est vide" in str(r) and M.faits() == [], str(r))

print(f"Confirmations 1.74 : {ok} bons, {ko} échecs")
for e in echecs:
    print("  ÉCHEC", e)
import shutil  # noqa: E402
shutil.rmtree(bs.DOSSIER, ignore_errors=True)
sys.exit(1 if ko else 0)
