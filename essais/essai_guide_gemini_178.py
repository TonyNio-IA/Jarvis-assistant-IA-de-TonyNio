# -*- coding: utf-8 -*-
"""1.78 : sans Claude, au premier lancement, le guide Gemini s'ouvre une seule fois (repère posé par l'installateur)."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_premiers_pas as pp
import jarvis_guide_ia

bons = rates = 0
def verifie(nom, ok):
    global bons, rates
    bons += bool(ok); rates += (not ok)
    print("  OK   " if ok else "  RATÉ ", nom)

ouvertures = []
jarvis_guide_ia.ouvrir = lambda: ouvertures.append(1)
pp._accord_en_attente = lambda: False
tmp = tempfile.mkdtemp()

def essai(nom, gemini_ou_claude, enfant, repere_present=True, attendu=1):
    del ouvertures[:]
    pp.REPERE_GEMINI = os.path.join(tmp, "guide_gemini.flag")
    if os.path.exists(pp.REPERE_GEMINI):
        os.remove(pp.REPERE_GEMINI)
    if repere_present:
        open(pp.REPERE_GEMINI, "w").write("1")
    pp.gemini_ou_claude_present = lambda: gemini_ou_claude
    pp._enfant_ou_invite = lambda: enfant
    lance = pp.guide_gemini_au_demarrage(delai=0.1)
    time.sleep(0.8)
    verifie(nom + " : guide ouvert %d fois" % attendu, len(ouvertures) == attendu)
    verifie(nom + " : repère effacé", not os.path.exists(pp.REPERE_GEMINI))
    return lance

essai("installation sans Claude, ni Gemini", False, False, attendu=1)
essai("Gemini ou Claude déjà là", True, False, attendu=0)
essai("mode enfant ou invité", False, True, attendu=0)
lance = essai("pas de repère (lancement normal)", False, False, repere_present=False, attendu=0)
verifie("pas de repère : rien n'est lancé", lance is False)
# une seconde fois de suite : le repère a disparu, donc rien
del ouvertures[:]
verifie("jamais deux fois", pp.guide_gemini_au_demarrage(delai=0.1) is False and not ouvertures)
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_claude.py"), encoding="utf-8").read()
verifie("jarvis_claude l'appelle au démarrage", "guide_gemini_au_demarrage()" in src)
print("\nRÉSULTAT : %d bons, %d ratés" % (bons, rates))
sys.exit(1 if rates else 0)
