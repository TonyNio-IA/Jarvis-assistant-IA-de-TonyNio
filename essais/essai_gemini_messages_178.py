# -*- coding: utf-8 -*-
"""1.78 : messages autour de Gemini : phrase unique après la mise à jour, rappel « branche Gemini », limite atteinte.
Tout est simulé (comptes provisoires) : aucun vrai compte, aucun vrai guide ouvert."""
import os, sys, tempfile, time, json
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = tempfile.mkdtemp(prefix="gemini_msg_")
import jarvis_assistants as ja
VRAI = ja.FICHIER
avant = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
ja.FICHIER = os.path.join(D, "assistants.json")
import jarvis_claude as c
import jarvis_maj as m
import jarvis_guide_ia as g
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


def compte(**k):
    base = {"id": "gemini-1", "fournisseur": "gemini", "nom": "", "cle": "x", "actif": True, "pause_jusqua": 0,
            "derniere_erreur": ""}
    base.update(k)
    return base


def regler(comptes):
    ja.sauver({"consentement": True, "comptes": comptes})


# --- rappel « branche Gemini » quand rien n'est branché
regler([])
c._derniers_messages.clear()
x = c.message_sans_claude()
verifier("sans Claude ni Gemini : le rappel parle de « branche Gemini »", "branche Gemini" in x, x)
verifier("pas de « Mistral ou ChatGPT » dans le rappel", "Mistral" not in x and "ChatGPT" not in x)
verifier("ce message est bien reconnu comme « Claude indisponible »", c.claude_indisponible(x))
y = c.message_sans_claude()
verifier("la fois suivante : court, avec « branche Gemini »", len(y) < len(x) and "branche Gemini" in y, y)
verifier("le court est reconnu aussi", c.claude_indisponible(y))
# --- Gemini déjà branché : plus de rappel
regler([compte()])
c._derniers_messages.clear()
x = c.message_sans_claude()
verifier("Gemini branché : plus de rappel Gemini", "branche Gemini" not in x and "action sur ton PC" in x, x)
verifier("et reconnu comme « Claude indisponible »", c.claude_indisponible(x))
y = c.message_sans_claude()
verifier("puis court, toujours sans rappel", "Gemini" not in y and c.claude_indisponible(y), y)
# --- limite atteinte, Gemini seul
c._derniers_messages.clear()
regler([compte(pause_jusqua=time.time() + 600, derniere_erreur="limite atteinte")])
verifier("Gemini seul à sa limite : détecté", ja.gemini_seul_a_sa_limite() is not None, ja.gemini_seul_a_sa_limite())
r1 = c._raison_assistants(ja)
verifier("dit clairement que la limite gratuite est atteinte", "limite gratuite de Gemini est atteinte" in r1, r1)
verifier("dit qu'il reste avec les fonctions locales", "fonctions locales" in r1 and "minuteurs" in r1, r1)
r2 = c._raison_assistants(ja)
verifier("la fois suivante : très court, pas répété", len(r2) < len(r1) and "limite" in r2, r2)
regler([compte(pause_jusqua=time.time() + 600, derniere_erreur="limite atteinte"),
        compte(id="gemini-2", pause_jusqua=time.time() + 600, derniere_erreur="limite atteinte")])
verifier("deux comptes : pas le message « seul »", ja.gemini_seul_a_sa_limite() is None)
regler([compte(fournisseur="groq", id="groq-1", pause_jusqua=time.time() + 600, derniere_erreur="limite atteinte")])
verifier("un autre assistant seul : pas le message Gemini", ja.gemini_seul_a_sa_limite() is None)
regler([compte(derniere_erreur="clé refusée", actif=False)])
verifier("Gemini désactivé (clé refusée) : pas le message de limite", ja.gemini_seul_a_sa_limite() is None)
# --- phrase unique après la mise à jour
ouvertures = []
g.ouvrir = lambda: ouvertures.append(1)
import threading
_timer = threading.Timer
threading.Timer = lambda delai, f, *a, **k: type("T", (), {"start": lambda self: f()})()
regler([])
c.CLAUDE_EXE = os.path.join(D, "absent.exe")
p = m.phrase_de_version("1.77", "1.78")
verifier("à qui n'a rien : la phrase « cerveau gratuit »", "cerveau gratuit" in p and "Connecte Gemini" in p, p)
verifier("et le guide s'ouvre", len(ouvertures) == 1, ouvertures)
ouvertures.clear()
p = m.phrase_de_version("1.78", "1.78")
verifier("pas de nouvelle franchie : rien dit, rien ouvert", p == "" and not ouvertures)
regler([compte()])
p = m.phrase_de_version("1.77", "1.78")
verifier("Gemini déjà branché : la phrase est dite quand même (pour tout le monde)", "cerveau gratuit" in p and len(ouvertures) == 1, p)
ouvertures.clear()
regler([])
open(os.path.join(D, "claude.exe"), "w").close()
c.CLAUDE_EXE = os.path.join(D, "claude.exe")
p = m.phrase_de_version("1.77", "1.78")
verifier("Claude déjà installé : la phrase est dite quand même (pour tout le monde)", "cerveau gratuit" in p and len(ouvertures) == 1, p)
ouvertures.clear()
c.CLAUDE_EXE = os.path.join(D, "absent.exe")
import jarvis_enfant
jarvis_enfant.actif = lambda: True
p = m.phrase_de_version("1.77", "1.78")
verifier("mode enfant : rien, pas de guide", p == "" and not ouvertures, p)
threading.Timer = _timer
après = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
verifier("tes vrais comptes n'ont pas bougé", avant == après)
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.exit(1 if RATES else 0)
