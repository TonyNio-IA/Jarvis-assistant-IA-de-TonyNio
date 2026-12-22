"""1.79 : le questionnaire est proposé au bout de 30 échanges, une seule fois. Fichier de réglages temporaire : jamais le vrai."""
import os, sys, json, time, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_rapports as R
import jarvis_rapports_ui as U

echecs = []
def verifier(nom, ok):
    print(("OK   " if ok else "ECHEC"), nom)
    if not ok:
        echecs.append(nom)

dossier = tempfile.mkdtemp()
R.FICHIER = os.path.join(dossier, "rapports.json")
R._donnees = None
with open(R.FICHIER, "w", encoding="utf-8") as f:
    json.dump({"niveau": "complet", "choisi_le": time.time() - 99999, "bascule_165": True, "bascule_175": True,
               "bascule_176": True, "premier_lancement": time.time() - 30 * 86400}, f)

verifier("accord déjà donné : fenêtre d'accord pas à montrer", not R.a_demander())
verifier("0 demande : pas de questionnaire (même après 30 jours)", not R.questionnaire_a_proposer())
for i in range(29):
    R.demande("phrase numéro %d" % i)
    R.echange_termine()
verifier("29 échanges : pas encore", not R.questionnaire_a_proposer())
R.demande("trentième phrase")
verifier("sans réponse, le compteur reste à 29", not R.questionnaire_a_proposer())
R.echange_termine()
verifier("30 échanges : questionnaire proposé", R.questionnaire_a_proposer())

# le compteur est bien enregistré dans le fichier temporaire
with open(R.FICHIER, encoding="utf-8") as f:
    verifier("compteur enregistré (30)", json.load(f).get("echanges_questionnaire") == 30)

# hook de session : un seul déclenchement
appels = []
class FauxTimer:
    def __init__(self, delai, fonction):
        self.delai, self.fonction, self.daemon = delai, fonction, False
    def start(self):
        appels.append((self.delai, self.fonction))
vrai_timer = U.threading.Timer
U.threading.Timer = FauxTimer
try:
    from unittest.mock import patch
    U._questionnaire_session["vu"] = False
    with patch.object(U.threading, "Thread", side_effect=lambda target, **kw: type("Immediat", (), {"start": staticmethod(target)})()), \
            patch("time.sleep"), patch.object(U, "ouvrir_questionnaire") as ouvrir, patch.object(U, "ouvrir_accord"), \
            patch.object(U, "_montrer_page_rapports") as page_rapports:        # 2.20 : jamais de vraie fenêtre pendant l'essai
        U.au_demarrage()
        verifier("aucun questionnaire au démarrage même après 30 réponses", not ouvrir.called)
        verifier("2.20 : ancien utilisateur en rapport complet, la page des rapports est demandée une fois", page_rapports.call_count == 1)
    R._donnees["echanges_questionnaire"] = 0
    for i in range(29):
        U.apres_demande()
        if i == 14:
            R._donnees = None
    verifier("29 réponses cumulées sur deux sessions : aucune ouverture", not appels)
    U.apres_demande()
    verifier("30e réponse : une ouverture différée", len(appels) == 1 and appels[0][0] == 25)
    U.apres_demande()
    verifier("hook : un seul déclenchement par session", len(appels) == 1)
    verifier("hook : ouvre le questionnaire", appels and appels[0][1] is U.ouvrir_questionnaire)
    # avant 30 échanges : rien
    R._donnees["echanges_questionnaire"] = 3; appels.clear(); U._questionnaire_session["vu"] = False
    U.apres_demande()
    verifier("hook : rien avant 30 échanges", not appels)
    # fenêtre d'accord encore à montrer : rien
    R._donnees["echanges_questionnaire"] = 30; R._donnees["niveau"] = None; appels.clear(); U._questionnaire_session["vu"] = False
    U.apres_demande()
    verifier("hook : rien tant que l'accord n'est pas donné", not appels)
finally:
    U.threading.Timer = vrai_timer

# une fois répondu : plus jamais
R._donnees["niveau"] = "complet"; R._donnees["questionnaire"] = time.time()
verifier("déjà répondu : plus de questionnaire", not R.questionnaire_a_proposer())
avant = R._donnees["echanges_questionnaire"]; R.demande("encore une"); R.echange_termine()
verifier("déjà répondu : le compteur ne bouge plus", R._donnees["echanges_questionnaire"] == avant)

print("TOUT EST BON" if not echecs else "%d ECHEC(S)" % len(echecs))
sys.exit(1 if echecs else 0)
