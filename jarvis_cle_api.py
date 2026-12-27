# -*- coding: utf-8 -*-
"""
JARVIS - clé API de la Console Claude, FACULTATIVE (1.77).

Pourquoi : le forfait Max donne un crédit API mensuel. Il ne sert que dans le mode « claude -p » que Jarvis utilise,
avec une clé de la Console. Sans clé, rien ne change : Jarvis utilise l'abonnement Claude comme avant.
Une clé API se facture à l'usage : le message de la fenêtre le dit clairement.

Où est la clé : depuis la 2.04, dans le coffre de Windows (Gestionnaire d'identification), sur ce PC seulement ;
avant, et encore si le coffre ne marche pas : dans cle_api.txt (dossier de Jarvis). Elle n'est jamais dite à voix haute, jamais
écrite dans le journal, jamais envoyée dans un rapport, et le fichier est exclu de GitHub (.gitignore).
Si la clé échoue (refusée, crédit épuisé, limite), jarvis_claude.py repasse tout seul sur l'abonnement pendant 30 minutes.

À la voix :
  « configure ma clé API », « ajoute ma clé API », « change ma clé API »   -> petite fenêtre pour la coller (testée avant d'être gardée)
  « retire ma clé API », « supprime ma clé API », « arrête d'utiliser ma clé API »   -> retrait (après un « oui »)
  « est-ce que ma clé API marche ? », « ai-je une clé API ? »   -> état + petit test
  « c'est quoi la clé API de Jarvis ? »   -> explication
"""

import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def _fichier_du_compte():
    """2.24 : cle_api.txt du compte Windows en cours. Chargé par son chemin complet : cette page tourne aussi avec « python -I »."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("jarvis_compte", os.path.join(DOSSIER, "jarvis_compte.py"))
    module = sys.modules.get("jarvis_compte")
    if module is None:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module.chemin("cle_api.txt")


FICHIER = _fichier_du_compte()
CLAUDE_EXE = os.path.expanduser(r"~\.local\bin\claude.exe")
ADRESSE_CONSOLE = "https://platform.claude.com/settings/keys"      # page officielle des clés (documentation Anthropic)
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ENTETE = ("# Clé API de la Console Claude (facultatif) : une seule ligne qui commence par sk-ant-\n"
          "# Ce fichier reste sur ce PC. Pour l'enlever, dites « retire ma clé API » à Jarvis.\n")
_MOTIF_CLE = re.compile(r"sk-ant-[A-Za-z0-9_\-]{30,}")
_ERREUR_CREDIT = re.compile(r"credit balance|billing|insufficient|payment", re.I)
_ERREUR_REFUS = re.compile(r"api[ _-]?key|authentication|permission_error|\b40[13]\b|invalid x-api", re.I)
_ERREUR_LIMITE = re.compile(r"rate[ _-]?limit|\b429\b|overloaded", re.I)


# --- le fichier ---------------------------------------------------------------------------------------------------

def cle_valide(texte):
    """Vrai si le texte a la forme d'une clé de la Console (sk-ant-..., sans espace)."""
    return bool(_MOTIF_CLE.fullmatch((texte or "").strip()))


# --- le coffre de Windows (2.04) --------------------------------------------------------------------------------
# La clé n'est plus gardée en clair dans cle_api.txt : elle est rangée dans le Gestionnaire d'identification de Windows
# (jarvis_coffre), lisible seulement par le compte Windows de l'utilisateur. Une clé trouvée dans le fichier (ancienne
# version, ou collée à la main) est rangée au coffre, relue pour vérifier, puis effacée du fichier. Si le coffre ne
# marche pas sur ce PC, rien ne change : la clé reste dans le fichier, comme avant.
CIBLE_COFFRE = "Jarvis-Cle-API-" + hashlib.sha1(os.path.normcase(DOSSIER).encode("utf-8")).hexdigest()[:8]
NOTE_COFFRE = ("# La clé est rangée dans le Gestionnaire d'identification de Windows (plus sûr que ce fichier).\n"
               "# Une clé collée ici sera rangée au même endroit, puis effacée de ce fichier.\n")
_FICHIER_D_ORIGINE = FICHIER
_coffre_force = None          # essais : True ou False pour imposer ; None = décision normale


def _coffre_actif():
    if _coffre_force is not None:
        return bool(_coffre_force)
    if os.name != "nt" or FICHIER != _FICHIER_D_ORIGINE:
        return False
    return not any(os.environ.get(nom) for nom in ("JARVIS_SANS_COFFRE", "JARVIS_DONNEES_ESSAI", "JARVIS_SANS_VOIX", "JARVIS_STYLE_ESSAI", "JARVIS_JOURNAL_ESSAI"))


def _coffre():
    import jarvis_coffre
    return jarvis_coffre


def _lire_coffre():
    try:
        cle = (_coffre().lire(CIBLE_COFFRE) or "").strip()
        return cle if cle_valide(cle) else ""
    except Exception:
        return ""


def _ranger_au_coffre(cle):
    """Vrai si Windows a accepté la clé ET qu'elle se relit à l'identique."""
    try:
        coffre = _coffre()
        return bool(coffre.ranger(CIBLE_COFFRE, "cle-api", cle)) and (coffre.lire(CIBLE_COFFRE) or "").strip() == cle
    except Exception:
        return False


def _vider_fichier(chemin):
    with open(chemin, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(ENTETE + NOTE_COFFRE)


def _lire_fichier(chemin=None):
    """La clé écrite dans cle_api.txt, ou "" (fichier absent, vide ou sans clé)."""
    chemin = chemin or FICHIER
    try:
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8-sig") as f:
                for ligne in f:
                    ligne = ligne.strip()
                    if cle_valide(ligne):
                        return ligne
    except Exception:
        pass
    return ""


def lire():
    """La clé enregistrée, ou "". Une clé encore dans le fichier passe au coffre (puis est effacée du fichier)."""
    cle = _lire_fichier()
    if not _coffre_actif():
        return cle
    if cle:
        if _ranger_au_coffre(cle):
            try:
                _vider_fichier(FICHIER)
                print("Clé API : rangée dans le coffre de Windows et effacée de cle_api.txt.")
            except Exception as erreur_incident:
                __import__("jarvis_incidents").noter('effacement raté', 'cle_api.txt', erreur_incident,
                                                    "La clé API est rangée dans le coffre de Windows, mais elle n'a pas pu être effacée du fichier cle_api.txt : elle y est encore en clair.")
        return cle
    return _lire_coffre()


def _reserver_au_compte(chemin):
    """Seul le compte Windows de l'utilisateur lit le fichier (sans effet grave si ça échoue)."""
    try:
        nom = os.environ.get("USERNAME")
        if nom:
            subprocess.run(["icacls", chemin, "/inheritance:r", "/grant:r", f"{nom}:F"], capture_output=True,
                           timeout=15, creationflags=_SANS_FENETRE)
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('protection ratée', 'cle_api.txt', erreur_incident,
                                            "Le fichier de la clé API n'a pas pu être réservé à ton compte Windows.")


AVERTISSEMENT_FICHIER = ("Attention : le coffre de Windows n'a pas accepté la clé sur ce PC. Elle est donc gardée dans "
                         "le fichier cle_api.txt du dossier de Jarvis, lisible seulement par votre compte Windows, mais pas "
                         "chiffrée. Si quelqu'un d'autre utilise ce compte, dites « retire ma clé API ».")


def en_clair():
    """08/12/2026 (sécurité S6) : vrai si la clé est gardée dans cle_api.txt parce que le coffre de Windows ne marche
    pas (et non au coffre, comme prévu depuis la 2.04)."""
    return bool(_lire_fichier()) and (FICHIER == _FICHIER_D_ORIGINE and os.name == "nt")


def enregistrer(cle, dossier_fichier=None):
    """Écrit la clé (écriture complète puis remplacement : jamais un fichier à moitié écrit). Lève ValueError si la
    forme est mauvaise. Renvoie « coffre » (rangée dans le coffre de Windows) ou « fichier » (gardée dans cle_api.txt,
    08/12/2026 : l'utilisateur en est alors prévenu)."""
    cle = (cle or "").strip()
    if not cle_valide(cle):
        raise ValueError("forme de clé invalide")
    chemin = dossier_fichier or FICHIER
    if not dossier_fichier and _coffre_actif() and _ranger_au_coffre(cle):      # 2.04 : au coffre, pas dans le fichier
        _vider_fichier(chemin)
        _reserver_au_compte(chemin)
        return "coffre"
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(ENTETE + cle + "\n")
    os.replace(tmp, chemin)
    _reserver_au_compte(chemin)
    if not dossier_fichier and _coffre_actif():
        print("Clé API : le coffre de Windows a refusé la clé, elle reste dans cle_api.txt (l'utilisateur est prévenu).")
    return "fichier"


def retirer(dossier_fichier=None):
    """Enlève la clé (le fichier garde seulement son explication). Renvoie True s'il y avait une clé."""
    chemin = dossier_fichier or FICHIER
    avait = False
    try:
        if os.path.exists(chemin):
            with open(chemin, encoding="utf-8-sig") as f:
                avait = any(cle_valide(ligne.strip()) for ligne in f)
            with open(chemin, "w", encoding="utf-8", newline="\r\n") as f:
                f.write(ENTETE)
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('effacement raté', 'cle_api.txt', erreur_incident,
                                            "La clé API n'a pas pu être retirée du fichier cle_api.txt.")
    if not dossier_fichier and _coffre_actif():          # 2.04 : la clé du coffre s'en va aussi
        try:
            if _lire_coffre():
                avait = bool(_coffre().retirer(CIBLE_COFFRE)) or avait
        except Exception as erreur_incident:
            __import__("jarvis_incidents").noter('effacement raté', 'coffre de Windows', erreur_incident,
                                                "La clé API n'a pas pu être retirée du coffre de Windows.")
    return avait


def appliquer():
    """Jarvis (ce processus) tient compte du changement tout de suite : la conversation en cours est relancée avec la
    nouvelle situation (clé ou abonnement) et la mise de côté de 30 minutes est levée."""
    m = sys.modules.get("jarvis_claude")
    if m is None:
        return
    try:
        m._CLE_HS_JUSQUA = 0
        m.claude.arreter()
    except Exception:
        pass


# --- le test ------------------------------------------------------------------------------------------------------

def tester(cle, delai=60):
    """Un tout petit appel à Claude avec cette clé. Renvoie un mot : ok, refusee, credit, limite, absent, reseau."""
    if not os.path.exists(CLAUDE_EXE):
        return "absent"
    env = os.environ.copy()
    env["ANTHROPIC_API_KEY"] = cle
    try:
        r = subprocess.run([CLAUDE_EXE, "-p", "Reponds uniquement : ok", "--output-format", "json", "--model", "haiku",
                            "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "project,local",
                            "--tools", ""],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=delai,
                           env=env, cwd=DOSSIER, creationflags=_SANS_FENETRE)
    except subprocess.TimeoutExpired:
        return "reseau"
    except Exception:
        return "reseau"
    texte = ((r.stdout or "") + (r.stderr or "")).replace(cle, "***")
    try:
        d = json.loads(r.stdout or "")
        if not d.get("is_error") and str(d.get("result") or "").strip():
            return "ok"
    except Exception:
        pass
    if _ERREUR_CREDIT.search(texte):
        return "credit"
    if _ERREUR_LIMITE.search(texte):
        return "limite"
    if _ERREUR_REFUS.search(texte):
        return "refusee"
    return "reseau"


MESSAGES_TEST = {
    "ok": "Votre clé API est enregistrée et elle fonctionne. Jarvis l'utilise maintenant, et reviendra tout seul sur votre "
          "abonnement si elle échoue.",
    "refusee": "Claude refuse cette clé : elle est fausse, désactivée ou mal copiée. Je ne l'ai pas gardée.",
    "credit": "Cette clé n'a plus de crédit. Je ne l'ai pas gardée : Jarvis reste sur votre abonnement.",
    "limite": "Cette clé a atteint sa limite pour le moment. Je ne l'ai pas gardée, réessayez plus tard.",
    "absent": "Claude n'est pas installé sur ce PC, je ne peux pas tester la clé.",
    "reseau": "Je n'ai pas pu tester la clé (pas de réseau ou Claude ne répond pas). Je ne l'ai pas gardée, réessayez.",
}


# --- la commande vocale -------------------------------------------------------------------------------------------

def _n(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()


# Rapport du 29/11/2026 : Whisper a écrit « clé à pays », « clé abbaye », « clé a b i » pour « clé API »
_API = (r"(?:a\s*p\s*i|a\s*b\s*i|appi|apy|a\s*pie?|a\s*pays|a\s*pais|abbaye|abbe|a\s*pee|happy|hapi|"
        r"a\s*p\s*y|a\s*p\s*e)")
_CLE = r"(?:cles?|clefs?)\s+(?:d\s+)?(?:" + _API + r"|anthropic)|api\s+key"
_MA = re.compile(r"\b(?:ma|mon|ta|une|la|cette|nouvelle)\s+(?:nouvelle\s+)?(?:" + _CLE + r")\b")
_AUTRE = re.compile(r"\b(openai|chatgpt|google|gemini|github|stripe|mistral|aws|azure|deepseek|groq|discord|twitch|"
                    r"youtube|spotify|meteo|maps|openrouter)\b")
_RETRAIT = re.compile(r"\b(retir\w*|supprim\w*|enlev\w*|efface\w*|desactiv\w*|vire|virer|arret\w*|stoppe\w*|"
                      r"ne\s+plus\s+utiliser|n\s+utilise\s+plus|oublie)\b")
_ETAT = re.compile(r"\b(marche|marchent|fonctionn\w*|valide|bonne|active|actif|etat|verifi\w*|teste\w*|test|credit|"
                   r"solde|ai\s+je|j\s+ai|as\s+tu|est\s+ce\s+que|encore|toujours|utilises?\s+tu)\b")
_CREER = re.compile(r"\b(cree\w*|creer|genere\w*|fabrique\w*|fais|ecris|code|programme\w*|developpe\w*|securis\w*|"
                    r"protege\w*|cache\w*|stocke\w*)\b")
_DEV = re.compile(r"\b(projet|code|script|site|application|appli|programme|fichier env|variable|serveur|bot|api rest|"
                  r"python|node|github)\b")
_AJOUT = re.compile(r"\b(configur\w*|ajout\w*|mets|met|mettre|enregistr\w*|entr\w*|saisi\w*|install\w*|branch\w*|"
                    r"chang\w*|modifi\w*|renouvel\w*|remplac\w*|nouvelle)\b")
_EXPLIQUE = re.compile(r"\b(c\s+est\s+quoi|qu\s+est\s+ce|a\s+quoi\s+sert|explique\w*|pourquoi|comment|ca\s+sert)\b")

EXPLICATION = ("La clé API est facultative. Si tu as un forfait Claude Max, ton compte a un crédit API mensuel qui ne sert "
               "que dans ce mode : en collant ici une clé de la Console Claude, Jarvis utilise ce crédit. Sans clé, "
               "ou si elle échoue, Jarvis utilise ton abonnement comme d'habitude. Attention : une clé API se facture "
               "à l'usage, donc sans crédit tu paierais. Pour la mettre, dis « configure ma clé API ».")


def _ouvrir_fenetre(annoncer):
    """Lance la petite fenêtre (un autre processus : jamais de blocage de Jarvis) et annonce le résultat à la fin."""
    python = sys.executable.replace("\\", "/")
    if python.lower().endswith("/python.exe") and os.path.exists(python[:-len("python.exe")] + "pythonw.exe"):
        python = python[:-len("python.exe")] + "pythonw.exe"
    proc = subprocess.Popen([python, "-I", "-X", "utf8", os.path.abspath(__file__), "--saisie"], cwd=DOSSIER)

    def attendre():
        code = proc.wait()
        if code == 0:
            appliquer()
            if annoncer:
                try:
                    annoncer(MESSAGES_TEST["ok"])
                except Exception:
                    pass
    threading.Thread(target=attendre, daemon=True).start()


def _etat_vocal():
    cle = lire()
    if not cle:
        return ("Tu n'as pas de clé API enregistrée : Jarvis utilise ton abonnement Claude. "
                "Pour en mettre une, dis « configure ma clé API ».")
    m = sys.modules.get("jarvis_claude")
    reste = int(getattr(m, "_CLE_HS_JUSQUA", 0) - time.time()) if m else 0
    if reste > 0:
        return (f"Tu as une clé API, mais elle a échoué : je l'ai mise de côté et j'utilise ton abonnement. "
                f"Je la réessaie dans {max(1, reste // 60)} minutes.")
    resultat = tester(cle, delai=45)
    if resultat == "ok":
        if _coffre_actif() and en_clair():           # 08/12/2026 (S6) : le coffre de Windows ne marche pas ici
            return "Ta clé API est enregistrée et elle fonctionne : Jarvis l'utilise. " + AVERTISSEMENT_FICHIER
        return "Ta clé API est enregistrée et elle fonctionne : Jarvis l'utilise."
    if resultat == "reseau":
        return "Tu as une clé API enregistrée, mais je n'ai pas pu la tester pour l'instant."
    if resultat == "absent":
        return MESSAGES_TEST["absent"]
    return ("Tu as une clé API enregistrée, mais " + {"refusee": "Claude la refuse", "credit": "elle n'a plus de crédit",
            "limite": "elle a atteint sa limite"}[resultat] + " : Jarvis utilise ton abonnement. Dis « retire ma clé API » "
            "pour l'enlever ou « change ma clé API » pour en mettre une autre.")


def commande(t, demander_confirmation=None, annoncer=None):
    """Renvoie la réponse parlée, ou None si la phrase ne parle pas de la clé API DE JARVIS (une question de
    développeur sur les clés API en général, ou une autre société, part vers Claude comme avant)."""
    texte = _n(t)
    if not texte or _AUTRE.search(texte) or not re.search(_CLE, texte):
        return None
    jarvis = bool(re.search(r"\bjarvis\b", texte))
    if not jarvis and (_CREER.search(texte) or _DEV.search(texte)):
        return None
    perso = re.search(r"\b(?:ma|m\s+a|ta|mon)\s+(?:nouvelle\s+)?(?:" + _CLE + r")\b", texte)
    autre = re.search(r"\b(?:la|cette|une|nouvelle)\s+(?:nouvelle\s+)?(?:" + _CLE + r")\b", texte)
    j_ai = re.search(r"\b(?:j\s+ai|ai\s+je|as\s+tu|ai\s+t\s+on)\b", texte)
    if not (perso or (autre and (jarvis or _AJOUT.search(texte) or j_ai))):
        return None
    if jarvis and _EXPLIQUE.search(texte) and not _AJOUT.search(texte) and not _RETRAIT.search(texte):
        return EXPLICATION
    if _RETRAIT.search(texte):
        if not lire():
            return "Tu n'as pas de clé API enregistrée, il n'y a rien à retirer."

        def faire():
            retirer()
            appliquer()
            return "C'est fait : j'ai retiré ta clé API. Jarvis utilise de nouveau ton abonnement."
        if demander_confirmation:
            demander_confirmation(faire)
            return "Je retire ta clé API et Jarvis revient sur ton abonnement. Tu confirmes ? Dis oui."
        return faire()
    if _AJOUT.search(texte):
        _ouvrir_fenetre(annoncer)
        return ("J'ouvre une petite fenêtre. Colle ta clé dedans : je la teste, et je ne la garde que si elle marche. "
                "Je ne la dirai jamais à voix haute.")
    if _ETAT.search(texte) or j_ai:
        return _etat_vocal()
    return None


# --- la fenêtre ---------------------------------------------------------------------------------------------------

def _fenetre():
    """Petite fenêtre pour coller la clé. Code de sortie : 0 = clé gardée et testée ; 1 = rien changé."""
    import tkinter as tk
    import webbrowser
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)         # net sur les écrans à échelle 125 / 150 %
    except Exception:
        pass
    racine = tk.Tk()
    racine.title("Jarvis - clé API (facultatif)")
    import jarvis_theme_fenetre
    theme = jarvis_theme_fenetre.appliquer(racine)
    jarvis_theme_fenetre.bandeau(racine, theme, "J A R V I S    /    CLAUDE")
    echelle = max(1.0, racine.winfo_fpixels("1i") / 96)
    largeur = min(int(560 * echelle), racine.winfo_screenwidth() - 40)
    racine.geometry(f"{largeur}x{min(int(480 * echelle), racine.winfo_screenheight() - 80)}+"
                    f"{max(0, (racine.winfo_screenwidth() - largeur) // 2)}+{max(0, int(40 * echelle))}")
    racine.minsize(min(320, largeur), 260)
    racine.attributes("-topmost", True)
    cadre = tk.Frame(racine, padx=int(14 * echelle), pady=int(12 * echelle))
    cadre.pack(fill="both", expand=True)
    boutons = tk.Frame(cadre)
    boutons.pack(fill="x", side="bottom")
    tk.Label(cadre, text="Clé API de la Console Claude (facultatif)", font=("Segoe UI", 12, "bold"),
             anchor="w").pack(fill="x")
    explication = tk.Label(cadre, justify="left", anchor="w", wraplength=largeur - int(40 * echelle), text=(
        "Avec un forfait Claude Max, votre compte a un crédit API mensuel. En collant une clé ici, Jarvis l'utilise. "
        "Sans clé, ou si elle échoue, Jarvis garde votre abonnement.\n"
        "Attention : une clé API se facture à l'usage. Si vous n'avez pas de crédit, laissez ce champ vide."))
    explication.pack(fill="x", pady=(6, 8))
    tk.Button(cadre, text="Ouvrir la Console pour créer une clé",
              command=lambda: webbrowser.open(ADRESSE_CONSOLE)).pack(anchor="w")
    saisie = tk.StringVar()
    ligne = tk.Frame(cadre)
    ligne.pack(fill="x", pady=(10, 4))
    champ = tk.Entry(ligne, textvariable=saisie, show="•", font=("Consolas", 11))
    champ.pack(side="left", fill="x", expand=True, ipady=3)

    def coller():
        try:
            saisie.set(racine.clipboard_get().strip())
        except Exception:
            pass
    tk.Button(ligne, text="Coller", command=coller).pack(side="left", padx=(6, 0))
    afficher = tk.BooleanVar(value=False)
    tk.Checkbutton(cadre, text="Afficher la clé", variable=afficher,
                   command=lambda: champ.config(show="" if afficher.get() else "•")).pack(anchor="w")
    etat = tk.Label(cadre, text="", justify="left", anchor="w", wraplength=largeur - int(40 * echelle))
    etat.pack(fill="x", pady=(8, 4))
    resultat = {"code": 1}
    file = queue.Queue()

    def lancer():
        cle = saisie.get().strip()
        if not cle_valide(cle):
            etat.config(text="Cette clé n'a pas la bonne forme : elle commence par sk-ant- et ne contient pas "
                             "d'espace. Copiez-la en entier depuis la Console.", fg="#ff8797")
            return
        bouton.config(state="disabled")
        etat.config(text="Je teste la clé (quelques secondes)...", fg=theme["DISCRET"])

        def travail():
            file.put((cle, tester(cle)))
        threading.Thread(target=travail, daemon=True).start()
        racine.after(300, surveiller)

    def surveiller():
        try:
            cle, mot = file.get_nowait()
        except queue.Empty:
            racine.after(300, surveiller)
            return
        if mot == "ok":
            try:
                ou = enregistrer(cle)
            except Exception:
                etat.config(text="Je n'ai pas pu écrire le fichier de la clé.", fg="#ff8797")
                bouton.config(state="normal")
                return
            resultat["code"] = 0
            saisie.set("")
            if ou == "fichier" and _coffre_actif():     # 08/12/2026 (S6) : on le dit, et on laisse le temps de lire
                etat.config(text="Clé enregistrée : elle fonctionne. " + AVERTISSEMENT_FICHIER, fg="#ffc768")
                racine.after(12000, racine.destroy)
                return
            etat.config(text="Clé enregistrée : elle fonctionne. Jarvis l'utilise maintenant.", fg="#69edac")
            racine.after(1800, racine.destroy)
        else:
            etat.config(text=MESSAGES_TEST.get(mot, MESSAGES_TEST["reseau"]), fg="#ff8797")
            bouton.config(state="normal")

    bouton = tk.Button(boutons, text="Enregistrer et tester", command=lancer)
    bouton.pack(side="left")
    tk.Button(boutons, text="Annuler", command=racine.destroy).pack(side="right")
    racine.bind("<Return>", lambda e: lancer())
    racine.bind("<Escape>", lambda e: racine.destroy())
    champ.focus_set()
    racine.mainloop()
    return resultat["code"]


if __name__ == "__main__":
    if "--saisie" in sys.argv:
        sys.exit(_fenetre())
    print(__doc__)
