# -*- coding: utf-8 -*-
"""Le mode « Conversation vocale (bêta) » ne peut JAMAIS marcher sans abonnement Claude Pro (ou supérieur).
On simule toutes les situations d'un autre PC (Claude absent, pas connecté, compte gratuit, clé d'API, réponse illisible,
Claude qui plante, interrupteur forcé à « allumé » dans preferences.json) : rien n'est lancé, rien n'est envoyé."""
import io, json, os, re, sys, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_claude_reglages as cr
import jarvis_conversation as jc

BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  RATÉ "), nom, ("| " + detail) if detail and not cond else "")


import subprocess
_vrai_run = subprocess.run


def situation(installe, sortie=None, plante=False):
    cr.installe = lambda: installe

    def faux_run(cmd, *a, **k):
        if plante:
            raise OSError("Claude ne démarre pas")
        return types.SimpleNamespace(stdout=sortie if isinstance(sortie, str) else json.dumps(sortie or {}), returncode=0)
    subprocess.run = faux_run
    jc.VERIFIER, jc.AUTORISE, jc._derniere_verif = True, False, 0.0
    jc.ACTIF = True                                  # l'interrupteur forcé à « allumé » (preferences.json modifié à la main)
    ok = jc.abonnement_pro(force=True)
    subprocess.run = _vrai_run
    return ok


class _Voix:
    av = sd = object()

    def mode_nuit(self):
        return False


class _Hote:
    jarvis_voix = _Voix()


print("1. Sans Claude Pro : jamais autorisé, et rien ne marche même avec l'interrupteur allumé")
cas = [
    ("Claude pas installé", dict(installe=False)),
    ("Claude installé mais pas connecté", dict(installe=True, sortie={"loggedIn": False})),
    ("compte gratuit", dict(installe=True, sortie={"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "free"})),
    ("abonnement inconnu", dict(installe=True, sortie={"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "basic"})),
    ("sans type d'abonnement", dict(installe=True, sortie={"loggedIn": True, "authMethod": "claude.ai"})),
    ("clé d'API (pas un abonnement)", dict(installe=True, sortie={"loggedIn": True, "authMethod": "apiKey", "subscriptionType": "pro"})),
    ("réponse illisible", dict(installe=True, sortie="ceci n'est pas du json")),
    ("Claude qui plante", dict(installe=True, plante=True)),
]
for nom, k in cas:
    ok = situation(**k)
    verifier(f"{nom} : refusé", not ok)
    verifier(f"{nom} : mode inactif", not jc.actif())
    verifier(f"{nom} : pas de réponse dite en continu", not jc.utilisable(_Hote()))
    verifier(f"{nom} : pas de coupure par la voix", not jc.coupure_par_la_voix(b"\0\0" * 1600, "attends", "bonjour"))
    verifier(f"{nom} : conversation non prolongée", jc.delai_suite(3) == 3)
    verifier(f"{nom} : pas de réponse sans « Jarvis »", not jc.sans_nom("quelle heure est-il maintenant", lambda: False, lambda t: False))

print("2. Avec Claude Pro (ou supérieur) : autorisé")
for abonnement in ("pro", "max", "team", "enterprise", "Pro"):
    ok = situation(True, {"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": abonnement})
    verifier(f"abonnement « {abonnement} » : autorisé", ok and jc.actif())

print("3. Abonnement perdu en route : le mode s'arrête")
situation(True, {"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "pro"})
ok = situation(True, {"loggedIn": True, "authMethod": "claude.ai", "subscriptionType": "free"})
verifier("passé en gratuit : refusé et inactif", not ok and not jc.actif())

print("4. Au démarrage, avant la première vérification : inactif")
import importlib
jc2 = importlib.reload(jc)
verifier("AUTORISE vaut False au chargement", jc2.AUTORISE is False)
jc2.ACTIF = True
verifier("interrupteur allumé mais pas encore vérifié : inactif", not jc2.actif())

print("5. Tout le reste de Jarvis passe par actif(), jamais par l'interrupteur seul")
source = io.open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("jarvis_claude n'utilise pas ACTIF directement", "jarvis_conversation.ACTIF" not in source)
mod = io.open(os.path.join(RACINE, "jarvis_conversation.py"), encoding="utf-8").read()
usages = [l.strip() for l in mod.splitlines() if re.search(r"\bACTIF\b", l) and "def actif" not in l]
autorises = [l for l in usages if l.startswith(("ACTIF =", "return bool(ACTIF and AUTORISE)", "if ACTIF and not ok", "if ACTIF and HESITATION"))
             or "l'interrupteur" in l]
verifier("jarvis_conversation : ACTIF seul n'ouvre rien", len(usages) == len(autorises), str(set(usages) - set(autorises)))
ui = io.open(os.path.join(RACINE, "jarvis_reglages_ui.py"), encoding="utf-8").read()
verifier("Réglages : la phrase « Claude Pro minimum » est là, en rouge vif",
         re.search(r'il faut au minimum un abonnement Claude Pro[^\n]*\n[^\n]*\n\s*bg=PANNEAU, fg="#ff1a1a"', ui) is not None)
verifier("Réglages : l'interrupteur revérifie l'abonnement avant d'allumer", "jconv.abonnement_pro(force=True)" in ui)
verifier("Réglages : l'interrupteur n'apparaît allumé que si l'abonnement est vérifié",
         'bool(valeur("conversation")) and bool(getattr(jconv, "AUTORISE", False))' in ui)

print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
if RATES:
    print("Ratés :", ", ".join(RATES))
sys.stdout.flush()
os._exit(1 if RATES else 0)
