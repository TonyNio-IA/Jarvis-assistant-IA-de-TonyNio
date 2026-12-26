# -*- coding: utf-8 -*-
"""JARVIS - mode jeu (2.04, demandé par un utilisateur). Jarvis se fait discret pendant qu'on joue.

Règle de TonyNio : le mode jeu ne touche QU'À Jarvis. Aucune application, aucun programme (ni le jeu, ni Ollama),
aucun réglage de Windows n'est modifié.

Pendant le mode jeu :
  - ce que Jarvis dit de lui-même (point du jour, annonces, veille, initiatives, astuces, salut, bilan) est mis de côté
    et dit à la fin ; les rappels, minuteurs, alarmes et alertes météo passent quand même ;
  - pas de mise à jour automatique (elle attend la fin) ;
  - le réacteur prend son allure sobre (comme le mode léger), sans toucher à mode_leger.json ;
  - après une réponse, Jarvis retourne en veille tout de suite : il n'écoute que son nom ;
  - pas d'alerte « PC trop sollicité » : c'est le jeu qui l'occupe.
Whisper n'est pas déchargé (petit modèle, rechargement lent).

À la voix : « mode jeu », « active le mode jeu », « fin du mode jeu », « j'ai fini de jouer »…
Automatique (coupé au départ, Réglages > Mon PC > Alertes et automatismes) : un jeu au premier plan pendant 30 s
met le mode jeu ; plus aucun jeu lancé depuis 1 minute le termine (un Alt+Tab ne le termine pas).
"""
import re
import threading
import time
import unicodedata

AUTO = False                     # réglage « Mode jeu automatique » (preferences.json, via les Réglages) : coupé au départ
ENTREE_S = 30                    # un jeu au premier plan depuis ce temps : mode jeu automatique
SORTIE_S = 60                    # plus aucun jeu depuis ce temps : fin du mode jeu automatique
PAS_S = 5                        # un coup d'œil toutes les 5 secondes (seulement si l'automatique est allumé)
DUREE_MAX_S = 8 * 3600           # sécurité : un mode jeu oublié s'arrête tout seul au bout de 8 heures
MAX_DE_COTE = 10                 # phrases gardées pour la fin (les plus anciennes partent au-delà)
PASSENT = ("rappel", "alerte")   # sortes de phrases dites même en mode jeu (minuteurs, rappels, alarmes, météo)

# Lanceurs de jeux : au premier plan, ce n'est pas encore une partie (boutique Steam, client Riot…)
LANCEURS = {"Steam", "Battle.net", "Epic Games", "l'application EA", "Ubisoft Connect", "Netmarble", "le client Riot"}
JEU_INCONNU = "le jeu en plein écran"

rendre = None                    # rendre(texte, sorte) : remet une phrase dans la file de Jarvis (branché par jarvis_claude)
prevenir = None                  # prevenir(texte) : l'écrit sous le réacteur sans le dire (mode automatique)

_etat = {"actif": False, "raison": "", "depuis": 0.0, "jeu": "", "de_cote": [], "vu_jeu": 0.0, "sans_jeu": 0.0,
         "pause_auto": False, "libre_depuis": 0.0}
_verrou = threading.Lock()
_fil = {"lance": False}


# ---------- l'état ----------

def actif():
    """Vrai pendant le mode jeu."""
    if _etat["actif"] and time.time() - _etat["depuis"] > DUREE_MAX_S:
        desactiver("duree")
    return _etat["actif"]


def raison():
    return _etat["raison"] if _etat["actif"] else ""


def activer(par="voix", jeu=""):
    """Met le mode jeu. Renvoie False s'il l'était déjà."""
    with _verrou:
        if _etat["actif"]:
            if par == "voix":
                _etat["raison"] = "voix"          # dit à la voix : il ne s'arrêtera plus tout seul à la fin du jeu
            return False
        _etat.update(actif=True, raison=par, depuis=time.time(), jeu=jeu or "", sans_jeu=0.0)
    print(f"(Mode jeu activé ({'automatique' if par == 'auto' else 'à la voix'}{', ' + jeu if jeu else ''}).)")
    return True


def desactiver(pourquoi="voix"):
    """Termine le mode jeu et rend à Jarvis les phrases mises de côté. Renvoie leur nombre, ou None s'il n'était pas actif."""
    with _verrou:
        if not _etat["actif"]:
            return None
        gardees = list(_etat["de_cote"])
        _etat.update(actif=False, raison="", jeu="", de_cote=[], sans_jeu=0.0, vu_jeu=0.0)
        if pourquoi == "voix" and AUTO:
            _etat["pause_auto"] = True             # fini à la voix pendant le jeu : pas de retour automatique tout de suite
            _etat["libre_depuis"] = 0.0
    print(f"(Mode jeu terminé ({pourquoi}) ; {len(gardees)} phrase(s) mise(s) de côté rendue(s).)")
    for texte, sorte in gardees:
        try:
            if rendre:
                rendre(texte, sorte)
        except Exception as erreur:
            print("Mode jeu (rendre) :", erreur)
    return len(gardees)


def garder(texte, sorte):
    """Appelé pour chaque phrase que Jarvis allait dire de lui-même. Vrai si elle est mise de côté pour la fin du mode jeu."""
    if not actif() or sorte in PASSENT or not texte:
        return False
    with _verrou:
        _etat["de_cote"].append((texte, sorte))
        del _etat["de_cote"][:-MAX_DE_COTE]
    print("(Mode jeu : phrase mise de côté pour la fin :", str(texte)[:80], ")")
    return True


def nombre_de_cote():
    return len(_etat["de_cote"])


# ---------- l'automatique ----------

def _jeu_au_premier_plan():
    import jarvis_jeux
    jeu = jarvis_jeux.jeu_actif()
    return None if jeu in LANCEURS else jeu


def _jeux_qui_tournent():
    import jarvis_jeux
    return [j for j in jarvis_jeux.jeux_lances() if j not in LANCEURS]


def un_tour(maintenant=None, premier_plan=None, qui_tournent=None):
    """Un coup d'œil de l'automatique. premier_plan / qui_tournent : pour les essais."""
    maintenant = maintenant or time.time()
    premier_plan = premier_plan or _jeu_au_premier_plan
    qui_tournent = qui_tournent or _jeux_qui_tournent
    if not AUTO:
        _etat.update(vu_jeu=0.0, pause_auto=False)
        if _etat["actif"] and _etat["raison"] == "auto":
            desactiver("reglage")
        return
    if not _etat["actif"]:
        jeu = premier_plan()
        if _etat["pause_auto"]:                    # après « fin du mode jeu » : on attend que le jeu soit vraiment fermé
            if jeu:
                _etat["libre_depuis"] = 0.0
            elif not _etat["libre_depuis"]:
                _etat["libre_depuis"] = maintenant
            elif maintenant - _etat["libre_depuis"] >= SORTIE_S:
                _etat.update(pause_auto=False, libre_depuis=0.0)
            return
        if not jeu:
            _etat["vu_jeu"] = 0.0
            return
        if not _etat["vu_jeu"]:
            _etat["vu_jeu"] = maintenant
            return
        if maintenant - _etat["vu_jeu"] >= ENTREE_S and activer("auto", jeu):
            _etat["vu_jeu"] = 0.0
            _dire(f"Mode jeu : je me fais discret pendant {jeu if jeu != JEU_INCONNU else 'ton jeu'}.")
        return
    if _etat["raison"] != "auto":                  # mis à la voix : seule la voix (ou les 8 heures) le termine
        return
    encore = bool(premier_plan())
    if not encore and _etat["jeu"] != JEU_INCONNU:
        encore = bool(qui_tournent())             # le jeu tourne encore derrière une autre fenêtre (Alt+Tab)
    if encore:
        _etat["sans_jeu"] = 0.0
        return
    if not _etat["sans_jeu"]:
        _etat["sans_jeu"] = maintenant
        return
    if maintenant - _etat["sans_jeu"] >= SORTIE_S:
        n = desactiver("auto")
        _dire("Fin du mode jeu, je reprends comme avant." + (" J'ai gardé quelque chose à te dire." if n else ""))


def _dire(texte):
    try:
        if prevenir:
            prevenir(texte)
    except Exception:
        pass


def surveiller():
    """Un fil léger : un coup d'œil toutes les 5 secondes, seulement quand l'automatique est allumé."""
    if _fil["lance"]:
        return
    _fil["lance"] = True

    def boucle():
        while True:
            time.sleep(PAS_S)
            try:
                if AUTO or _etat["actif"]:
                    un_tour()
            except Exception as erreur:
                print("Mode jeu (automatique) :", type(erreur).__name__, erreur)
    threading.Thread(target=boucle, daemon=True, name="mode_jeu").start()


# ---------- à la voix ----------

def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .!?,;:")


_JEU = re.compile(r"\b(?:mode|mod|made|mad|maud|modes) ?(?:de )?(?:jeux?|gaming|gamer|game|joueur)\b|\bmadgaming\b|"
                  r"\bmodgaming\b|\bgaming mode\b|\bgame mode\b")
_AILLEURS = re.compile(r"\b(?:windows|xbox|tele|televiseur|television|ecran|moniteur|ps5|ps4|playstation|manette|switch|"
                       r"console|souris|clavier|casque|tablette|iphone|android|telephone)\b")
_AUTO = re.compile(r"\b(?:auto|automatiques?|automatiquement|tout seul|toute seule|tous seuls|de lui[- ]meme|"
                   r"de toi[- ]meme|quand je (?:lance|joue|demarre)|des que je (?:lance|joue))\b")
_OU = re.compile(r"\b(?:ou (?:est|se trouve|sont|trouver|je (?:trouve|peux)|on (?:trouve|peut))|dans quel(?:s|le|les)?|"
                 r"comment (?:on |je |tu )?(?:l'|le )?(?:active|activer|mettre|mets|met|allume|allumer|regle|regler|configure)|"
                 r"(?:quel|quels) reglages?|reglages?|parametres?)\b")
_QUOI = re.compile(r"\b(?:c'est quoi|qu'est[- ]ce que|qu'est[- ]ce qu'|a quoi (?:ca )?sert|ca sert a quoi|sert a quoi|"
                   r"comment (?:ca )?(?:marche|fonctionne)|explique|fait quoi|que fait|ca fait quoi|tu (?:as|aurais) un|"
                   r"t'as un|t'aurais un|il y a un|y a[- ]t[- ]il un|existe|parle[- ]moi)\b")
_ETAT = re.compile(r"\b(?:est[- ]ce que (?:le |tu |t'es |on )|es[- ]tu|tu es (?:en|toujours)|t'es (?:en|toujours)|suis[- ]je|"
                   r"on est (?:en|toujours)|(?:il|le mode jeu) est (?:active|allume|actif|en marche))\b")
_FIN = re.compile(r"\b(?:fin|finis?|desactive\w*|arrete\w*|quitte\w*|sors?|sortir|coupe\w*|stop\w*|stoppe\w*|enleve\w*|"
                  r"retire\w*|eteins?|eteindre|termine\w*|annule\w*|plus de)\b")
_DEMANDE = re.compile(r"\b(?:peux|peut|pourrais|pourriez|veux|voudrais|activer|active[- ](?:le|moi|ton|mon)|mets|mettre|"
                      r"passe en|passer en|lance|lancer|desactive\w*|arrete\w*|sors|sortir|quitte\w*|enleve\w*|coupe\w*)\b")
_FINI_DE_JOUER = re.compile(r"\b(?:j'ai (?:fini|termine) (?:de jouer|ma partie|mon jeu|la partie|le jeu)|j'arrete de jouer|"
                            r"je (?:ne )?joue plus|la partie est (?:finie|terminee)|j'ai arrete de jouer)\b")

PHRASE_REGLAGE = ("Réglages, rubrique Mon PC, page Alertes et automatismes, case « Mode jeu automatique »")


def _ouvrir_reglages():
    import os
    if any(os.environ.get(v) for v in ("JARVIS_SANS_VOIX", "JARVIS_DONNEES_ESSAI", "JARVIS_STYLE_ESSAI",
                                       "JARVIS_JOURNAL_ESSAI")):
        print("(Mode jeu : Réglages non ouverts pendant un essai.)")
        return True
    try:
        import jarvis_reglages_ui
        jarvis_reglages_ui._fenetre["page"] = "Alertes"
        jarvis_reglages_ui.ouvrir()
        return True
    except Exception as erreur:
        print("Mode jeu (Réglages) :", erreur)
        return False


def commande(t, ouvrir=None):
    """La réponse de Jarvis à une phrase sur le mode jeu, ou None. ouvrir() : ouvre les Réglages (remplacé dans les essais)."""
    s = _simple(t)
    if not s or len(s.split()) > 25:
        return None
    fini = _FINI_DE_JOUER.search(s)
    if not fini and not _JEU.search(s):
        return None
    if _AILLEURS.search(s):                       # « mets la télé en mode jeu » : un réglage de l'appareil, pas de Jarvis
        return None
    ouvrir = ouvrir or _ouvrir_reglages
    if fini:
        n = desactiver("voix")
        if n is None:
            return None if not _JEU.search(s) else "Le mode jeu n'était pas activé."
        return _phrase_fin(n)
    if _AUTO.search(s):                           # le mode jeu automatique : c'est une case des Réglages
        ouvert = ouvrir()
        etat_auto = "allumé" if AUTO else "coupé"
        return (("J'ouvre mes réglages. " if ouvert else "") +
                f"Le mode jeu automatique se règle dans {PHRASE_REGLAGE}. Il est {etat_auto} en ce moment. "
                "Allumé, je me fais discret tout seul quand un jeu reste au premier plan, et je reprends une minute après "
                "la fermeture du jeu.")
    if _QUOI.search(s):
        return ("Le mode jeu me rend discret pendant que tu joues : je ne te dis plus rien de moi-même, sauf tes rappels, "
                "tes minuteurs et les alertes météo, je n'écoute que mon nom, et mon réacteur se fait plus sobre. "
                "Je ne touche ni à ton jeu ni à Windows. Pour l'activer : « active le mode jeu ». Pour qu'il se mette tout "
                f"seul quand tu lances un jeu : {PHRASE_REGLAGE}.")
    if _OU.search(s) and not _FIN.search(s):
        ouvert = ouvrir()
        return (("J'ouvre mes réglages. " if ouvert else "") +
                f"Pour le mode jeu automatique : {PHRASE_REGLAGE}. Pour l'activer tout de suite à la voix : "
                "« active le mode jeu ».")
    if _ETAT.search(s) and not _DEMANDE.search(s):
        if actif():
            return ("Oui, je suis en mode jeu" + (" automatique" if raison() == "auto" else "") +
                    ". Pour en sortir : « fin du mode jeu ».")
        return "Non, je ne suis pas en mode jeu. Pour l'activer : « active le mode jeu »."
    import jarvis_nature
    sens = jarvis_nature.sens_mode(t)                          # 2.23 (n° 271) : « supprime le mode jeu » l'activait
    if sens == "rien":
        return "D'accord, je ne change rien."
    if sens == "couper" or _FIN.search(s) and not re.search(r"\bne (?:\w+ )?(?:pas|plus)\b", s):
        n = desactiver("voix")
        if n is None:
            return "Le mode jeu n'était pas activé."
        return _phrase_fin(n)
    if re.search(r"\bn'?(?:active|mets|lance)\w* pas\b|\bne (?:\w+ )?pas\b", s):
        return None
    if activer("voix"):
        return ("Mode jeu activé : je me fais discret. Je ne te dis plus rien de moi-même, sauf tes rappels, tes minuteurs "
                "et les alertes météo, et je n'écoute que mon nom. Pour en sortir : « fin du mode jeu ».")
    return "Je suis déjà en mode jeu. Pour en sortir : « fin du mode jeu »."


def _phrase_fin(n):
    if not n:
        return "Mode jeu terminé, je reprends comme avant."
    return ("Mode jeu terminé, je reprends comme avant. " +
            ("J'ai gardé une chose à te dire, la voici." if n == 1 else f"J'ai gardé {n} choses à te dire, les voici."))
