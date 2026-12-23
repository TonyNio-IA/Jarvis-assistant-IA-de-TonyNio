# -*- coding: utf-8 -*-
"""Essai 2.20 : conditions d'utilisation et audio des demandes ratées. Les textes disent la même chose partout ; la
ligne cliquable est dans la page des rapports ; la page des rapports ne s'ouvre qu'une fois, seulement pour un ancien
utilisateur en rapport complet. Réglages remplacés par un dictionnaire : aucun fichier, aucune fenêtre, aucun réseau."""
import os, sys, time
from unittest.mock import patch
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ.setdefault("JARVIS_DONNEES_ESSAI", "1")          # aucune fenêtre de réglages pendant l'essai
import jarvis_rapports as R
import jarvis_rapports_ui as U

bons = rates = 0


def verifier(ok, nom, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("OK    " if ok else "RATÉ  ") + nom + ("" if ok else "  | " + str(detail)[:240]))


def lire_source(nom):
    with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
        return f.read()


def lire(*chemin):
    with open(os.path.join(RACINE, *chemin), encoding="utf-8") as f:
        return f.read()


# 1. les textes : plus aucune promesse « aucune voix » sans la réserve du rapport complet, et les mêmes limites partout
for nom, texte in (("la fenêtre des conditions (DETAIL)", U.DETAIL), ("CONDITIONS.md", lire("CONDITIONS.md")),
                   ("docs/confidentialite.md", lire("docs", "confidentialite.md"))):
    simple = " ".join(texte.split())
    verifier("extrait audio" in simple and "demandes ratées" in simple, nom + " : parle des extraits audio des demandes ratées")
    verifier("10 secondes" in simple and "50 extraits" in simple and "7 jours" in simple, nom + " : durée, plafond et délai d'effacement")
    verifier("profil enfant" in simple and "mode invité" in simple and "micro est coupé" in simple, nom + " : enfant, invité et micro coupé exclus")
    verifier("rapport complet" in simple.lower(), nom + " : réservé au rapport complet")
    verifier("48 heures" in simple and "nom « Jarvis »" in simple and "confidentiel" in simple and "Effacer mes enregistrements" in simple,
             nom + " : 48 heures sur le PC, nom « Jarvis », sujets confidentiels écartés, bouton d'effacement")
for nom, texte in (("DETAIL", U.DETAIL), ("CONDITIONS.md", lire("CONDITIONS.md")), ("confidentialite.md", lire("docs", "confidentialite.md"))):
    verifier("phrases dites à la suite" in texte and "autre personne proche du micro" in texte and "Seules les demandes ouvertes" not in texte,
             nom + " : les phrases dites à la suite sont annoncées (2.22)")
verifier("Aucune voix n'est envoyée. Les rapports" not in U.DETAIL and "sans enregistrement sonore" not in U.DETAIL,
         "l'ancienne promesse sans réserve a disparu de la fenêtre des conditions")
verifier("- votre voix et vos enregistrements ;" not in lire("CONDITIONS.md")
         and "- votre voix et vos enregistrements ;" not in lire("docs", "confidentialite.md"),
         "« jamais envoyé : votre voix » porte maintenant sa réserve dans les deux documents")
verifier("technique ou « Rien », la voix n'est jamais envoyée. Tout se change" in lire("README.md")
         and "retirés avant l'envoi ; la voix n'est jamais envoyée" not in lire("README.md"), "le README ne promet plus « jamais » sans réserve")
verifier("aucune voix n'est envoy&eacute;e.</p>" not in lire("jarvis_tablette_page.py").replace("sinon aucune voix n'est envoy&eacute;e.</p>", ""),
         "la page de la tablette porte la réserve")

# 2. la ligne cliquable, la même qu'à l'installation, est dans la page des rapports
verifier(U.LIEN_CONDITIONS == "Lire les conditions d'utilisation et la façon dont tes données sont traitées", "le texte du lien est celui décidé")
pages = lire("jarvis_reglages_pages.py")
verifier("jarvis_rapports_ui.LIEN_CONDITIONS" in pages and "jarvis_rapports_ui.ouvrir_conditions()" in pages
         and "jarvis_rapports_ui.noter_conditions_vues()" in pages, "la page des rapports affiche le lien, l'ouvre au clic et note « vu »")
verifier(callable(U.ouvrir_conditions) and U.VERSION_CONDITIONS == "2.22" == __import__("jarvis_extraits").VERSION_CONDITIONS and "jarvis_rapports_ui.NOUVEAU_CONDITIONS" in pages, "la fenêtre des conditions existe")

# 3. quand ouvrir la page des rapports
maintenant = time.time()
REGLAGES = {}
ETAT = {"a_demander": False, "niveau": "complet", "ancien": True}
with patch.object(R, "valeur", lambda c, d=None: REGLAGES.get(c, d)), patch.object(R, "regler", REGLAGES.__setitem__), \
        patch.object(R, "a_demander", lambda: ETAT["a_demander"]), patch.object(R, "niveau", lambda: ETAT["niveau"]), \
        patch.object(U, "_ancien_utilisateur", lambda m=None: ETAT["ancien"]):
    verifier(U.conditions_a_montrer() is True, "ancien utilisateur en rapport complet : la page est à montrer")
    verifier("conditions_vues" not in REGLAGES, "tant que la page n'est pas affichée, rien n'est noté")
    verifier(U._montrer_page_rapports() is False, "pendant un essai, aucune fenêtre n'est ouverte")
    U.noter_conditions_vues()
    verifier(REGLAGES.get("conditions_vues") == "2.22" and U.conditions_a_montrer() is False, "page affichée : notée, plus jamais rouverte")
    for niveau in ("technique", "aucun"):
        REGLAGES.clear()
        ETAT.update(niveau=niveau)
        verifier(U.conditions_a_montrer() is False and "conditions_vues" not in REGLAGES, f"niveau « {niveau} » : pas d'audio, la page ne s'ouvre pas")
    REGLAGES.clear()
    ETAT.update(niveau="complet", a_demander=True)
    verifier(U.conditions_a_montrer() is False, "l'accord n'a pas encore été demandé : la fenêtre d'accord passe d'abord")
    ETAT.update(a_demander=False, ancien=False)
    verifier(U.conditions_a_montrer() is False and REGLAGES.get("conditions_vues") == "2.22",
             "installation neuve : conditions déjà acceptées à l'installation, notées sans rien ouvrir")

# 4. reconnaître un ancien utilisateur : « installation neuve » seulement avec une preuve (niveau choisi sous une 2.20 ou plus)
for valeurs, attendu, nom in (({"choisi_version": "2.22"}, False, "niveau choisi sous la 2.22 : conditions à jour déjà vues"),
                             ({"choisi_version": "2.23"}, False, "niveau choisi sous une version suivante : idem"),
                             ({"choisi_version": "2.21"}, True, "installé en 2.20 ou 2.21 : le nouveau texte doit être montré"),
                             ({"choisi_version": "2.19", "choisi_le": maintenant - 60}, True, "niveau choisi sous la 2.19, même il y a une minute : ancien utilisateur"),
                             ({"choisi_le": maintenant - 3 * 86400}, True, "ancien fichier sans version : ancien utilisateur"),
                             ({}, True, "aucune date, aucune version : dans le doute, la page sera affichée"),
                             ({"choisi_version": "n'importe quoi"}, True, "version illisible : dans le doute, la page sera affichée"),
                             ({"choisi_version": 2.2}, True, "version mal écrite (nombre) : dans le doute, la page sera affichée")):
    with patch.object(R, "valeur", lambda c, d=None, v=valeurs: v.get(c, d)):
        verifier(U._ancien_utilisateur(maintenant) is attendu, nom)
with patch.object(R, "valeur", side_effect=RuntimeError("fichier illisible")):
    verifier(U._ancien_utilisateur(maintenant) is True, "réglages illisibles : dans le doute, la page sera affichée")
verifier('d["choisi_version"] = _version_jarvis()' in lire_source("jarvis_rapports.py"), "le choix d'un niveau retient la version sous laquelle il est fait")

print(f"\n{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
