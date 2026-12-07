# -*- coding: utf-8 -*-
"""1.82 : phrases après la mise à jour choisies par TonyNio (30/11/2026) :
 - sans Gemini : « Je suis désormais un majordome digne de ce nom. Et bonne nouvelle : ... » et le guide s'ouvre ;
 - avec Gemini : « Je suis désormais un véritable majordome britannique. Pour le reste des nouveautés, ... quoi de neuf ? »
   sans guide.
Tutoiement ou vouvoiement selon le PC. Jamais en mode enfant ni invité. « Quoi de neuf ? » lit les nouveautés."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys
sys.path.insert(0, _RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_maj as m, jarvis_guide_ia, jarvis_enfant, jarvis_extras, threading
ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom, "" if cond else detail)


ouverts = []


class FauxTimer:
    def __init__(self, d, f): self.f = f
    def start(self): ouverts.append(self.f)


threading.Timer = FauxTimer
jarvis_enfant.actif = lambda: False
jarvis_extras.invite = lambda: False
SANS = {False: "Je suis désormais un majordome digne de ce nom. Et bonne nouvelle : tu peux me donner un cerveau gratuit. "
               "Je t'ouvre le guide pour connecter Gemini.",
        True: "Je suis désormais un majordome digne de ce nom. Et bonne nouvelle : vous pouvez me donner un cerveau gratuit. "
              "Je vous ouvre le guide pour connecter Gemini."}
AVEC = {False: "Je suis désormais un véritable majordome britannique. Pour le reste des nouveautés, demande-moi : quoi de neuf ?",
        True: "Je suis désormais un véritable majordome britannique. Pour le reste des nouveautés, demandez-moi : quoi de neuf ?"}

for vous in (False, True):
    m._vous = lambda v=vous: v
    for depuis in ("1.79", "1.80", "1.81", "1.76", "1.70"):
        m._gemini_connecte = lambda: False
        del ouverts[:]
        r = m.phrase_de_version(depuis, "1.82")
        verif(f"{'vous' if vous else 'tu'}, sans Gemini, {depuis} -> 1.82 : phrase", r == SANS[vous], r)
        verif(f"{'vous' if vous else 'tu'}, sans Gemini, {depuis} -> 1.82 : le guide s'ouvre", ouverts == [jarvis_guide_ia.ouvrir])
        m._gemini_connecte = lambda: True
        del ouverts[:]
        r = m.phrase_de_version(depuis, "1.82")
        verif(f"{'vous' if vous else 'tu'}, avec Gemini, {depuis} -> 1.82 : phrase courte, pas de guide",
              r == AVEC[vous] and not ouverts, r)

m._vous = lambda: False
m._gemini_connecte = lambda: False
del ouverts[:]
verif("déjà en 1.82 (pas de mise à jour) : rien", m.phrase_de_version("1.82", "1.82") == "" and not ouverts)
jarvis_enfant.actif = lambda: True
verif("mode enfant : rien", m.phrase_de_version("1.80", "1.82") == "" and not ouverts)
jarvis_enfant.actif = lambda: False
jarvis_extras.invite = lambda: True
verif("mode invité : rien", m.phrase_de_version("1.80", "1.82") == "" and not ouverts)
jarvis_extras.invite = lambda: False
# l'ancienne règle de la 1.78 reste intacte
del ouverts[:]
verif("1.77 -> 1.78 : phrase et guide comme avant", m.phrase_de_version("1.77", "1.78") == m.PHRASES_DE_VERSION["1.78"] and ouverts)

# la phrase complète dite au démarrage après la mise à jour
import json, tempfile
m.FICHIER_SUIVI = os.path.join(tempfile.mkdtemp(), "suivi.json")
json.dump({"depuis": "1.80", "vers": "1.82"}, open(m.FICHIER_SUIVI, "w", encoding="utf-8"))
m.version_actuelle = lambda: "1.82"
NOTES = ("## Nouveau en 1.82\n\n- **Un vrai majordome britannique** : ...\n- **Gemini proposé à la mise à jour** : ...\n"
         "- **Il vérifie lui-même ses missions** : ...\n- **Sécurité des contenus externes** : ...\n")
m.notes_de = lambda v: NOTES                       # (les notes de la vraie publication ne sont pas dans le dépôt)
m.notes_depuis = lambda d, a: []
del ouverts[:]
bilan = m.bilan_au_demarrage()
verif("phrase entière après la mise à jour (sans Gemini)", bilan == "Mise à jour terminée : je suis maintenant en version 1.82. "
      + SANS[False] and ouverts, bilan)
print("   ->", bilan)

# « quoi de neuf ? » lit les vraies nouveautés de la version
import jarvis_demandes175 as d
r = d.nouveautes("quoi de neuf")
verif("« quoi de neuf » lit les nouveautés", r and "Les nouveautés : " in r and "majordome" in r, r)
print("   ->", r)
m.notes_de = lambda v: ""
r = d.nouveautes("quoi de neuf")
verif("« quoi de neuf » sans Internet : réponse de secours", r and "page des publications" in r, r)
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
