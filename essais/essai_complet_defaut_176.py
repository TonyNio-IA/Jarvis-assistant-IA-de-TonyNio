# -*- coding: utf-8 -*-
"""Essai 1.76 : « Technique » (choisi ou non) et « jamais choisi » -> « Complet » dès le premier lancement ;
« Rien » reste « Rien », fenêtre tout de suite (une seule fois) ; compteur anonyme : plantages (nombre) et micro oui/non.
Dossier temporaire, rien n'est envoyé."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json, os, sys, tempfile, time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not os.path.isfile(os.path.join(RACINE, "jarvis_rapports.py")):
    RACINE = _RACINE
sys.path.insert(0, RACINE)
import jarvis_rapports as R

DOSSIER = tempfile.mkdtemp(prefix="essai_complet176_")
R.FICHIER = os.path.join(DOSSIER, "rapports.json")
resultats = []


def verifier(nom, condition):
    resultats.append((nom, bool(condition)))
    print(("OK  " if condition else "RATÉ"), nom)


def partir_de(donnees):
    """Simule un PC qui arrive de la 1.75 avec ces réglages."""
    with open(R.FICHIER, "w", encoding="utf-8") as f:
        json.dump(donnees, f)
    R._donnees = None


DEJA = {"bascule_165": True, "bascule_175": True, "accord_reponses": True, "premier_lancement": time.time() - 9e5}
HIER = time.time() - 86400 - 60

# 1. Technique jamais choisi -> Complet tout de suite ; fenêtre 24 h après
partir_de(dict(DEJA, niveau="technique"))
verifier("technique non choisi -> complet, effectif tout de suite", R.niveau() == "complet" and R.valeur("complet_defaut_le"))
verifier("pas de fenêtre avant 24 h", R.a_demander() is False)
R.regler("complet_defaut_le", HIER)
verifier("fenêtre demandée après 24 h", R.a_demander() is True)
R.choisir_niveau("technique")
verifier("la personne choisit technique : respecté, plus de fenêtre", R.niveau() == "technique" and R.a_demander() is False)
R._donnees = None
verifier("après relance, toujours technique (pas rebasculé)", R.niveau() == "technique")

# 2. Technique choisi à la main -> Complet aussi (décision du créateur)
partir_de(dict(DEJA, niveau="technique", choisi_le=time.time() - 5e5))
verifier("technique choisi à la main -> complet", R.niveau() == "complet" and R.valeur("complet_defaut_le"))
partir_de(dict(DEJA, niveau="technique", choisi_le=time.time() - 5e5, refuse_le=time.time() - 9e5))
verifier("refus puis technique choisi -> complet", R.niveau() == "complet")

# 3. Rien choisi : reste rien, fenêtre tout de suite, une seule fois
partir_de(dict(DEJA, niveau="aucun", refuse_le=time.time() - 5e5, choisi_le=time.time() - 5e5, rappel_175=True, rappel_fait=True))
verifier("rien choisi : reste rien", R.niveau() == "aucun" and not R.valeur("complet_defaut_le"))
verifier("rien : fenêtre tout de suite", R.a_demander() is True)
R.regler("rappel_176_fait", True)
verifier("rien : plus de fenêtre ensuite, toujours rien", R.a_demander() is False and R.niveau() == "aucun")

# 4. Complet choisi : inchangé ; nouveau PC : fenêtre au premier lancement comme avant, pas de bascule
partir_de(dict(DEJA, niveau="complet", choisi_le=time.time() - 5e5))
verifier("complet choisi : inchangé", R.niveau() == "complet" and not R.valeur("complet_defaut_le"))
partir_de({})
verifier("nouveau PC : fenêtre tout de suite", R.valeur("par_defaut") and R.a_demander() is True)
verifier("nouveau PC : pas passé en complet", R.niveau() == "technique" and not R.valeur("complet_defaut_le"))

# 5. Compteur anonyme : nombre de plantages et micro oui/non, jamais de texte ni de nom
envoyes = []
R._envoyer = lambda s: envoyes.append(s) or True
R.noter = lambda *a, **k: None                    # rien n'est écrit dans le vrai journal
partir_de(dict(DEJA, niveau="aucun", refuse_le=time.time() - 5e5, rappel_176_fait=True))
R._plantages[0] = 0
R.erreur("plantage", ValueError("secret"))
R.erreur("fil test", KeyError("x"))
R.erreur("autre", RuntimeError("pas un plantage"))
R._signal()
s = envoyes[-1] if envoyes else {}
verifier("compteur : 2 plantages comptés (pas l'erreur ordinaire)", s.get("plantages") == 2)
verifier("compteur : micro_detecte est un oui/non", isinstance(s.get("micro_detecte"), bool))
verifier("compteur : aucun texte d'erreur ni nom de micro", "secret" not in json.dumps(s) and "micro" not in s.get("materiel", {}))

rates = [n for n, ok in resultats if not ok]
print(f"\n{len(resultats) - len(rates)}/{len(resultats)} bons")
sys.exit(1 if rates else 0)
