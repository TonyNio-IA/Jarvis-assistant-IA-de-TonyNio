# -*- coding: utf-8 -*-
"""
JARVIS - garde-fou de Claude (1.74), lancé par Claude Code AVANT chaque commande PowerShell (crochet « PreToolUse »).

Il bloque (code de sortie 2, la raison est donnée à Claude) une commande qui simule le clavier ou la souris
(SendKeys, mouse_event, SetCursorPos, UI Automation…) :
  - si un jeu est au premier plan, ou si la commande vise un jeu ou son lanceur (risque de bannissement),
    sauf autorisation donnée après l'avertissement (« oui, je prends le risque », 3 minutes) ;
  - toujours, si une règle permanente de l'utilisateur interdit d'agir dans ce jeu ou cette application.
Lancer un jeu (Start-Process…) reste possible. En cas de problème dans ce garde-fou, la commande passe (il ne doit
jamais empêcher Jarvis de marcher) ; l'erreur est notée dans garde_jeux.log.
"""
import json
import os
import re
import sys
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)

SIMULATION = re.compile(
    r"sendkeys|sendwait|keybd_event|mouse_event|sendinput|setcursorpos|appactivate|wscript\.shell|"
    r"system\.windows\.forms\.cursor|forms\.cursor|invokepattern|uiautomation|automationelement|\.invoke\(\)|"
    r"postmessage|sendmessage|autohotkey|\.ahk\b|nircmd|pyautogui|pynput|keyboard\.press|mouse\.click|"
    r"user32\.dll|\[dllimport", re.I)


def journal(texte):
    try:
        with open(os.environ.get("JARVIS_GARDE_JOURNAL") or __import__("jarvis_compte").chemin("garde_jeux.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + texte + "\n")
    except Exception:
        pass


# 08/12/2026 (sécurité S1) : si le contrôle des permissions plante, une commande sensible est bloquée (les autres passent,
# pour que Jarvis ne devienne pas muet). Copie simplifiée des familles de jarvis_permissions, pour le cas où il ne se
# charge même pas.
SENSIBLE_SECOURS = re.compile(
    r"remove-item|\brm\s+-\w*[rf]|\bdel\b|\brd\s+/s|\brmdir\b|format-volume|\bformat\s+[a-z]:|clear-recyclebin|rmtree|"
    r"\bcipher\b|\breg(?:\.exe)?\s+(?:add|delete|import|load)|-itemproperty[^|;\n]*hk(?:lm|cu):|\bbcdedit\b|\bschtasks\b|"
    r"scheduledtask|\bsc(?:\.exe)?\s+(?:config|create|delete|stop)|set-executionpolicy|optionalfeature|\bdiskpart\b|"
    r"\bbootrec\b|-service\b|mppreference|realtimemonitoring|advfirewall|netfirewall|windefend|enablelua|consentprompt|"
    r"send-mailmessage|smtp|outlook\.application|sendmail|\bwinget\b|\bchoco|\bscoop\b|\bpip3?\b|\bnpm\b|\bmsiexec\b|"
    r"appxpackage|invoke-webrequest|invoke-restmethod|\biwr\b|\birm\b|bitstransfer|\bcurl|\bwget\b|downloadfile", re.I)


def _sensible(commande):
    try:
        import jarvis_permissions
        return bool(jarvis_permissions.classer(commande)) or bool(SENSIBLE_SECOURS.search(commande or ""))
    except Exception:
        return bool(SENSIBLE_SECOURS.search(commande or ""))


REFUS_ERREUR = ("Bloqué par Jarvis : le contrôle de sécurité de Jarvis a eu une erreur, et cette commande touche à quelque "
                "chose de sensible (suppression, système, sécurité, envoi ou installation). Par prudence, ne la lance pas et "
                "n'essaie pas autrement. Dis simplement à l'utilisateur que Jarvis n'a pas pu vérifier cette action, et qu'il "
                "peut réessayer après avoir redémarré Jarvis (« Jarvis, redémarre-toi »).")


def decision(commande):
    """None si la commande peut passer, sinon la raison du refus (pour Claude)."""
    try:                                      # permissions à niveaux (suppression, système, sécurité, envoi, installation)
        import jarvis_permissions
        refus = jarvis_permissions.decision(commande)
        if refus:
            return refus
    except Exception as erreur:
        if _sensible(commande):
            journal("permissions : erreur, commande sensible bloquée par prudence : " + repr(erreur)[:200])
            return REFUS_ERREUR
        journal("permissions : erreur (commande sans risque, elle passe) : " + repr(erreur)[:200])
    if not SIMULATION.search(commande or ""):
        return None
    import jarvis_jeux
    import jarvis_regles
    cibles = list(jarvis_jeux.jeux_nommes(commande))
    actif = jarvis_jeux.jeu_actif()
    if actif and actif not in cibles:
        cibles.append(actif)
    for cible in cibles:                                          # règle de l'utilisateur : jamais, même autorisé
        regle = jarvis_regles.interdit_dans(cible)
        if regle:
            jarvis_jeux.noter_refus(cible)
            jarvis_regles.noter_refus(regle)
            return (f"Bloqué par Jarvis : l'utilisateur te l'a interdit (règle permanente : « {regle} »). Ne le fais pas, "
                    f"n'essaie pas autrement, et dis-lui simplement que tu respectes sa règle.")
    for r in jarvis_regles.toutes():                              # règle sur une application (« ne clique jamais dans Word »)
        t = jarvis_regles._simple(r["texte"])
        mots = [m for m in re.findall(r"[a-z0-9]{4,}", t) if m not in _MOTS_REGLE]
        if re.search(r"\b(?:cliqu\w*|clic|touch\w*|tap\w*|appui\w*)\b", t) and any(m in commande.lower() for m in mots):
            return (f"Bloqué par Jarvis : l'utilisateur te l'a interdit (règle permanente : « {r['texte']} »). "
                    "Ne le fais pas et dis-lui que tu respectes sa règle.")
    if cibles and not jarvis_jeux.autorise():
        jarvis_jeux.noter_refus(cibles[0])
        return (f"Bloqué par Jarvis : pas de clic ni de touche dans un jeu ({cibles[0]}), son compte pourrait être banni pour "
                "triche. Ne réessaie pas autrement. Dis-lui en une phrase que tu ne le fais pas à cause du risque de "
                "bannissement, et que s'il le veut vraiment, il doit dire : oui, je prends le risque.")
    return None


_MOTS_REGLE = set("""clique cliquer cliques touche toucher appuie appuyer jamais plus dans sur avec pour les des une sans
tape taper fenetre fenetres application applications programme jarvis""".split())


def main():
    try:
        d = json.loads(sys.stdin.read() or "{}")
        if str(d.get("tool_name", "")) not in ("PowerShell", "Bash"):
            return 0
        commande = str((d.get("tool_input") or {}).get("command", ""))
        raison = decision(commande)
    except Exception as erreur:
        try:
            if _sensible(commande):          # 08/12/2026 (S1) : une commande sensible ne passe pas sur une erreur
                journal("erreur, commande sensible bloquée par prudence : " + repr(erreur)[:300])
                sys.stderr.write(REFUS_ERREUR)
                return 2
        except Exception:
            pass
        journal("erreur (la commande passe) : " + repr(erreur)[:300])
        return 0
    if raison:
        journal("bloqué : " + commande[:300].replace("\n", " ") + " | " + raison[:200])
        sys.stderr.write(raison)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
