"""1.79 : le questionnaire est proposé au bout de 15 demandes, une seule fois. Fichier de réglages temporaire : jamais le vrai."""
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
for i in range(14):
    R.demande("phrase numéro %d" % i)
verifier("14 demandes : pas encore", not R.questionnaire_a_proposer())
R.demande("quinzième phrase")
verifier("15 demandes : questionnaire proposé", R.questionnaire_a_proposer())

# le compteur est bien enregistré dans le fichier temporaire
with open(R.FICHIER, encoding="utf-8") as f:
    verifier("compteur enregistré (15)", json.load(f).get("demandes") == 15)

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
    U._questionnaire_session["vu"] = False
    U.apres_demande(); U.apres_demande()
    verifier("hook : un seul déclenchement par session", len(appels) == 1)
    verifier("hook : ouvre le questionnaire", appels and appels[0][1] is U.ouvrir_questionnaire)
    # avant 15 demandes : rien
    R._donnees["demandes"] = 3; appels.clear(); U._questionnaire_session["vu"] = False
    U.apres_demande()
    verifier("hook : rien avant 15 demandes", not appels)
    # fenêtre d'accord encore à montrer : rien
    R._donnees["demandes"] = 20; R._donnees["niveau"] = None; appels.clear(); U._questionnaire_session["vu"] = False
    U.apres_demande()
    verifier("hook : rien tant que l'accord n'est pas donné", not appels)
finally:
    U.threading.Timer = vrai_timer

# une fois répondu : plus jamais
R._donnees["niveau"] = "complet"; R._donnees["questionnaire"] = time.time()
verifier("déjà répondu : plus de questionnaire", not R.questionnaire_a_proposer())
avant = R._donnees["demandes"]; R.demande("encore une"); 
verifier("déjà répondu : le compteur ne bouge plus", R._donnees["demandes"] == avant)

print("TOUT EST BON" if not echecs else "%d ECHEC(S)" % len(echecs))
sys.exit(1 if echecs else 0)
