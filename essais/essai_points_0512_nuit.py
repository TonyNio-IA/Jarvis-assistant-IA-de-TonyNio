# -*- coding: utf-8 -*-
"""Essai (05/12/2026, nuit) : corrections tirées du contrôle du Centre après la 2.05.
  1. Claude installé mais pas relié : plus d'attente d'une minute toutes les cinq minutes (PC fca49c) ;
  2. conversations à côté du micro prises pour des demandes (PC 8af60a, fca49c), et « FAIRERE: » affiché ;
  3. « j'ai coupé le micro et tu réponds toujours » (PC 80271e, 4c2f22) ;
  4. Jarvis qui se coupe la parole avec sa propre voix (PC 80271e) ;
  5 et 6. « Ouvrons, Gestionnaire de tâches » et la demande prise pour un texte extérieur : déjà corrigés, revérifiés.
Dossier provisoire, rien n'est lancé."""
import ast
import os
import re
import sys
import tempfile
import unicodedata

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_points_0512_"))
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


source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
arbre = ast.parse(source)


def extrait(*noms):
    code = []
    for n in arbre.body:
        if isinstance(n, ast.Assign) and any(isinstance(c, ast.Name) and c.id in noms for c in n.targets):
            code.append(ast.get_source_segment(source, n))
        if isinstance(n, ast.FunctionDef) and n.name in noms:
            code.append(ast.get_source_segment(source, n))
    return "\n\n".join(code)


# ---------- 1. Claude pas relié : on revérifie le compte, on n'attend plus Claude ----------
secours = extrait("demander_avec_secours")
verifie("1. après 5 minutes, le compte est revérifié (une ou deux secondes)", "etat_compte_claude(force=True)" in secours)
verifie("1. seulement quand il était déjà inutilisable", 'if etat_connu in ("absent", "deconnecte", "sans_abonnement") else ""' in secours)
verifie("1. et Claude est toujours sauté quand le compte n'est pas relié", "Claude sauté" in secours)

# ---------- 2. suites sans « Jarvis » : les deux écoutes doivent se ressembler ----------
espace = {"re": re, "unicodedata": unicodedata, "jarvis_nom_appel": type("N", (), {"motif": staticmethod(lambda: "jarvis")})()}
try:
    exec(extrait("SUITE_RESSEMBLANCE_MIN", "SUITE_MOTS_MIN", "_normaliser", "_suite_incoherente"), espace)
    juge = espace["_suite_incoherente"]
except Exception as erreur:
    juge = None
    verifie("2. le filtre des suites se charge", False, repr(erreur))
if juge:
    a_cote = [("C'est micro branché, c'est pour ça.", "debbie gros broc"),
              ("Les ordres qui ont pleins de vivre à la cour, pour qu'il y en masse.", "son mari actes savoir plus"),
              ("J'ai fait un peu d'hôpital, mais j'ai l'impression que j'en ai vu.", "ai envoyé gratuitement pour avoir il faut joint")]
    for w, v in a_cote:
        verifie("2. conversation à côté ignorée : « %s »" % w[:45], juge([w, v]))
    vraies = [("Quelle est la capitale de l'Australie ?", "quelle est la capitale de l'australie"),
              ("Et demain, il fera quel temps ?", "et demain il fera quel temps"),
              ("Mets le volume à 35 %.", "mais le volume un trente-cinq pour cent"),
              ("Jarvis, les ordres qui ont plein de vivres.", "son mari actes savoir plus"),
              ("Oui.", "oui"), ("Non merci.", "nan messi")]
    for w, v in vraies:
        verifie("2. vraie suite gardée : « %s »" % w, not juge([w, v]))
    verifie("2. une seule écoute (commande simple) : jamais ignorée", not juge(["mets pause"]) and not juge([]) and not juge(None))
conv = extrait("conversation")
verifie("2. le filtre est branché sur l'écoute des suites", "_suite_incoherente(deux_ecoutes)" in conv)   # 07/12/2026 : les deux écoutes gardées à part (Parakeet)
verifie("2. jamais quand Jarvis attend un oui ou un non", "not jarvis_commandes.confirmation_en_attente()" in conv.split("_suite_incoherente(deux_ecoutes)")[0][-200:])

import jarvis_actions_ia as A
rep = "Très bien.\nFAIRERE: mets le volume à 90 pourcent"
verifie("2. « FAIRERE: » est compris comme une action", A.lignes(rep) == ["mets le volume à 90 pourcent"], str(A.lignes(rep)))
verifie("2. et n'est jamais dit ni affiché", "FAIR" not in A.retirer(rep) and A.retirer(rep) == "Très bien.", A.retirer(rep))
verifie("2. « FAIRE: » marche toujours", A.lignes("FAIRE: ouvre Discord") == ["ouvre Discord"])
verifie("2. une phrase ordinaire avec « faire : » n'est pas une action", A.lignes("Voici ce qu'il faut faire : rien.") == [])

# ---------- 3. « j'ai coupé le micro et tu réponds toujours » ----------
import jarvis_commandes_base as B
B._nom_du_micro = lambda: "Réseau de microphones (Realtek)"
for phrase in ("comment ça se fait que tu arrives à m'entendre malgré le micro coupé ?",
               "t'es bizarre j'ai coupé le micro tu réponds toujours",
               "pourquoi tu m'entends alors que mon micro est éteint",
               "le micro est désactivé et tu m'écoutes quand même",
               "j'ai débranché le micro, tu continues à répondre"):
    r = B._micro_encore_entendu(phrase)
    verifie("3. expliqué : « %s »" % phrase, bool(r) and "Realtek" in r and "coupe le micro" in r, str(r))
for phrase in ("coupe le micro", "comment couper le micro", "rallume le micro", "mon micro est coupé", "tu m'entends ?",
               "coupe le micro et dis-moi si tu m'entends", "est-ce que tu m'entends bien avec ce micro"):
    verifie("3. inchangé : « %s »" % phrase, B._micro_encore_entendu(phrase) is None, str(B._micro_encore_entendu(phrase)))
B._nom_du_micro = lambda: ""
verifie("3. sans nom de micro, la réponse reste claire", "micro que Windows me donne" in B._micro_encore_entendu("j'ai coupé le micro et tu réponds toujours"))

# ---------- 4. Jarvis coupé par sa propre voix ----------
import jarvis_conversation as C
C.noter_coupure(False, 100.0)
verifie("4. une fausse coupure : rien ne change", not C.coupure_en_pause(101.0))
C.noter_coupure(False, 150.0)
verifie("4. deux fausses coupures de suite : plus de coupure par la voix", C.coupure_en_pause(151.0))
verifie("4. pendant dix minutes seulement", C.coupure_en_pause(700.0) and not C.coupure_en_pause(751.0))
C._coupure_en_pause[0] = 0.0
C.noter_coupure(False, 1000.0); C.noter_coupure(True, 1010.0); C.noter_coupure(False, 1020.0)
verifie("4. une vraie demande après la coupure remet le compte à zéro", not C.coupure_en_pause(1021.0))
C._fausses_coupures.clear()
C.noter_coupure(False, 2000.0); C.noter_coupure(False, 2500.0)
verifie("4. deux fausses coupures éloignées ne comptent pas", not C.coupure_en_pause(2501.0))
C._fausses_coupures.clear()
garde = (C.actif, C._coupure.voix_entendue, C.CASQUE)
C.actif, C._coupure.voix_entendue, C.CASQUE = (lambda: True), (lambda *a, **k: True), True
verifie("4. en temps normal, la voix coupe Jarvis", C.coupure_par_la_voix(b"", "attends", "bonjour", 3000.0) is True)
C._coupure_en_pause[0] = 4000.0
verifie("4. pendant la pause, la voix ne le coupe plus", C.coupure_par_la_voix(b"", "attends", "bonjour", 3500.0) is False)
C._coupure_en_pause[0] = 0.0
C.actif, C._coupure.voix_entendue, C.CASQUE = garde
C.coupe_par_voix, C.audio_coupure = False, []
verifie("4. la boucle note chaque coupure", "jarvis_conversation.noter_coupure(bool(demande) and not residu)" in conv)

# ---------- 5 et 6. déjà corrigés dans la 2.05 : revérifiés ----------
verifie("5. « Ouvrons, Gestionnaire de tâches » est ramené à « ouvre »", bool(B._NOUS_RE.match("ouvrons, gestionnaire de tâches")))
verifie("5. le Gestionnaire des tâches de Windows est connu", "Taskmgr.exe" in open(os.path.join(RACINE, "jarvis_commandes_base.py"), encoding="utf-8").read())
import jarvis_assistants as S
claire = S._demande_claire("« Install mise à jour 2.0 » (autre retranscription possible de la même phrase : « installe mise à jour deux »)")
verifie("6. la demande à deux versions n'est plus donnée entre guillemets à l'assistant", "«" not in claire and "Install mise à jour 2.0" in claire, claire)

# ---------- 7. « Utilise le GPU plutôt que la RAM », « libère ma RAM pour jouer » (trois utilisateurs le 05/12) ----------
import io
import json
import urllib.request
import jarvis_sante_pc as P
P.processus = lambda *a, **k: ({"Chrome": (1.0, 3 * 2 ** 30), "Discord": (0.5, 2 ** 30)}, {"ram": 2 ** 29, "claude_ram": 0, "cpu": 1.0, "claude_cpu": 0.0})
P._vous = lambda: False
sans_ia = P._ia_locale_ou
P._ia_locale_ou = lambda: ""
for phrase in ("Utilise le GPU plutôt que la rame.", "Utilise le GPU plutôt que la ranne.", "Utilise le GPU.",
               "Jarvis, peux-tu utiliser plus de GPU que de RAM ?",
               "Peut-tu utiliser plutôt la mémoire vidéo que la mémeur Rome ?",
               "Jarvis, est-ce que tu peux gérer un peu mieux le GPU et un peu moins le CPU sur l'ordinateur ?",
               "utilise la carte graphique au lieu de la mémoire", "libère ma RAM pour jouer",
               "mets-toi en mode gaming et libère-moi la mémoire", "je vais jouer, vide la ram"):
    r = P.commande(phrase)
    verifie("7. répondu par Jarvis seul : « %s »" % phrase, bool(r) and "carte graphique" in r and "mode jeu" in r and "Chrome" in r, str(r)[:120])
for phrase in ("quelle carte graphique j'ai", "ma carte graphique chauffe", "quel GPU pour jouer à GTA 6",
               "combien coûte une carte graphique", "mets de la musique", "lance un jeu"):
    r = P.commande(phrase)
    verifie("7. pas concerné : « %s »" % phrase, not (r and "remplacer la mémoire vive" in r), str(r)[:120])
r = P.commande("libère de la mémoire")
verifie("7. « libère de la mémoire » garde sa réponse d'avant", not (r and "remplacer la mémoire vive" in r), str(r)[:120])
P._vous = lambda: True
verifie("7. au vouvoiement aussi", "dites" in P.commande("Utilise le GPU plutôt que la RAM").lower())
P._vous = lambda: False

# où tourne l'IA locale : lu dans Ollama, seulement s'il est ouvert
P._ia_locale_ou = sans_ia
vrai_iter, vrai_ouvrir = P.psutil.process_iter, urllib.request.urlopen
appels = []


class _Proc:
    def __init__(self, nom):
        self.info = {"name": nom}


def faux_ollama(modeles):
    class _Rep(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def ouvrir(adresse, timeout=None):
        appels.append(adresse)
        return _Rep(json.dumps({"models": modeles}).encode("utf-8"))
    urllib.request.urlopen = ouvrir


P.psutil.process_iter = lambda *a, **k: [_Proc("chrome.exe")]
faux_ollama([{"name": "qwen2.5:14b", "size": 100, "size_vram": 0}])
verifie("7. Ollama fermé : rien n'est demandé, rien n'est dit", P._ia_locale_ou() == "" and not appels)
P.psutil.process_iter = lambda *a, **k: [_Proc("ollama.exe")]
verifie("7. modèle sur le processeur : Jarvis le dit", "pas sur la carte graphique" in P._ia_locale_ou() and "qwen2.5" in P._ia_locale_ou())
faux_ollama([{"name": "gemma3:4b", "size": 100, "size_vram": 100}])
verifie("7. modèle sur la carte graphique : Jarvis le dit", "entièrement sur la carte graphique" in P._ia_locale_ou())
faux_ollama([{"name": "qwen2.5:14b", "size": 100, "size_vram": 60}])
verifie("7. modèle à cheval : la part est dite", "60 %" in P._ia_locale_ou())
faux_ollama([])
verifie("7. aucun modèle chargé : rien n'est dit", P._ia_locale_ou() == "")


def en_panne(adresse, timeout=None):
    raise OSError("refusé")


urllib.request.urlopen = en_panne
verifie("7. Ollama ne répond pas : rien ne plante", P._ia_locale_ou() == "")
P.psutil.process_iter, urllib.request.urlopen = vrai_iter, vrai_ouvrir

print()
print("TOUT EST BON : 0 vérification(s) ratée(s)" if not rates else f"{len(rates)} raté(s) : " + " | ".join(rates))
sys.exit(1 if rates else 0)
