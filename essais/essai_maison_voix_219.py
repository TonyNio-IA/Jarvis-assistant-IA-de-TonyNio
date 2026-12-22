"""2.19 : « Jarvis, configure Home Assistant » ouvre le guide pas à pas. Phrases fictives, bac à sable, aucune fenêtre,
aucun serveur, aucun appareil : l'ouverture des réglages est remplacée par un enregistreur."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_demandes
import jarvis_demandes1412 as D
import jarvis_enfant
import jarvis_extras
import jarvis_maison as maison
import jarvis_maison_ui as guide

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


ouvertures = []


def faux_reglages(page=None):
    ouvertures.append(page)
    return True


OUI = ("configure home assistant", "connecte home assistant", "connecte-toi à home assistant", "relie home assistant",
       "associe home assistant", "paramètre home assistant", "règle home assistant", "branche home assistant",
       "configure la domotique", "connecte ma domotique", "configure ma maison connectée", "connecte mes appareils connectés",
       "associe mes lampes connectées", "ajoute une lampe connectée", "ajoute une prise connectée",
       "installe mes ampoules connectées", "connecte mes prises tuya", "configure tuya", "relie mes volets connectés",
       "je veux connecter home assistant", "peux-tu configurer home assistant", "comment connecter home assistant",
       "guide-moi pas à pas pour connecter home assistant", "connecte mes lumières connectées")
NON = ("installe home assistant", "home assistant c'est bien", "ne connecte pas home assistant", "connecte claude",
       "connecte telegram", "ajoute du lait à la liste", "allume la lampe du salon", "configure mon imprimante",
       "ouvre le site de home assistant", "c'est quoi la domotique", "éteins la prise du bureau",
       "ajoute ampoule connectée à la liste de courses", "ajoute une prise connectée à ma liste",
       "rappelle-moi d'installer une ampoule connectée demain", "note d'installer une lampe connectée",
       "ajoute des ampoules connectées aux courses", "ajoute une lampe connectée au panier")

with patch.object(jarvis_demandes, "_ouvrir_reglages", faux_reglages), \
        patch.object(jarvis_enfant, "actif", return_value=False), patch.object(jarvis_extras, "invite", return_value=False):
    for phrase in OUI:
        del ouvertures[:]
        r = D.commande(phrase)
        verifier(r and "guide Home Assistant" in r and "pas à pas" in r and ouvertures == ["Comptes"],
                 f"« {phrase} » : le guide s'ouvre, les étapes sont dites", f"{ouvertures} {r}")
    for phrase in NON:
        del ouvertures[:]
        r = D.commande(phrase)
        verifier(not ouvertures and "guide Home Assistant" not in (r or ""), f"« {phrase} » : pas le guide", f"{ouvertures} {r}")
    r = D.commande("installe home assistant")
    verifier(r and "ne s'installe pas" in r, "« installe home assistant » : l'explication d'avant est gardée", r)
    del ouvertures[:]
    r = D.commande("déconnecte home assistant")
    verifier(r and "Déconnecter" in r and ouvertures == ["Comptes"], "« déconnecte home assistant » : la fenêtre, bouton Déconnecter", r)
    # toute la chaîne de compréhension de Jarvis, comme à la voix
    for phrase in ("configure home assistant", "connecte mes appareils connectés", "Configure Home Assistant."):
        del ouvertures[:]
        r = bac.c.commande_instantanee([phrase])
        verifier(r and "guide Home Assistant" in str(r) and ouvertures == ["Comptes"], f"par la voix : « {phrase} »", f"{ouvertures} {r}")
    # si les réglages ne s'ouvrent pas, Jarvis ne prétend rien
    with patch.object(jarvis_demandes, "_ouvrir_reglages", return_value=False):
        verifier(D.configurer_maison("configure home assistant") is None, "réglages impossibles à ouvrir : aucune fausse annonce")

for nom, module in (("enfant", jarvis_enfant), ("invité", jarvis_extras)):
    del ouvertures[:]
    with patch.object(jarvis_demandes, "_ouvrir_reglages", faux_reglages), \
            patch.object(jarvis_enfant, "actif", return_value=nom == "enfant"), \
            patch.object(jarvis_extras, "invite", return_value=nom == "invité"):
        r = D.commande("configure home assistant")
    verifier(r and "adultes" in r and not ouvertures, f"profil {nom} : refusé, rien n'est ouvert", f"{ouvertures} {r}")

# celui qui n'a rien associé apprend quoi dire
r = maison.sans_association("allume la lumière du salon")
verifier(r and "configure Home Assistant" in r and "rien changé" in r, "rien d'associé : la phrase à dire est donnée", r)

# le jeton copié est repéré, même au milieu d'une ligne ; rien d'autre n'est pris pour un jeton
jeton = "eyJ" + "a" * 20 + "." + "b" * 30 + "." + "c" * 40
verifier(guide.jeton_dans("Voici le jeton : " + jeton + "\n(à garder)") == jeton, "jeton repéré dans un texte copié")
for texte in ("", None, "bonjour", "eyJabc.def", "http://homeassistant.local:8123", "123456:ABCdef", "eyJ" + "a" * 20 + "." + "b" * 30):
    verifier(guide.jeton_dans(texte) == "", f"pas un jeton : {str(texte)[:30]!r}")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
