# -*- coding: utf-8 -*-
"""Jarvis 1.86 : le guide « une IA sur ton PC » (IA locale, avec Ollama), une fenêtre par étape.

Demandé par TonyNio le 01/12/2026 : tout expliquer de A à Z, sans faire peur et sans rien cacher.
  1. ce qu'est une IA locale ;
  2. ce qu'il faut savoir avant : les avantages, ce qu'elle prend au PC (mémoire, processeur, carte graphique : un jeu
     vidéo peut ramer pendant qu'elle répond) et ce que Jarvis perd sans Internet (actualités, recherches…) ;
  3. l'accord ;
  4. l'analyse du PC (processeur, mémoire, carte graphique, place libre) ;
  5. le choix de l'IA : plusieurs propositions, de la plus capable à la plus légère, chacune avec ce qu'elle change pour
     Jarvis et pour le PC ; celles qui sont trop lourdes pour ce PC sont montrées, mais pas choisissables ;
  6. l'installation d'Ollama (programme gratuit d'ollama.com : on clique sur « Install ») ;
  7. le téléchargement de l'IA, avec le temps restant ;
  8. le lien avec Jarvis et une question d'essai ;
  9. c'est prêt : comment s'en servir, et comment l'enlever.
Rien de ce que l'on demande à une IA locale ne sort du PC. Les fonctions d'installation viennent de jarvis_ia_locale."""
import os
import re
import sys
import threading
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
TITRE_FENETRE = "Jarvis - une IA sur votre PC"
PAGES = ("accueil", "savoir", "accord", "pc", "choix", "installer", "modele", "relier", "fin")
NB_ETAPES = 8
# Le tuto vidéo pas à pas de ce guide (chaîne YouTube du créateur, publié le 04/12/2026).
VIDEO_TUTO = "https://youtu.be/IaNQV7UTMT8"
# Les IA proposées, dans l'ordre des comparatifs récents (de la plus capable à la plus légère). Les noms et les tailles
# de téléchargement ont été lus sur ollama.com/library le 01/12/2026 (version par défaut de chaque modèle).
# « memoire » : mémoire du PC conseillée ; « vram » : mémoire de carte graphique dédiée qui la fait tourner vite.
# Tous les utilisateurs n'installent pas la même IA : le guide propose aussi celles déjà présentes sur le PC
# (Ollama, LM Studio, Jan, GPT4All…) et n'importe quel autre modèle d'Ollama, par son nom.
CATALOGUE = (
    {"id": "qwen3.5:9b", "nom": "Qwen 3.5 (9B) d'Alibaba", "taille": 6.6, "memoire": 16, "vram": 8,
     "qualite": "La meilleure à tout faire de sa taille selon les comparatifs récents : explications, résumés, textes.",
     "jarvis": "Jarvis répond bien aux questions de tous les jours comme aux questions plus difficiles.",
     "pc": "Environ 7 à 8 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "gemma4:12b", "nom": "Gemma 4 (12B) de Google", "taille": 8.0, "memoire": 24, "vram": 12,
     "qualite": "Très bonne en français ; elle sait aussi lire des images.",
     "jarvis": "Jarvis répond mieux aux questions difficiles (expliquer, résumer, écrire un texte).",
     "pc": "Plus lourde : environ 9 à 12 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "gpt-oss:20b", "nom": "gpt-oss (20B) d'OpenAI", "taille": 14.0, "memoire": 32, "vram": 16,
     "qualite": "Elle réfléchit avant de répondre : réponses plus justes pour les questions de logique, mais plus lentes.",
     "jarvis": "Jarvis répond mieux aux questions qui demandent du raisonnement.",
     "pc": "Pour un PC haut de gamme : environ 16 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "ministral-3:14b", "nom": "Ministral 3 (14B) de Mistral AI (France)", "taille": 9.1, "memoire": 24, "vram": 12,
     "qualite": "Faite par une entreprise française, bonne en français, solide pour suivre des consignes.",
     "jarvis": "Jarvis répond bien aux demandes précises (rédiger, reformuler, organiser).",
     "pc": "Environ 9 à 12 Go de mémoire occupés pendant qu'elle répond ; plus lente que les modèles plus petits."},
    {"id": "gemma3:12b", "nom": "Gemma 3 (12B) de Google", "taille": 8.2, "memoire": 24, "vram": 10,
     "qualite": "Des réponses riches en français, un peu plus ancienne que Gemma 4.",
     "jarvis": "Jarvis répond bien aux questions difficiles.",
     "pc": "Environ 9 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "ministral-3:8b", "nom": "Ministral 3 (8B) de Mistral AI (France)", "taille": 6.0, "memoire": 16, "vram": 8,
     "qualite": "La version moyenne de Ministral : bon français, plus rapide que la grande.",
     "jarvis": "Jarvis répond bien à la plupart des questions.",
     "pc": "Environ 6 à 8 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "gemma3:4b", "nom": "Gemma 3 (4B) de Google", "taille": 3.4, "memoire": 11.5, "vram": 6,
     "qualite": "Le bon équilibre pour un PC ordinaire : de bonnes réponses en français, assez rapides.",
     "jarvis": "Jarvis sait répondre aux questions simples : une recette, une explication, un petit texte.",
     "pc": "Environ 4 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "phi4-mini", "nom": "Phi-4 mini (3,8B) de Microsoft", "taille": 2.5, "memoire": 8, "vram": 6,
     "qualite": "Petite mais douée pour le raisonnement ; ses connaissances générales sont plus limitées.",
     "jarvis": "Jarvis répond aux questions courantes et aux petits problèmes de logique.",
     "pc": "Environ 3 à 5 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "llama3.2:3b", "nom": "Llama 3.2 (3B) de Meta", "taille": 2.0, "memoire": 8, "vram": 4,
     "qualite": "Légère et très répandue, mais plus ancienne et moins bonne que les petits modèles récents.",
     "jarvis": "Jarvis répond aux questions courantes, sans entrer dans les détails.",
     "pc": "Environ 2 à 4 Go de mémoire occupés pendant qu'elle répond."},
    {"id": "gemma3:1b", "nom": "Gemma 3 (1B) de Google", "taille": 0.8, "memoire": 7.5, "vram": 2,
     "qualite": "La plus légère et la plus rapide, mais ses réponses sont simples et elle se trompe plus souvent.",
     "jarvis": "Jarvis répond aux questions courantes, en quelques mots.",
     "pc": "Environ 1 à 2 Go de mémoire occupés pendant qu'elle répond : le PC reste fluide."},
)
# Les autres programmes d'IA locale que Jarvis sait reconnaître (ils parlent tous la même langue qu'Ollama, « OpenAI »)
SERVEURS_LOCAUX = (("Ollama", "http://localhost:11434/v1"), ("LM Studio", "http://localhost:1234/v1"),
                   ("Jan", "http://localhost:1337/v1"), ("GPT4All", "http://localhost:4891/v1"),
                   ("LocalAI ou llama.cpp", "http://localhost:8080/v1"))


TEXTES = {
    "accueil": ("Une IA sur votre PC",
                "Une IA locale est une intelligence artificielle qui tourne directement sur votre ordinateur, au lieu de "
                "tourner chez une entreprise sur Internet (comme Gemini chez Google ou Claude chez Anthropic).\n\n"
                "Branchée à Jarvis, elle répond à vos questions quand Jarvis ne sait pas le faire tout seul : une "
                "recette, une explication, un petit texte à écrire.\n\n"
                "Ce guide vous explique tout, étape par étape : ce qu'il faut savoir avant, ce que votre PC permet, quelle "
                "IA choisir, puis l'installation et le lien avec Jarvis. Rien n'est installé tant que vous n'avez pas dit oui."),
    "savoir": ("Étape 1 sur 8 : ce qu'il faut savoir avant",
               "LES AVANTAGES\n"
               "• Elle marche sans Internet.\n"
               "• Elle est gratuite, sans limite de questions par jour.\n"
               "• Rien de ce que tu lui demandes ne sort de ton PC.\n\n"
               "CE QU'ELLE PREND À TON PC\n"
               "• Pendant qu'elle répond, elle utilise beaucoup la mémoire, le processeur et, s'il y en a une, la carte "
               "graphique. Elle reste aussi chargée en mémoire quelques minutes après une réponse.\n"
               "• Si tu joues à un jeu vidéo ou utilises un logiciel lourd (montage vidéo, dessin 3D…) en même temps, "
               "il peut ralentir pendant qu'elle répond. Quand elle ne répond pas, elle ne gêne pas.\n"
               "• Elle prend de la place sur le disque : de 1 à 14 Go selon l'IA choisie, plus le programme Ollama.\n\n"
               "CE QUE JARVIS NE PEUT PAS FAIRE AVEC ELLE SEULE\n"
               "• Elle ne va pas sur Internet : pas d'actualités, pas de recherche sur le Web, pas de recherche "
               "approfondie, pas de prix ni de météo par elle-même.\n"
               "• Ses connaissances s'arrêtent à la date où elle a été créée : elle ne connaît pas les événements récents.\n"
               "• Elle répond par du texte : elle ne peut pas agir sur ton PC (ouvrir, chercher dans tes fichiers) comme Claude.\n"
               "• Les commandes habituelles de Jarvis (heure, minuteurs, musique, applications, météo…) continuent de "
               "marcher comme avant : elles ne dépendent pas d'elle.\n\n"
               "Tu peux très bien garder Gemini ou Claude en plus : Jarvis passera par eux pour ce qui demande Internet."),
    "accord": ("Étape 2 sur 8 : votre accord",
               "Pour installer une IA sur votre PC, Jarvis va :\n"
               "• télécharger Ollama, le programme gratuit qui fait tourner l'IA, depuis son site officiel (ollama.com) ;\n"
               "• ouvrir sa fenêtre d'installation, où vous cliquerez sur « Install » ;\n"
               "• télécharger l'IA que vous aurez choisie, puis la relier à Jarvis.\n\n"
               "Vos questions restent sur votre PC : rien n'est envoyé à une entreprise. Vous pourrez tout enlever plus tard, "
               "comme n'importe quel programme (Paramètres de Windows > Applications > Ollama)."),
    "pc": ("Étape 3 sur 8 : ce que votre PC permet", ""),
    "choix": ("Étape 4 sur 8 : choisissez votre IA", ""),
    "installer": ("Étape 5 sur 8 : installation d'Ollama", ""),
    "modele": ("Étape 6 sur 8 : téléchargement de l'IA", ""),
    "relier": ("Étape 7 sur 8 : le lien avec Jarvis", ""),
    "fin": ("Étape 8 sur 8 : c'est prêt !", ""),
}


def _gpu(m):
    """(carte graphique dédiée ?, sa mémoire en Go)."""
    meilleure = 0.0
    dediee = False
    for c in (m.get("cartes_graphiques") or []):
        nom = str(c.get("nom", ""))
        if re.search(r"nvidia|geforce|rtx|gtx|radeon rx|\barc a\d", nom, re.I):
            dediee = True
            try:
                meilleure = max(meilleure, float(c.get("memoire_go") or 0))
            except (TypeError, ValueError):
                pass
    return dediee, meilleure


def deja_sur_le_pc(delai=1.5):
    """Ce qui tourne déjà sur ce PC : les modèles d'Ollama, et les autres programmes d'IA locale ouverts (LM Studio,
    Jan, GPT4All…). Renvoie [{"id": "existant:<adresse>|<modèle>", "nom", "programme", "adresse", "modele", "taille"}]."""
    import json
    import urllib.request
    trouves = []
    try:                                        # Ollama : sa liste de modèles téléchargés
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=delai) as r:
            for x in json.loads(r.read().decode("utf-8")).get("models", []):
                nom = str(x.get("name") or x.get("model") or "")
                if nom and "embed" not in nom:
                    trouves.append({"programme": "Ollama", "adresse": "http://localhost:11434/v1", "modele": nom,
                                    "taille": round((x.get("size") or 0) / 2 ** 30, 1)})
    except Exception:
        pass
    for programme, adresse in SERVEURS_LOCAUX[1:]:   # les autres : la liste « /v1/models » d'un serveur ouvert
        try:
            with urllib.request.urlopen(adresse + "/models", timeout=delai) as r:
                for x in (json.loads(r.read().decode("utf-8")).get("data") or [])[:6]:
                    nom = str(x.get("id") or "")
                    if nom and "embed" not in nom.lower():
                        trouves.append({"programme": programme, "adresse": adresse, "modele": nom, "taille": 0})
        except Exception:
            continue
    for t in trouves:
        t["id"] = "existant:" + t["adresse"] + "|" + t["modele"]
        t["nom"] = f"{t['modele']} (déjà dans {t['programme']})"
    return trouves


def analyser(m=None, libre_go=None, build=None, existants=None):
    """Tout ce qu'il faut pour les écrans « ton PC » et « choisis ton IA », sans fenêtre (essayé sans écran).
    Renvoie {"possible", "raisons", "avertissements", "materiel": [lignes], "propositions": [...], "conseil": id,
             "existants": [...]}."""
    import jarvis_ia_locale as L
    m = m if m is not None else L._materiel()
    v = L.verifier_pc(m, libre_go, build)
    existants = existants if existants is not None else deja_sur_le_pc()
    memoire = float(m.get("memoire_go") or 0)
    dediee, vram = _gpu(m)
    processeur = str(m.get("processeur") or "processeur inconnu")
    cartes = ", ".join(str(c.get("nom")) for c in (m.get("cartes_graphiques") or []) if c.get("nom")) or "inconnue"
    lignes = [f"Processeur : {processeur}",
              f"Mémoire : {memoire:.0f} Go".replace(".", ",") if memoire else "Mémoire : inconnue",
              f"Carte graphique : {cartes}" + (f" (dédiée, {vram:.0f} Go)" if dediee and vram else
                                                " (dédiée)" if dediee else " (intégrée au processeur)"),
              f"Place libre sur le disque : {v['libre_go']:.0f} Go"]
    # puissance : les raisons qui ne sont PAS la place sur le disque (la place se libère, la puissance non)
    puissance = [r for r in v["raisons"] if "place libre" not in r]
    econome = bool(re.search(r"\d{3,5}[uy]\b", processeur, re.I))
    deja_ollama = L.deja_installe() or any(e["programme"] == "Ollama" for e in existants)
    propositions = []
    for p in CATALOGUE:
        besoin_disque = (0 if deja_ollama else L.ESPACE_OLLAMA_GO) + p["taille"] + L.MARGE_GO
        rapide = dediee and vram >= p["vram"]
        # assez de mémoire (ou une carte graphique qui la porte) ; jamais un modèle plus gros que 60 % de la mémoire
        assez = not puissance and (rapide or not memoire or (memoire >= p["memoire"] and p["taille"] <= 0.6 * memoire))
        # processeur de portable économe sans carte graphique : les grosses IA y seraient beaucoup trop lentes
        if econome and not rapide and p["taille"] > 4:
            assez = False
        vitesse = ("rapide" if rapide else "correcte" if (not econome and memoire >= p["memoire"] + 4) else "lente")
        place_ok = v["libre_go"] >= besoin_disque
        deja = any(e["programme"] == "Ollama" and e["modele"].split(":")[0] == p["id"].split(":")[0]
                   and (e["modele"] == p["id"] or e["modele"].endswith(":latest") and ":" not in p["id"]) for e in existants)
        propositions.append(dict(p, possible=assez and (place_ok or deja), assez=assez, place_ok=place_ok or deja,
                                 vitesse=vitesse, besoin_disque=round(besoin_disque), deja=deja))
    possibles = [p for p in propositions if p["possible"]]
    conseil = None
    if not puissance and possibles:
        # la meilleure qui ne sera pas lente ; sinon la plus légère (ce PC ira mieux avec une petite)
        conseil = next((p["id"] for p in possibles if p["vitesse"] != "lente"), possibles[-1]["id"])
    return {"possible": not puissance, "raisons": puissance, "place": [r for r in v["raisons"] if "place libre" in r],
            "avertissements": v["avertissements"], "materiel": lignes, "propositions": propositions, "conseil": conseil,
            "libre_go": v["libre_go"], "existants": existants}


def texte_pc(a):
    corps = "J'ai regardé votre ordinateur :\n• " + "\n• ".join(a["materiel"]) + "\n\n"
    if not a["possible"]:
        return corps + ("Ton PC n'est pas assez puissant pour faire tourner une IA locale :\n• " + "\n• ".join(a["raisons"])
                        + "\n\nCe n'est pas grave : Jarvis continue de marcher comme avant, avec Gemini (gratuit) ou "
                          "Claude, qui tournent sur Internet.")
    corps += "Bonne nouvelle : votre PC peut faire tourner une IA locale."
    if a["place"]:
        corps += "\n\n⚠ " + " ".join(a["place"])
    if a["avertissements"]:
        corps += "\n\n" + "\n".join("⚠ " + x for x in a["avertissements"])
    return corps + "\n\nÀ l'étape suivante, je te propose les IA qui conviennent à ton PC, de la plus capable à la plus légère."


def texte_proposition(p, conseil):
    if not p["assez"]:
        etat = "Trop lourde pour votre PC."
    elif not p["place_ok"]:
        etat = f"Pas assez de place : il faut environ {p['besoin_disque']} Go libres."
    else:
        etat = {"rapide": "Sur votre PC : réponses rapides.", "correcte": "Sur votre PC : réponses en quelques secondes.",
                "lente": "Sur votre PC : ça marche, mais les réponses seront lentes."}[p["vitesse"]]
    if p.get("deja"):
        etat += " Déjà téléchargée sur votre PC."
    return (("★ Conseillée pour ton PC. " if p["id"] == conseil else "") + etat + "\n"
            + p["qualite"] + " " + p["jarvis"] + "\n" + p["pc"]
            + f"\nTéléchargement : {p['taille']:.1f} Go.".replace(".", ",", 1))


class Guide:
    """La marche du guide, sans fenêtre (pour l'essayer sans écran)."""

    def __init__(self, analyse=None):
        self.i = 0
        self.analyse = analyse
        self.choix = None
        self.accord = False
        self.occupe = False
        self.message = ""
        self.fini = False
        self.autre_modele = ""
        self.nom_choisi = ""

    @property
    def page(self):
        return PAGES[self.i]

    def analyser(self):
        if self.analyse is None:
            self.analyse = analyser()
        if not self.choix:
            ex = self.analyse.get("existants") or []
            self.choix = ex[0]["id"] if ex else self.analyse.get("conseil")
        return self.analyse

    def peut_avancer(self):
        if self.occupe:
            return False
        if self.page == "pc":
            return bool(self.analyse and self.analyse["possible"])
        if self.page == "choix":
            a = self.analyse or {}
            if str(self.choix or "").startswith("existant:"):
                return any(e["id"] == self.choix for e in a.get("existants", []))
            if self.choix == "programme":
                return False                    # la fenêtre vérifie l'adresse et le modèle, puis relie directement
            if self.choix == "autre":
                return bool(re.fullmatch(r"[a-z0-9][a-z0-9._\-]*(?::[a-z0-9._\-]+)?", self.autre_modele.strip().lower()))
            return any(p["id"] == self.choix and p["possible"] for p in a.get("propositions", []))
        return self.page in ("accueil", "savoir", "accord")

    def suivant(self):
        if not self.peut_avancer():
            return False
        if self.page == "accord":
            self.accord = True
        self.i += 1
        self.message = ""
        if self.page == "pc":
            self.analyser()
        return True

    def retour(self):
        if self.occupe or self.i == 0 or self.page in ("installer", "modele", "relier", "fin"):
            return False
        self.i -= 1
        return True

    def aller(self, page):
        self.i = PAGES.index(page)


def relier(adresse, modele, programme="Ollama"):
    """Relie à Jarvis une IA du PC (n'importe quel modèle, Ollama ou un autre programme). Renvoie l'id du compte."""
    import jarvis_assistants as A
    adresse = adresse.rstrip("/")
    etiquette = "" if programme == "Ollama" else programme
    for c in A.charger()["comptes"]:
        # le même programme déjà branché, y compris avec l'ancien réglage (« Autre service » avec cette adresse)
        if (c.get("fournisseur") == "ollama" or A.sur_ce_pc(c)) and str(c.get("adresse") or "").rstrip("/") == adresse:
            A.modifier_compte(c["id"], modele=modele, actif=True, pause_jusqua=0, derniere_erreur="",
                              etiquette=etiquette or c.get("etiquette", ""))
            return c["id"]
    ok, message, cid = A.ajouter_compte("ollama", "", modele=modele, adresse=adresse, etiquette=etiquette)
    if not ok:
        raise RuntimeError(message)
    return cid


def essayer(cid, delai_total=240):
    """Une question d'essai à CE compte, en laissant le temps au modèle de se charger. Renvoie (réponse, secondes)."""
    import jarvis_assistants as A
    t0 = time.time()
    derniere = ""
    while time.time() - t0 < delai_total:
        try:
            ok, msg = A.tester(cid)
        except Exception as erreur:
            ok, msg = False, str(erreur)
        if ok:
            return msg, time.time() - t0
        derniere = msg
        if re.search(r"cl[ée]|introuvable|n'existe|not found|404", str(msg), re.I):
            break
        time.sleep(5)
    raise RuntimeError(derniere or "pas de réponse à l'essai")


def fenetre(boucle=True, analyse=None, demo=False):
    import queue
    import tkinter as tk
    import webbrowser
    from tkinter import ttk
    import jarvis_ia_locale as L
    f = tk.Tk()
    import jarvis_theme_fenetre
    T = jarvis_theme_fenetre.appliquer(f)
    jarvis_theme_fenetre.bandeau(f, T, "J A R V I S    /    IA LOCALE")
    try:
        style = ttk.Style(f)
        style.theme_use("clam")
        style.configure("Horizontal.TProgressbar", troughcolor=T["CREUX"], background=T["ACCENT"],
                        bordercolor=T["BORD"], lightcolor=T["ACCENT"], darkcolor=T["ACCENT"])
    except Exception:
        pass
    f.title(TITRE_FENETRE)
    larg, haut = jarvis_theme_fenetre.taille(f, 760, 680, 90)
    f.geometry(f"{larg}x{haut}+{max(0, (f.winfo_screenwidth() - larg) // 2)}+{max(0, (f.winfo_screenheight() - haut) // 3)}")
    f.minsize(460, 420)
    g = Guide(analyse)
    police = ("Segoe UI", 11)
    titre = tk.Label(f, font=("Segoe UI", 14, "bold"), anchor="w", justify="left")
    titre.pack(fill="x", padx=16, pady=(14, 6))
    barre_bas = tk.Frame(f)
    barre_bas.pack(fill="x", padx=16, pady=12, side="bottom")
    cadre = tk.Frame(f)
    cadre.pack(fill="both", expand=True, padx=(16, 4))
    toile = tk.Canvas(cadre, highlightthickness=0, bg=T["FOND"])
    from jarvis_fenetre_adaptee import ascenseur
    asc = ascenseur(cadre, T, toile.yview)
    corps = tk.Frame(toile)
    corps.bind("<Configure>", lambda e: toile.configure(scrollregion=toile.bbox("all")))
    fen_id = toile.create_window((0, 0), window=corps, anchor="nw")
    toile.configure(yscrollcommand=asc.set)
    toile.pack(side="left", fill="both", expand=True)
    asc.pack(side="right", fill="y")
    toile.bind("<Configure>", lambda e: toile.itemconfigure(fen_id, width=e.width))
    f.bind_all("<MouseWheel>", lambda e: toile.yview_scroll(int(-e.delta / 120), "units"))
    barre = ttk.Progressbar(f, maximum=1000)
    detail = tk.Label(f, font=("Segoe UI", 10), anchor="w", fg=T["DISCRET"])
    a_faire = queue.Queue()
    etat = {"annule": False, "erreur": False, "chercher": False}
    choix_var = tk.StringVar(value="")
    var_autre = tk.StringVar(value="")
    var_adresse = tk.StringVar(value="http://localhost:1234/v1")
    var_modele_prog = tk.StringVar(value="")

    def larg_texte():
        return max(320, toile.winfo_width() - 30)

    def bouton(parent, nom, action, principal=False, etat_b="normal"):
        return tk.Button(parent, text=nom, font=police, command=action, padx=12, relief="flat", cursor="hand2", state=etat_b,
                         bg=T["ACCENT"] if principal else T["PANNEAU2"], fg=T["ENCRE"] if principal else T["TEXTE"],
                         activebackground=T["SURVOL"], activeforeground=T["TEXTE"], disabledforeground=T["DISCRET"])

    def paragraphe(texte, couleur=None, gras=False, haut=0, parent=None):
        tk.Label(parent or corps, text=texte, font=("Segoe UI Semibold", 11) if gras else police, fg=couleur or T["TEXTE"],
                 bg=(T["PANNEAU2"] if parent is not None else T["FOND"]),
                 anchor="w", justify="left", wraplength=larg_texte() - (40 if parent is not None else 0)
                 ).pack(fill="x", pady=(haut, 0), padx=(10 if parent is not None else 0))

    def conseil_video():
        # Conseil de regarder le tuto avant de se lancer, avec le lien cliquable vers la vidéo.
        paragraphe("CONSEILLÉ : regardez la vidéo avant de vous lancer (6 min, tout y est montré pas à pas).",
                   T["ACCENT"], True, 14)
        lien = tk.Label(corps, text="▶  " + VIDEO_TUTO, font=("Segoe UI", 11, "underline"), fg=T["ACCENT"],
                        bg=T["FOND"], activeforeground=T["SURVOL"], cursor="hand2", anchor="w", justify="left",
                        wraplength=larg_texte())
        lien.pack(fill="x", pady=(4, 0))
        lien.bind("<Button-1>", lambda e: webbrowser.open(VIDEO_TUTO))

    def progression(visible):
        if visible:
            detail.pack(fill="x", padx=16, side="bottom", after=barre_bas)
            barre.pack(fill="x", padx=16, side="bottom", after=barre_bas)
        else:
            barre.pack_forget()
            detail.pack_forget()

    def choisir(i):
        g.choix = i
        dessiner(garder=True)

    def boite(selectionnee):
        b = tk.Frame(corps, bg=T["PANNEAU2"], highlightthickness=1,
                     highlightbackground=T["ACCENT"] if selectionnee else T["BORD"])
        b.pack(fill="x", pady=5)
        return b

    def radio(parent, texte, valeur, actif=True):
        tk.Radiobutton(parent, text=texte, value=valeur, variable=choix_var, command=lambda: choisir(valeur),
                       state="normal" if actif else "disabled", font=("Segoe UI Semibold", 11),
                       bg=T["PANNEAU2"], fg=T["TEXTE"], selectcolor=T["CREUX"], activebackground=T["PANNEAU2"],
                       disabledforeground=T["DISCRET"], anchor="w", wraplength=larg_texte() - 40,
                       justify="left").pack(fill="x", padx=8, pady=(6, 0))

    def champ(parent, var, largeur=40):
        e = tk.Entry(parent, textvariable=var, font=police, width=largeur, bg=T["CREUX"], fg=T["TEXTE"],
                     insertbackground=T["TEXTE"], relief="flat")
        e.pack(anchor="w", padx=30, pady=(4, 0), ipady=3)
        return e

    def page_choix():
        a = g.analyse
        paragraphe("Choisissez l'IA que Jarvis utilisera. Vous pouvez prendre une IA déjà présente sur votre PC, une de celles que "
                   "je vous propose, ou n'importe quelle autre.", haut=4)
        choix_var.set(g.choix or "")
        if a.get("existants"):
            paragraphe("DÉJÀ SUR TON PC", T["ACCENT"], True, 10)
            for e in a["existants"]:
                b = boite(g.choix == e["id"])
                radio(b, e["nom"], e["id"])
                paragraphe("Rien à télécharger : Jarvis la relie directement." +
                           (f" Taille : {e['taille']:.1f} Go.".replace(".", ",") if e.get("taille") else ""),
                           T["DISCRET"], parent=b)
                tk.Frame(b, height=6, bg=T["PANNEAU2"]).pack()
        paragraphe("PROPOSÉES POUR TON PC (la conseillée d'abord, puis de la plus capable à la plus légère)",
                   T["ACCENT"], True, 10)
        for prop in sorted(a["propositions"], key=lambda p: (not p["possible"], p["id"] != a.get("conseil"))):
            b = boite(g.choix == prop["id"])
            radio(b, prop["nom"], prop["id"], prop["possible"])
            tk.Label(b, text=texte_proposition(prop, a.get("conseil")), font=("Segoe UI", 10), bg=T["PANNEAU2"],
                     fg=T["TEXTE"] if prop["possible"] else T["DISCRET"], anchor="w", justify="left",
                     wraplength=larg_texte() - 60).pack(fill="x", padx=30, pady=(0, 8))
        paragraphe("UNE AUTRE IA", T["ACCENT"], True, 10)
        b = boite(g.choix == "autre")
        radio(b, "Un autre modèle d'Ollama (vous connaissez son nom)", "autre")
        paragraphe("Il existe des centaines de modèles. Écrivez son nom exactement comme sur le site d'Ollama, par exemple "
                   "« mistral » ou « qwen3.5:4b ». Je vérifie que votre PC peut le faire tourner pendant l'essai.",
                   T["DISCRET"], parent=b)
        champ(b, var_autre)
        bouton(b, "Voir tous les modèles sur ollama.com",
               lambda: webbrowser.open("https://ollama.com/library")).pack(anchor="w", padx=30, pady=8)
        b = boite(g.choix == "programme")
        radio(b, "Une IA dans un autre programme (LM Studio, Jan, GPT4All…)", "programme")
        paragraphe("Ouvrez d'abord ce programme et démarrez son « serveur local » (dans LM Studio : onglet Developer, "
                   "« Start Server »), puis cliquez sur « Rechercher à nouveau » : je le trouve tout seul. Sinon, "
                   "écrivez son adresse et le nom du modèle :", T["DISCRET"], parent=b)
        champ(b, var_adresse)
        champ(b, var_modele_prog)
        bouton(b, "Rechercher à nouveau", rechercher).pack(anchor="w", padx=30, pady=8)

    def rechercher():
        if etat["chercher"]:
            return
        etat["chercher"] = True
        g.message = "Je cherche les IA déjà présentes sur votre PC…"

        def travail():
            ex = deja_sur_le_pc()
            g.analyse["existants"] = ex
            if ex and not str(g.choix or "").startswith("existant:"):
                g.choix = ex[0]["id"]
            etat["chercher"] = False
            dans_fenetre(dessiner)
        threading.Thread(target=travail, daemon=True).start()

    def dessiner(garder=False):
        y = toile.yview()[0] if garder else 0
        for w in list(corps.winfo_children()) + list(barre_bas.winfo_children()):
            w.destroy()
        p = g.page
        titre.config(text=TEXTES[p][0])
        if p in ("accueil", "savoir", "accord"):
            texte = TEXTES[p][1]
            if p == "accueil" and (L.deja_installe() or L.api_prete(0.5)):
                texte += "\n\nOllama est déjà installé sur votre PC : le guide sautera l'installation."
            for bloc in texte.split("\n\n"):
                tb = bloc.split("\n", 1)
                if tb[0].isupper() and len(tb) == 2:
                    t0 = tb[0][0] + tb[0][1:].lower()
                    paragraphe(t0.replace(" pc", " PC").replace("jarvis", "Jarvis"), T["ACCENT"], True, 8)
                    paragraphe(tb[1])
                else:
                    paragraphe(bloc, haut=8)
            if p in ("accueil", "accord"):
                conseil_video()
        elif p == "pc":
            a = g.analyse
            paragraphe(texte_pc(a), haut=4)
            if a.get("existants"):
                paragraphe("J'ai aussi trouvé des IA déjà installées sur votre PC : " +
                           ", ".join(e["nom"] for e in a["existants"]) + ". Vous pourrez en choisir une à l'étape suivante.",
                           haut=8)
            if not a["possible"]:
                paragraphe("Votre PC n'a pas une configuration assez puissante pour faire tourner une IA locale.",
                           "#ff6b72", True, 12)
        elif p == "choix":
            page_choix()
        elif p in ("installer", "modele", "relier"):
            paragraphe(g.message or "Un instant…", haut=4)
        elif p == "fin":
            if etat["erreur"]:
                paragraphe(g.message, "#ff6b72", True, 4)
                paragraphe("Rien n'est cassé : Jarvis marche comme avant. Vous pouvez réessayer, ou choisir une autre IA "
                           "(une plus légère va souvent mieux sur un PC modeste).", haut=10)
            else:
                paragraphe(g.message, haut=4)
                paragraphe(f"Votre IA locale ({g.nom_choisi}) est reliée à Jarvis. Quand Jarvis ne sait pas répondre tout "
                           "seul, et que Claude ou Gemini ne sont pas là (ou n'ont plus de quota), il lui pose la "
                           "question, sur votre PC.", haut=10)
                paragraphe("Essayez, par exemple : « Jarvis, explique-moi comment fonctionne un arc-en-ciel ».", haut=8)
                paragraphe("Rappel : sans Internet, elle ne connaît pas l'actualité, et la première réponse après un moment "
                           "sans s'en servir prend un peu plus de temps (elle se charge en mémoire).", haut=8)
                paragraphe("Pour en changer : Réglages de Jarvis > Assistants IA > « Changer d'IA locale ». Pour l'enlever : "
                           "« Retirer » dans « Mes assistants » ; pour libérer la place, désinstalle Ollama dans "
                           "Paramètres de Windows > Applications.", haut=8)
        if not garder:
            toile.yview_moveto(0)
        else:
            f.after(20, lambda: toile.yview_moveto(y))
        # les boutons : jamais bloqué, il y a toujours un chemin
        if p == "fin":
            bouton(barre_bas, "Fermer", f.destroy, not etat["erreur"]).pack(side="right", padx=4)
            if etat["erreur"]:
                bouton(barre_bas, "Réessayer", reessayer, True).pack(side="right", padx=4)
                bouton(barre_bas, "Choisir une autre IA", autre_ia).pack(side="right", padx=4)
            return
        if p == "pc" and not g.analyse["possible"]:
            bouton(barre_bas, "Fermer", f.destroy, True).pack(side="right", padx=4)
            bouton(barre_bas, "Retour", reculer).pack(side="right", padx=4)
            return
        if p in ("installer", "modele", "relier"):
            bouton(barre_bas, "Annuler", annuler).pack(side="left", padx=4)
            return
        libelle = {"accueil": "Commencer", "accord": "J'ai compris, j'autorise", "choix": "Installer et relier"}.get(p, "Suivant")
        bouton(barre_bas, libelle, avancer, True).pack(side="right", padx=4)
        if g.i > 0:
            bouton(barre_bas, "Retour", reculer).pack(side="right", padx=4)
        bouton(barre_bas, "Plus tard", f.destroy).pack(side="left", padx=4)

    def annuler():
        etat["annule"] = True
        f.destroy()

    def avancer():
        g.autre_modele = var_autre.get()
        if g.page == "choix" and not g.peut_avancer():
            if g.choix == "programme":
                if not var_adresse.get().strip().lower().startswith(("http://localhost", "http://127.0.0.1")):
                    return messagebox_info("L'adresse d'un programme sur ton PC commence par http://localhost (par "
                                           "exemple http://localhost:1234/v1 pour LM Studio).")
                if not var_modele_prog.get().strip():
                    return messagebox_info("Écris le nom du modèle, tel qu'il apparaît dans ton programme.")
            elif g.choix == "autre":
                return messagebox_info("Écris le nom du modèle exactement comme sur ollama.com (lettres, chiffres, "
                                       "points, tirets, et éventuellement « : » suivi de la taille).")
            else:
                return messagebox_info("Choisis d'abord une IA dans la liste.")
        if g.page == "choix" and g.choix == "programme":
            g.i += 1
            lancer()
            return dessiner()
        if g.suivant():
            if g.page == "installer":
                lancer()
            dessiner()

    def messagebox_info(texte):
        from tkinter import messagebox
        import jarvis_theme_fenetre
        messagebox = jarvis_theme_fenetre.dialogue(messagebox)
        messagebox.showinfo("Jarvis", texte, parent=f)

    def reculer():
        if g.retour():
            dessiner()

    def reessayer():
        etat["erreur"] = False
        g.aller("installer")
        lancer()
        dessiner()

    def autre_ia():
        etat["erreur"] = False
        g.occupe = False
        g.aller("choix")
        dessiner()

    def dans_fenetre(fonction, *args):
        a_faire.put((fonction, args))

    def montrer(page, message, erreur=False):
        g.aller(page)
        g.message = message
        etat["erreur"] = erreur
        dessiner()

    def lancer():
        g.occupe = True
        if demo:
            g.message = "Démonstration : rien n'est téléchargé."
            g.occupe = False
            return
        threading.Thread(target=travail, daemon=True).start()

    def demarrer_ollama():
        """Ollama installé mais fermé : on l'ouvre et on attend qu'il réponde."""
        import subprocess
        for exe in (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama app.exe"),
                    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe")):
            if os.path.exists(exe):
                try:
                    subprocess.Popen([exe] if exe.endswith("app.exe") else [exe, "serve"], creationflags=0x08000000)
                    break
                except Exception:
                    continue

    def attendre_ollama(minutes):
        limite = time.time() + minutes * 60
        while not L.api_prete() and time.time() < limite and not etat["annule"]:
            time.sleep(3)
        return L.api_prete()

    def travail():
        choix = g.choix
        try:
            if choix == "programme":                     # un autre programme : rien à installer, on relie
                adresse, modele, programme = var_adresse.get().strip(), var_modele_prog.get().strip(), "IA locale"
                g.nom_choisi = modele
            elif str(choix).startswith("existant:"):
                adresse, modele = choix[len("existant:"):].split("|", 1)
                programme = next((e["programme"] for e in g.analyse.get("existants", []) if e["id"] == choix), "Ollama")
                g.nom_choisi = modele
            else:
                adresse, programme = "http://localhost:11434/v1", "Ollama"
                modele = g.autre_modele.strip().lower() if choix == "autre" else choix
                g.nom_choisi = next((x["nom"] for x in CATALOGUE if x["id"] == modele), modele)
            if programme == "Ollama" and not L.api_prete():
                if not L.deja_installe():
                    import tempfile
                    import subprocess
                    dossier = tempfile.mkdtemp(prefix="jarvis-ollama-")
                    chemin = os.path.join(dossier, "OllamaSetup.exe")
                    debut = time.time()
                    dans_fenetre(montrer, "installer", "Je télécharge Ollama depuis son site officiel (ollama.com).")
                    dans_fenetre(progression, True)

                    def p1(fait, tot):
                        if etat["annule"]:
                            raise RuntimeError("annulé")
                        if tot:
                            dans_fenetre(barre.config, {"value": 1000 * fait / tot})
                            dans_fenetre(detail.config, {"text": f"{fait / 2**20:.0f} Mo sur {tot / 2**20:.0f} Mo – "
                                                                 f"{L.duree_restante(fait, tot, debut)}"})
                    L.telecharger(L.URL_INSTALLATEUR, chemin, p1)
                    dans_fenetre(progression, False)
                    dans_fenetre(montrer, "installer",
                                 "La fenêtre d'installation d'Ollama s'ouvre.\n\n• Clique sur « Install ».\n• Attends la fin "
                                 "(une petite icône d'Ollama apparaît près de l'horloge).\n\nJe continue tout seul dès "
                                 "qu'Ollama est prêt : je surveille (20 minutes au plus).\n\nSi Windows demande "
                                 "l'autorisation, répondez « Oui » : c'est le programme officiel d'Ollama.")
                    subprocess.Popen([chemin])
                    if not attendre_ollama(20):
                        raise RuntimeError("Ollama ne s'est pas lancé. Si vous avez fermé sa fenêtre d'installation, cliquez "
                                           "sur « Réessayer » : je la rouvre.")
                else:
                    dans_fenetre(montrer, "installer", "Ollama est installé mais fermé : je l'ouvre.")
                    demarrer_ollama()
                    if not attendre_ollama(2):
                        raise RuntimeError("Ollama est installé mais ne démarre pas. Ouvrez-le depuis le menu Démarrer "
                                           "(« Ollama »), puis cliquez sur « Réessayer ».")
            if programme == "Ollama" and not str(choix).startswith("existant:"):
                debut = time.time()
                dans_fenetre(montrer, "modele", f"Je télécharge {g.nom_choisi}. Vous pouvez continuer à utiliser votre PC "
                                                "pendant ce temps. Si la connexion coupe, « Réessayer » reprend où j'en étais.")
                dans_fenetre(progression, True)

                def p2(fait, tot, statut):
                    if etat["annule"]:
                        raise RuntimeError("annulé")
                    if tot:
                        dans_fenetre(barre.config, {"value": 1000 * fait / tot})
                        dans_fenetre(detail.config, {"text": f"{fait / 2**30:.2f} Go sur {tot / 2**30:.2f} Go – "
                                                             f"{L.duree_restante(fait, tot, debut)}".replace(".", ",")})
                try:
                    L.tirer_modele(modele, p2)
                except Exception as erreur:
                    if re.search(r"file does not exist|not found|manifest", str(erreur), re.I):
                        raise RuntimeError(f"Le modèle « {modele} » n'existe pas sur ollama.com. Vérifiez son nom "
                                           "(« Choisir une autre IA »), ou prenez une IA de la liste.")
                    raise
                dans_fenetre(progression, False)
            dans_fenetre(montrer, "relier", "Je relie l'IA à Jarvis et je lui pose une question d'essai.\n\nLa première "
                                            "réponse peut prendre une ou deux minutes : l'IA se charge en mémoire.")
            cid = relier(adresse, modele, programme)
            reponse, secondes = essayer(cid)
            g.occupe = False
            lente = (" C'est assez long : sur ce PC, une IA plus légère répondrait plus vite (« Changer d'IA locale » "
                     "dans les Réglages).") if secondes > 60 else ""
            dans_fenetre(montrer, "fin", f"Essai réussi en {secondes:.0f} s : {reponse}{lente}")
        except Exception as erreur:
            g.occupe = False
            if etat["annule"]:
                return
            dans_fenetre(progression, False)
            dans_fenetre(montrer, "fin", f"Ça n'a pas marché cette fois : {erreur}", True)

    def vider():
        try:
            while True:
                fonction, args = a_faire.get_nowait()
                fonction(*args)
        except queue.Empty:
            pass
        except tk.TclError:
            return
        f.after(100, vider)

    f.after(100, vider)
    f.after(50, dessiner)
    if not boucle:
        return f, g, dessiner
    f.mainloop()


def ouvrir():
    """Depuis les Réglages : le guide dans son propre programme (la fenêtre des Réglages reste libre)."""
    import subprocess
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=0x08000000)


if __name__ == "__main__":
    fenetre(demo="--demo" in sys.argv)
