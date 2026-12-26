# -*- coding: utf-8 -*-
"""Essai (04/12/2026) : le mode jeu (2.04). Phrases sans IA, phrases mises de côté puis rendues, mode automatique
(entrée, Alt+Tab, sortie, lanceurs, fin à la voix), branchements dans Jarvis, et la règle de TonyNio : le mode jeu ne
touche qu'à Jarvis. Dossier provisoire (mkdtemp), aucun jeu ni aucune fenêtre."""
import ast
import os
import queue
import re
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_mode_jeu_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


def source(nom):
    with open(os.path.join(RACINE, nom), encoding="utf-8") as f:
        return f.read()


import jarvis_mode_jeu as M

# ---------------------------------------------------------------- 1. les phrases
ouvertures = []
ouvrir = lambda: ouvertures.append(1) or True


def dit(phrase):
    return M.commande(phrase, ouvrir=ouvrir)


verifie("au départ : pas de mode jeu, automatique coupé", not M.actif() and M.AUTO is False)
for p in ("mode jeu", "Jarvis, active le mode jeu", "mets-toi en mode jeu", "passe en mode gaming", "mad gaming",
          "mod gaming", "lance le mode jeu", "est-ce que tu peux activer le mode jeu"):
    r = dit(p)
    verifie(f"« {p} » : mode jeu activé", M.actif() and r and r.startswith("Mode jeu activé"), str(r))
    verifie(f"« {p} » puis « fin du mode jeu » : terminé", dit("fin du mode jeu") == "Mode jeu terminé, je reprends comme avant."
            and not M.actif())
dit("mode jeu")
verifie("déjà actif : il le dit", dit("active le mode jeu").startswith("Je suis déjà en mode jeu"))
for p in ("est-ce que tu es en mode jeu", "tu es en mode jeu ?", "est-ce que le mode jeu est activé"):
    verifie(f"« {p} » : oui", (dit(p) or "").startswith("Oui, je suis en mode jeu"))
for p in ("désactive le mode jeu", "arrête le mode jeu", "sors du mode gaming", "quitte le mode jeu", "j'ai fini de jouer",
          "j'ai fini ma partie", "coupe le mode jeu", "est-ce que tu peux arrêter le mode jeu"):
    dit("mode jeu")
    r = dit(p)
    verifie(f"« {p} » : fin du mode jeu", not M.actif() and (r or "").startswith("Mode jeu terminé"), str(r))
verifie("fin alors qu'il n'était pas actif : il le dit", dit("désactive le mode jeu") == "Le mode jeu n'était pas activé.")
verifie("« j'ai fini de jouer » sans mode jeu : laissé au reste de Jarvis", dit("j'ai fini de jouer") is None)
verifie("état quand il n'est pas actif : non", (dit("est-ce que tu es en mode jeu") or "").startswith("Non"))
for p in ("c'est quoi le mode jeu", "comment marche le mode jeu", "tu as un mode jeu ?", "à quoi sert le mode jeu"):
    r = dit(p) or ""
    verifie(f"« {p} » : explication avec la place du réglage", "me rend discret" in r and "Mode jeu automatique" in r
            and not M.actif(), r[:80])
for p in ("active le mode jeu automatique", "mode jeu automatique", "où se trouve le mode jeu automatique",
          "comment activer le mode jeu", "mets le mode jeu tout seul quand je lance un jeu", "où est le mode jeu"):
    avant = len(ouvertures)
    r = dit(p) or ""
    verifie(f"« {p} » : redirigé vers les Réglages (ouverts)", len(ouvertures) == avant + 1 and "Mode jeu automatique" in r
            and "Mon PC" in r and not M.actif() and M.AUTO is False, r[:80])
for p in ("mets la télé en mode jeu", "active le mode jeu de la PS5", "mode jeu de Windows", "quelle heure est-il",
          "le mode jeu de mon écran", ""):
    verifie(f"« {p} » : pas pour le mode jeu de Jarvis", dit(p) is None and not M.actif())
verifie("« ne mets pas le mode jeu » : rien ne change, et c'est dit (2.23)", "rien" in str(dit("ne mets pas le mode jeu")) and not M.actif(), dit("ne mets pas le mode jeu"))
verifie("aucune phrase n'utilise d'impératif à tutoyer (« dis », « redis »)",
        not re.search(r"(?:\"|[.:!?] )(?:Dis|Redis|Fais|Va|Dites)\b", source("jarvis_mode_jeu.py").split("def commande")[1]))

# ---------------------------------------------------------------- 2. les phrases mises de côté
rendus = []
M.rendre = lambda texte, sorte: rendus.append((texte, sorte))
verifie("hors mode jeu : rien n'est gardé", M.garder("Bonjour TonyNio.", None) is False)
dit("mode jeu")
verifie("rappel : passe quand même", M.garder("Rappel : les pâtes.", "rappel") is False)
verifie("alerte météo : passe quand même", M.garder("Vigilance orange.", "alerte") is False)
verifie("point du jour : mis de côté", M.garder("Voici ton point du jour.", False) is True)
verifie("salut / bilan : mis de côté", M.garder("Bonsoir.", None) is True and M.nombre_de_cote() == 2)
for i in range(15):
    M.garder(f"phrase {i}", None)
verifie("au plus 10 phrases gardées", M.nombre_de_cote() == M.MAX_DE_COTE)
r = dit("fin du mode jeu")
verifie("à la fin : toutes rendues à Jarvis, dans l'ordre", len(rendus) == 10 and rendus[-1] == ("phrase 14", None), str(rendus[:2]))
verifie("à la fin : il annonce ce qu'il a gardé", "J'ai gardé 10 choses à te dire" in (r or ""), r)
rendus.clear()
dit("mode jeu")
M.garder("Une seule.", None)
verifie("une seule phrase gardée : au singulier", "J'ai gardé une chose à te dire" in (dit("fin du mode jeu") or ""))

# ---------------------------------------------------------------- 3. l'automatique
dits = []
M.prevenir = dits.append
premier = ["Valorant"]
tournent = ["Valorant"]
import types
faux_jeux = types.SimpleNamespace(jeu_actif=lambda: premier[0], jeux_lances=lambda: list(tournent) + ["Steam", "le client Riot"])
vrai_jeux = sys.modules.get("jarvis_jeux")
sys.modules["jarvis_jeux"] = faux_jeux          # les vraies fonctions du mode jeu, sur un faux PC
P, Q = M._jeu_au_premier_plan, M._jeux_qui_tournent
t0 = 100000.0
M.AUTO = False
M.un_tour(t0, P, Q); M.un_tour(t0 + 60, P, Q)
verifie("automatique coupé : un jeu au premier plan ne change rien", not M.actif())
M.AUTO = True
M.un_tour(t0, P, Q); M.un_tour(t0 + 10, P, Q)
verifie("jeu au premier plan depuis 10 s : pas encore", not M.actif())
M.un_tour(t0 + 31, P, Q)
verifie("après 30 s : mode jeu automatique", M.actif() and M.raison() == "auto" and "Valorant" in (dits[-1] if dits else ""))
premier[0] = None
for dt in (40, 120, 400):
    M.un_tour(t0 + dt, P, Q)
verifie("Alt+Tab (le jeu tourne encore derrière) : reste en mode jeu", M.actif())
tournent.clear()
M.un_tour(t0 + 410, P, Q); M.un_tour(t0 + 440, P, Q)
verifie("jeu fermé depuis 30 s : pas encore fini", M.actif())
M.garder("Annonce gardée.", None)
M.un_tour(t0 + 471, P, Q)
verifie("jeu fermé depuis 1 minute : fin, et ce qui était gardé est rendu",
        not M.actif() and rendus[-1] == ("Annonce gardée.", None) and dits[-1].startswith("Fin du mode jeu"))
premier[0] = "Steam"
for dt in (500, 520, 560):
    M.un_tour(t0 + dt, P, Q)
verifie("un lanceur (Steam) au premier plan : pas de mode jeu", not M.actif())
premier[0] = M.JEU_INCONNU
for dt in (600, 605, 640):
    M.un_tour(t0 + dt, P, Q)
verifie("jeu inconnu en plein écran : mode jeu", M.actif())
premier[0] = None
M.un_tour(t0 + 650, P, Q); M.un_tour(t0 + 711, P, Q)
verifie("jeu inconnu quitté depuis 1 minute : fin", not M.actif())
premier[0], tournent[:] = "Valorant", ["Valorant"]
for dt in (800, 805, 840):
    M.un_tour(t0 + dt, P, Q)
dit("fin du mode jeu")
for dt in (850, 900, 1000):
    M.un_tour(t0 + dt, P, Q)
verifie("« fin du mode jeu » pendant la partie : pas de retour automatique tant que le jeu est là", not M.actif())
premier[0] = None
for dt in (1010, 1020, 1081):
    M.un_tour(t0 + dt, P, Q)
premier[0] = "Valorant"
for dt in (1100, 1105, 1140):
    M.un_tour(t0 + dt, P, Q)
verifie("partie suivante (jeu relancé) : l'automatique revient", M.actif() and M.raison() == "auto")
M.AUTO = False
M.un_tour(t0 + 1150, P, Q)
verifie("automatique coupé dans les Réglages : le mode jeu automatique s'arrête", not M.actif())
M.AUTO = True
dit("mode jeu")
premier[0], tournent[:] = None, []
for dt in (1200, 1300, 1400):
    M.un_tour(t0 + dt, P, Q)
verifie("mis à la voix : la fin d'un jeu ne l'arrête pas", M.actif() and M.raison() == "voix")
M._etat["depuis"] -= M.DUREE_MAX_S + 1
verifie("sécurité : oublié plus de 8 heures, il s'arrête", not M.actif())
M.AUTO = False
if vrai_jeux is not None:
    sys.modules["jarvis_jeux"] = vrai_jeux
else:
    sys.modules.pop("jarvis_jeux", None)

# ---------------------------------------------------------------- 4. ce que Jarvis dit de lui-même
import jarvis_annonces
import jarvis_initiative
import jarvis_veille
import jarvis_alertes

dit("mode jeu")
jarvis_annonces._a_dire.append(("essai-mode-jeu", "Une annonce."))
verifie("annonce publiée : pas dite pendant le mode jeu, gardée", jarvis_annonces.a_dire() is None
        and ("essai-mode-jeu", "Une annonce.") in jarvis_annonces._a_dire)
jarvis_annonces._a_dire.remove(("essai-mode-jeu", "Une annonce."))
verifie("veille des sujets : rien pendant le mode jeu", jarvis_veille.a_dire() is None)
verifie("initiatives : aucune proposition pendant le mode jeu", jarvis_initiative._empeche() is True)
verifie("alerte « PC trop sollicité » : coupée pendant le mode jeu", jarvis_alertes._mode_jeu() is True)
dit("fin du mode jeu")
verifie("hors mode jeu : alertes et veille comme avant", jarvis_alertes._mode_jeu() is False)

# la file de Jarvis (jarvis_claude._prochaine_parole), sans charger tout Jarvis
SC = source("jarvis_claude.py")
arbre = ast.parse(SC)
fonction = next(n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "_prochaine_parole")
espace = {"queue": queue, "point_pret": queue.Queue()}
exec(compile(ast.Module(body=[fonction], type_ignores=[]), "jarvis_claude.py", "exec"), espace)
file = espace["point_pret"]
dit("mode jeu")
for element in (("Bonjour.", None), ("Rappel : les pâtes.", "rappel"), ("Point du jour.", False), ("Vigilance.", "alerte")):
    file.put(element)
premiers = [espace["_prochaine_parole"](), espace["_prochaine_parole"](), espace["_prochaine_parole"]()]
verifie("file de Jarvis en mode jeu : seuls le rappel et l'alerte sont dits",
        premiers == [("Rappel : les pâtes.", "rappel"), ("Vigilance.", "alerte"), None], str(premiers))
M.rendre = lambda texte, sorte: file.put((texte, sorte))
dit("fin du mode jeu")
apres = [espace["_prochaine_parole"](), espace["_prochaine_parole"](), espace["_prochaine_parole"]()]
verifie("à la fin du mode jeu : le salut et le point du jour reviennent dans la file",
        apres == [("Bonjour.", None), ("Point du jour.", False), None], str(apres))

# ---------------------------------------------------------------- 5. branchements dans Jarvis
verifie("jarvis_claude : la file passe par _prochaine_parole (micro et sans micro)",
        SC.count("suivant = _prochaine_parole() if not point_pret.empty() else None") == 2
        and "texte, erreur = point_pret.get()" not in SC)
# P2 (08/12/2026) : le préavis d'une minute est lui aussi retenu pendant le mode jeu (2 endroits x 2)
verifie("jarvis_claude : mise à jour forcée et son préavis retenus pendant le mode jeu (2 endroits)",
        SC.count("point_pret.empty() and not _mode_jeu_actif()") == 4)
verifie("jarvis_claude : annonce de mise à jour retenue", "and not _mode_jeu_actif() and jarvis_maj.a_annoncer()" in SC)
verifie("jarvis_claude : pas d'écoute de suite en mode jeu", "if not attend_reponse and _mode_jeu_actif():" in SC)
verifie("jarvis_claude : pas de question ni d'astuce après une réponse", "if _mode_jeu_actif():                        # 2.04" in SC)
verifie("jarvis_claude : pas de demande sans « Jarvis » (conversation)", "not _mode_jeu_actif() and jarvis_conversation.sans_nom(" in SC)
verifie("jarvis_claude : mode jeu branché au démarrage (rendre, prévenir, automatique)",
        "jarvis_mode_jeu.rendre = lambda texte, sorte: point_pret.put((texte, sorte))" in SC and "jarvis_mode_jeu.surveiller()" in SC)
SCo = source("jarvis_commandes.py")
verifie("jarvis_commandes : le mode jeu dans la chaîne des commandes", '("mode_jeu", lambda: __import__("jarvis_mode_jeu").commande(t))' in SCo)
import jarvis_demandes0412 as D
r = D.commande("c'est quoi le mode jeu")
verifie("ancienne réponse « pas encore de mode jeu » remplacée", "pas encore de mode jeu" not in source("jarvis_demandes0412.py")
        and "me rend discret" in (r or ""))
SA = source("jarvis_affichage.py")
verifie("réacteur : allure sobre en mode jeu, sans toucher à mode_leger.json",
        'self._leger = bool(getattr(self, "_leger_fichier", False)) or _mode_jeu_actif()' in SA
        and SA.count('self._leger_fichier = ') == 2)
SR = source("jarvis_reglages_ui.py")
verifie("Réglages : case « Mode jeu automatique », page Alertes et automatismes, avec son aide",
        '("mode_jeu_auto", "Alertes", "Mode jeu automatique' in SR and '"mode_jeu_auto": "Quand un jeu' in SR
        and 'for c in ("routines_prog", "veille", "mode_jeu_auto"):' in SR)
verifie("Réglages : la phrase de Jarvis nomme bien la page", 'titre("Alertes et automatismes"' in SR
        and '("Mon PC", ("Système", "Alertes", "Santé"))' in SR)

# ---------------------------------------------------------------- 6. la règle : ne toucher qu'à Jarvis
SM = source("jarvis_mode_jeu.py").split('"""', 2)[2]          # le code, sans le texte d'en-tête
interdits = re.findall(r"subprocess|os\.system|os\.kill|taskkill|\.terminate\(|\.kill\(|\.suspend\(|winreg|nice\(|"
                       r"SetPriority|powercfg|ollama|keep_alive|open\([^)]*['\"]w", SM, re.I)
verifie("le mode jeu ne lance, n'arrête ni ne règle aucun programme ni Windows", not interdits, str(interdits))
verifie("il n'écrit aucun fichier (le réglage passe par les Réglages, preferences.json)", "json.dump" not in SM and "open(" not in SM)

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
