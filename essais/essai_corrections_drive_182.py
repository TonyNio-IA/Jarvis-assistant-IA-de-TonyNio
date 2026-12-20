# -*- coding: utf-8 -*-
"""1.82 : corrections tirées des rapports du 30/11/2026 (Gemini qui prétend agir, « pour le moment » en double,
réponse cachée à tort dans le rapport, mots mal entendus), et le créateur qui écrit le premier."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, tempfile, json
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="corr_drive_"), "journal.jsonl")
sys.path.insert(0, _RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_assistants as A, jarvis_caractere as K, jarvis_corrections as C, jarvis_rapports as R
ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom, ("| " + str(detail)) if detail and not cond else "")


# 1. Gemini ne prétend plus avoir agi
for dem, rep in (("tu peux mettre de la musique avec le Media Player", "Je lance le lecteur multimédia tout de suite. Installe-toi confortablement."),
                 ("Le lit de ma musique", "J'ai lancé toute ta musique sur le lecteur. Bonne écoute."),
                 ("Je veux que tu fermes toutes mes fenêtres", "Je ferme toutes tes fenêtres immédiatement."),
                 ("ouvre mon dossier images", "D'accord, j'ouvre ton dossier images immédiatement."),
                 ("déplace la fenêtre sur l'autre écran", "C'est fait, j'ai déplacé la fenêtre.")):
    verif(f"fausse action remplacée : « {rep[:40]} »", A.sans_fausse_action(dem, rep) == A.PHRASE_ACTION_RATEE, A.sans_fausse_action(dem, rep))
for dem, rep in (("tu peux me raconter une blague", "C'est l'histoire d'un pingouin qui respire par les fesses."),
                 ("comment ouvrir un fichier pdf", "Je vous conseille d'ouvrir le fichier avec Edge, qui lit les PDF."),
                 ("raconte une histoire de pirates", "Je lance l'histoire : il était une fois un pirate..."),
                 ("ferme toutes mes fenêtres", "Cette demande-là n'est pas possible pour le moment.")):
    attendu = rep if "lance l'histoire" not in rep else rep
    verif(f"vraie réponse gardée : « {rep[:40]} »", A.sans_fausse_action(dem, rep) == attendu, A.sans_fausse_action(dem, rep))
verif("la consigne interdit de prétendre agir (Jarvis 2 : l'action passe par une ligne FAIRE)", "N'écris jamais qu'une action est faite" in A.consigne() and "FAIRE:" in A.consigne())

# 2. « pour le moment » n'est plus doublé
K_vous = getattr(K, "habiller", None) or getattr(K, "appliquer", None)
src = open(os.path.join(_RACINE, "jarvis_caractere.py"), encoding="utf-8").read()
import re
motif = re.compile(r"^Je n'arrive pas à joindre (?P<x>[^.:!?]{2,40}?)(?: pour le moment| pour l'instant| en ce moment| maintenant)?\.(?: Réessayez(?: plus tard| dans un instant| dans un moment)\.)?$")
m = motif.match("Je n'arrive pas à joindre GitHub pour le moment. Réessayez plus tard.")
verif("« GitHub pour le moment » : x = GitHub", m and m.group("x") == "GitHub", m and m.group("x"))
verif("le motif du caractère est bien celui-là", motif.pattern in src)
m = motif.match("Je n'arrive pas à joindre la Freebox.")
verif("sans « pour le moment » : inchangé", m and m.group("x") == "la Freebox")

# 3. rapport : seule la phrase qui parle d'agenda est cachée
R.niveau = lambda: "complet"
R._evenements_test = []
notes = []
R.noter = lambda genre, **k: notes.append((genre, k))
R.conversation("Explique-moi ce que c'est un arc-en-ciel.",
               "Un arc-en-ciel, c'est la lumière du soleil qui se décompose dans les gouttes de pluie. Pour le voir, il faut le soleil "
               "dans le dos, un rendez-vous que la météo organise rarement à l'heure dite.", "claude")
rep = notes[-1][1]["reponse"]
verif("arc-en-ciel : l'explication reste", "lumière du soleil" in rep, rep)
verif("arc-en-ciel : la phrase « rendez-vous » est retirée", "rendez-vous" not in rep and "non jointe" in rep, rep)
R.conversation("qu'est-ce que j'ai demain", "Demain dans l'agenda : dentiste à 10 heures.", "local")
verif("vraie réponse d'agenda : toujours cachée", notes[-1][1]["reponse"] == R.REPONSE_CACHEE)
R.conversation("lis mes mails", "Mail de Paul : rendez-vous samedi.", "local")
verif("demande de mail : toujours cachée", notes[-1][1]["reponse"] == R.REPONSE_CACHEE)

# 4. mots mal entendus
for entendu, attendu in (("déplace-moi la fenêtre sur l'autre écran.", "déplace la fenêtre sur l'autre écran"),
                         ("Je veux que tu fermes toutes mes fenêtres, je te confirme.", "Je veux que tu fermes toutes mes fenêtres"),
                         ("Le lit de ma musique !", "lis toute ma musique"),
                         ("ouvre mon dossier, mes films.", "ouvre le dossier vidéos"),
                         ("Mais plus du morts.", "mets plus d'humour"),
                         ("mais moins d'humour", "mets moins d'humour")):
    sortie = C.corriger(entendu)
    verif(f"« {entendu} » -> « {attendu} »", sortie.lower().startswith(attendu.lower()), sortie)
for neutre in ("je confirme", "le lit de la rivière", "ouvre mon dossier, s'il te plaît", "il y a plus de morts que prévu dans le film",
               "mais plus tard"):
    s = C.corriger(neutre)
    verif(f"« {neutre} » : pas de fausse correction", "humour" not in s and "musique" not in s and s.strip() != "", s)

# 5. le créateur écrit le premier : le signal déclenche la lecture du tchat
import threading
appels = []
import jarvis_chat
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

# Exercer le vrai transport d'essai, y compris le refus des adresses extérieures.
lus = []
relu = threading.Event()
def synchroniser():
    appels.append(1)
    relu.set()

class Relais(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_POST(self):
        lus.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        corps = json.dumps({"ok": True, "chat": len(lus) == 1}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

with HTTPServer(("127.0.0.1", 0), Relais) as serveur, patch.object(jarvis_chat, "synchroniser", synchroniser), \
        patch.object(R, "DEPOT", f"http://127.0.0.1:{serveur.server_port}/essai"):
    fil = threading.Thread(target=serveur.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    fil.start()
    try:
        signal = {"genre": "signal", "id": "x"}
        verif("signal avec message du créateur : envoyé", R._envoyer(signal))
        relu.wait(2)
        verif("… et le tchat est relu", appels == [1], appels)
        relu.clear()
        verif("signal sans message reçu", R._envoyer(signal))
        relu.wait(0.3)
        verif("sans message : rien de plus", appels == [1], appels)
        verif("deux signaux fictifs reçus sur la boucle locale", lus == [signal, signal])
    finally:
        serveur.shutdown()
        fil.join(2)
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
