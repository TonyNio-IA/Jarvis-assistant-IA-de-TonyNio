# -*- coding: utf-8 -*-
"""12/12/2026 - corrections tirées du tour du Google Drive et du Centre de contrôle.
Fautes d'écriture comprises en local, « tu peux parler plus fort » = volume, « Liaison avec le téléphone » n'est plus
« plusieurs étapes », musique « sur Deezer / Spotify », arrêts qui ne sont pas des plantages."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_comprendre as JC
import jarvis_assistants as JA
import jarvis_rapports as JR

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


N = JC.normaliser
for phrase in ("étteint toi", "éteint toi", "étein toi", "j'éteins toi", "etteins toi"):
    verifier("éteins-toi" in N(phrase), f"« {phrase} » -> {N(phrase)}")
verifier(N("tu peux parler plus fort ?").startswith("parle plus fort"), "parler plus fort -> " + N("tu peux parler plus fort ?"))
verifier(N("pouvez-vous parler moins fort").startswith("parle moins fort"), "parler moins fort")
for phrase in ("ouvre tes paremetre stp", "ouvre t'es paramètre", "ouvre tes reglage"):
    verifier("tes paramètres" in N(phrase), f"« {phrase} » -> {N(phrase)}")
verifier("l'heure" in N("done moi lheur") and N("done moi lheur").startswith("donne-moi"), "done moi lheur -> " + N("done moi lheur"))
verifier(N("regle l'heur") == "ouvre date et heure", "regle l'heur -> " + N("regle l'heur"))
verifier(N("instal gemeni") == "installe gemini", "instal gemeni -> " + N("instal gemeni"))
verifier(N("branch du mini") == "branche gemini", "branch du mini -> " + N("branch du mini"))
verifier(N("continue la musique de spotify") == "reprends la musique", "continue la musique de spotify")
verifier(N("fais jouer spotify") == "reprends la musique", "fais jouer spotify")
# ce qui ne doit pas changer
verifier(N("quelle heure est-il") == JC.normaliser("quelle heure est-il") and "heure" in N("quelle heure est-il"), "quelle heure est-il intact")
verifier("éteins-toi" not in N("j'éteins la lumière"), "« j'éteins la lumière » n'est pas « éteins-toi »")
verifier("gemini" not in N("le mini golf"), "« le mini golf » n'est pas Gemini")

# « plusieurs étapes » : seulement avec et / puis / ensuite
r = JA.reponse_action("ouvre Liaison avec le téléphone", claude_present=False) or ""
verifier("plusieurs étapes" not in r, "Liaison avec le téléphone : pas « plusieurs étapes »")
r = JA.reponse_action("lance AC/DC sur Deezer", claude_present=False) or ""
verifier("plusieurs étapes" not in r, "AC/DC sur Deezer : pas « plusieurs étapes »")
r = JA.reponse_action("ouvre Chrome et cherche des chats", claude_present=False) or ""
verifier("plusieurs étapes" in r, "ouvre Chrome et cherche : toujours « plusieurs étapes »")

# arrêts qui ne sont pas des plantages
s = ["(Jarvis s'arrête de lui-même, sans erreur : le gardien va le relancer.)",
     "[gardien] Jarvis s'est arrêté tout seul (code 1) après 21731 s"]
verifier(JR.arrets_inattendus(s) == [], "relance voulue (micro perdu) : pas un plantage")
s = ["Jarvis est prêt", "[gardien] Jarvis s'est arrêté tout seul (code 3221226091) après 0 s"]
verifier(JR.arrets_inattendus(s) == [], "0xC000026B (Windows s'éteint) : pas un plantage")
s = ["Erreur Jarvis : boum", "Traceback (most recent call last):", "[gardien] Jarvis s'est arrêté tout seul (code 1) après 30 s"]
verifier(len(JR.arrets_inattendus(s)) == 1, "une vraie erreur Python reste relevée")

# Vérifier aussi le bilan global envoyé au Centre et pas seulement le détail.
from unittest.mock import patch
from io import StringIO
for code, avant, attendu in [
    ("1", "Jarvis s'arrête de lui-même", 0), ("3221226091", "Windows", 0),
    ("1", "Erreur Jarvis", 1), ("-1073741819", "Erreur native", 1)]:
    debut = "===== démarrage de Jarvis ====="
    contenu = "\n".join([debut, avant, f"[gardien] Jarvis s'est arrêté tout seul (code {code}) après 17 s", debut])
    with patch.object(JR, "open", side_effect=lambda path, **kw: StringIO(contenu if str(path).endswith("jarvis.log") else ""), create=True), patch.object(JR, "_lire_journal", return_value=[]), patch.object(JR, "noter") as note:
        JR._erreurs_du_journal_precedent()
        sources = [a.kwargs.get("source") for a in note.call_args_list]
        verifier(sources.count("gardien") == attendu and sources.count("arrêt inattendu") == attendu, "résumé et détail " + avant + " " + str(sources))
print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
