# -*- coding: utf-8 -*-
"""2.23, lot 24 : recherche des réglages classée (20, 76), profils avec des boutons (148), aide et mémoire (146, 150). Lecture du code et de l'index, aucune fenêtre."""
import ast, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
import jarvis_reglages_ui as U, jarvis_recherche_reglages as Q
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
S = open(os.path.join(bac.SOURCE, "jarvis_reglages_ui.py"), encoding="utf-8").read()
G = ast.literal_eval(re.search(r"\n    GROUPES = (\[.*?\]\n)", S, re.S).group(1)); I = list(U.index_des_reglages(G))
C = [("son", "Son"), ("micro", "Son"), ("mirco", "Son"), ("voix", "Son"), ("don", "Soutenir Jarvis"), ("ville", "Profils"), ("vouvoyer", "Profils"), ("raccourci", "Aide"), ("parle trop", "Profils"), ("il ne m'entend pas", "Son"), ("bip", "Son"), ("couleur", "Apparence"), ("thème", "Apparence"),
     ("mode nuit", "Apparence"), ("mode enfant", "Profils"), ("discord", "Assistance"), ("discrod", "Assistance"), ("telegram", "Comptes"), ("agenda", "Comptes"), ("mail", "Comptes"), ("gmail", "Comptes"), ("gemini", "Assistants"), ("claude", "Assistants"), ("chatgpt", "Assistants"), ("clé api", "Assistants"), ("obsidian", "Mémoire"), ("oublier", "Mémoire"),
     ("historique", "Historique"), ("sauvegarde", "Système"), ("démarrage", "Système"), ("mise à jour", "À propos"), ("désinstaller", "À propos"), ("météo", "Alertes"), ("mode jeu", "Alertes"), ("taille", "Réacteur"), ("vie privée", "Rapports"), ("rapport", "Rapports"), ("casque", "Son"), ("haut-parleur", "Son"), ("conversation", "Conversation vocale"), ("bug", "Assistance"),
     ("lumières", "Comptes"), ("vitesse de la voix", "Son"), ("remettre par défaut", "Système"), ("ça rame", "Santé"), ("je veux qu'il me dise tu", "Profils"), ("le rond est trop gros", "Réacteur"), ("il démarre pas tout seul", "Système"), ("j'entends rien", "Son"), ("changer la voix", "Son"), ("enregistrements", "Rapports"), ("relier mon calendrier", "Comptes"), ("obisdian", "Mémoire"),
     ("brancher une ia", "Assistants"), ("problème de micro", "Son"), ("jarvis sur mon téléphone", "Comptes"), ("alerte orage", "Alertes"), ("effacer ce qu'il sait", "Mémoire"), ("réinitialiser", "Système"), ("quelle version j'ai", "À propos"), ("écrire au créateur", "Assistance"), ("profil de ma fille", "Profils"), ("danse avec la musique", "Réacteur"), ("parle plus lentement", "Son"), ("réponses courtes", "Profils"), ("ollama", "Assistants")]
premier = trois = 0; loin = []
for q, a in C:
    p = list(dict.fromkeys(x[1] for x in U.chercher_reglages(q, I))); premier += p[:1] == [a]; trois += a in p[:3]
    if a not in p[:3]: loin.append((q, a, p[:3]))
print(f"bonne page en premier : {premier} sur {len(C)} ; dans les trois premières : {trois}"); print("à revoir :", [(q, a, list(dict.fromkeys(x[1] for x in U.chercher_reglages(q, I)))[:2]) for q, a in C if [x[1] for x in U.chercher_reglages(q, I)][:1] != [a]])
v(premier >= 0.85 * len(C), "au moins 85 % en premier", premier); v(trois >= 0.95 * len(C), "au moins 95 % dans les trois premières", loin)
v(U.chercher_reglages("zzqqxx", I) == [], "mot inconnu : rien d'inventé", U.chercher_reglages("zzqqxx", I)[:2]); v(all(U.chercher_reglages(e[2], I)[0][0] == e[2] or U.chercher_reglages(e[2], I)[0][1] == e[1] for e in U.REGLAGES), "chaque réglage écrit en entier : trouvé en premier", [e[2] for e in U.REGLAGES if U.chercher_reglages(e[2], I)[0][1] != e[1]][:5])
v("Nouveau (1.85)" not in S and S.count('boutons_lien = (("Relier mon Discord", False),)') == 1, "aide : plus de « nouveau » périmé, pas de « Délier » sans compte")
v(all(x in S for x in ("def ajouter_profil", "def utiliser_profil", "def supprimer_profil", "askyesno(\"Jarvis\", f\"Supprimer le profil de")), "profils : trois boutons, confirmation avant de supprimer")
import jarvis_profils as P
v(P._creer("Zorbine", False) == "zorbine" and "Zorbine" in P._noms() and "Bonjour Zorbine" in P._passer("zorbine"), "les fonctions des boutons marchent"); v(P._passer(None).startswith("Je passe sur le profil principal"), "retour au profil principal")
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
