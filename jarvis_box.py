# -*- coding: utf-8 -*-
"""JARVIS - la box Internet du foyer, quel que soit l'opérateur (2.04, rapport du PC 4c2f22 du 04/12/2026).

Avant : Jarvis ne connaissait que la Freebox. Quelqu'un qui disait « teste le débit de la box » avec une Livebox
s'entendait répondre « je n'ai pas encore accès à la Freebox », et le test de débit n'était jamais lancé.

Maintenant :
  - Jarvis sait chez quel opérateur est le foyer (Free, Orange, SFR, Bouygues) : d'après ce que la personne dit
    (« j'ai une Livebox »), sinon d'après le réseau (le nom de l'opérateur de la connexion, demandé une fois par semaine) ;
  - « teste le débit », « fais un test de débit » : mesuré depuis ce PC, donc avec n'importe quelle box, sans mot de passe ;
  - avec une Freebox, rien ne change (jarvis_freebox) ; « la box » veut alors dire « la Freebox » ;
  - avec une autre box, Jarvis le dit clairement au lieu de parler de Freebox, et propose ce qu'il sait faire.
Piloter la Livebox, la box SFR et la Bbox (appareils connectés, redémarrage) viendra ensuite, avec des testeurs.
"""
import json
import os
import re
import socket
import threading
import time
import unicodedata
import urllib.request

import jarvis_config

FICHIER = jarvis_config.chemin("box.json")
NOMS = {"free": "la Freebox", "orange": "la Livebox", "sfr": "la box SFR", "bouygues": "la Bbox"}
VALIDITE_S = 7 * 86400          # l'opérateur trouvé par le réseau est revérifié une fois par semaine
VALIDITE_INCONNU_S = 86400      # rien trouvé (pas d'Internet, VPN, 4G...) : nouvel essai le lendemain
ADRESSE_OPERATEUR = "https://ipinfo.io/org"       # renvoie une ligne du genre « AS3215 Orange S.A. »
SOURCES_DEBIT = ("https://speed.cloudflare.com/__down?bytes=60000000", "https://proof.ovh.net/files/100Mb.dat")
DUREE_MESURE_S = 6.0
_OPERATEURS = (("free", re.compile(r"\bfree\b|\bproxad\b|\bas12322\b", re.I)),
               ("orange", re.compile(r"\borange\b|\bas3215\b|\bsosh\b", re.I)),
               ("sfr", re.compile(r"\bsfr\b|\bas15557\b|\bnumericable\b|\bred by\b|\bas21502\b", re.I)),
               ("bouygues", re.compile(r"\bbouygues\b|\bas5410\b|\bbbox\b", re.I)))
_verrou = threading.Lock()
_recherche_en_cours = False


def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ---------- quel opérateur ? ----------

def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _ecrire(d):
    try:
        with open(FICHIER, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception as erreur:
        print("Box :", type(erreur).__name__, erreur)


def reconnaitre(texte):
    """« AS3215 Orange S.A. » -> « orange » ; "" si ce n'est aucun des quatre."""
    for cle, motif in _OPERATEURS:
        if motif.search(str(texte or "")):
            return cle
    return ""


def _demander_au_reseau():
    requete = urllib.request.Request(ADRESSE_OPERATEUR, headers={"User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=5) as r:
        return r.read(300).decode("utf-8", "replace").strip()


def chercher():
    """Demande au réseau le nom de l'opérateur et le retient. Ne lève jamais d'erreur."""
    global _recherche_en_cours
    try:
        cle = reconnaitre(_demander_au_reseau())
    except Exception as erreur:
        print("Box : opérateur introuvable (", type(erreur).__name__, ")")
        cle = ""
    with _verrou:
        d = _lire()
        if d.get("source") != "dit":             # ce que la personne a dit n'est jamais remplacé
            d.update(operateur=cle, source="reseau", quand=time.time())
            _ecrire(d)
        _recherche_en_cours = False
    return cle


_force_reseau = None           # essais : True ou False pour imposer


def _reseau_permis():
    if _force_reseau is not None:
        return bool(_force_reseau)
    return not any(os.environ.get(n) for n in ("JARVIS_SANS_VOIX", "JARVIS_DONNEES_ESSAI", "JARVIS_STYLE_ESSAI", "JARVIS_JOURNAL_ESSAI"))


def operateur(attendre=False):
    """« free », « orange », « sfr », « bouygues » ou "" (inconnu). Sans attendre : la valeur retenue, et une recherche
    est lancée en arrière-plan si elle est trop ancienne ; attendre=True : la recherche est faite tout de suite si besoin."""
    global _recherche_en_cours
    d = _lire()
    cle = d.get("operateur") or ""
    if d.get("source") == "dit" and cle in NOMS:
        return cle
    age = time.time() - float(d.get("quand") or 0)
    if age < (VALIDITE_S if cle else VALIDITE_INCONNU_S) or not _reseau_permis():
        return cle if cle in NOMS else ""
    if attendre:
        return chercher()
    with _verrou:
        lancer = not _recherche_en_cours
        _recherche_en_cours = True
    if lancer:
        threading.Thread(target=chercher, daemon=True).start()
    return cle if cle in NOMS else ""


def retenir(cle):
    """La personne a dit quelle box elle a : c'est retenu pour de bon."""
    with _verrou:
        _ecrire({"operateur": cle, "source": "dit", "quand": time.time()})


def nom(cle=None):
    return NOMS.get(cle if cle is not None else operateur(), "ta box")


def consigne():
    """Une phrase pour l'IA, pour qu'elle ne parle pas de Freebox à quelqu'un qui a une autre box. Jamais d'attente."""
    cle = operateur()
    debit = " Pour mesurer le débit Internet, écris « FAIRE: teste le débit »."
    if cle and cle != "free":
        return (f" La box Internet de ce foyer est {NOMS[cle]}, pas une Freebox : Jarvis ne sait pas encore la piloter "
                "(appareils connectés, redémarrage, mot de passe du Wi-Fi) ; dis-le simplement, sans plaisanter et sans "
                "rien inventer." + debit)
    return debit


# ---------- test de débit, depuis ce PC ----------

def _temps_de_reponse():
    """Millisecondes pour joindre Internet (le plus court de trois essais), ou None."""
    durees = []
    for hote, port in (("1.1.1.1", 443), ("8.8.8.8", 53), ("9.9.9.9", 443)):
        try:
            debut = time.time()
            socket.create_connection((hote, port), timeout=3).close()
            durees.append((time.time() - debut) * 1000)
        except OSError:
            continue
    return min(durees) if durees else None


def _telecharger(adresse, duree_max):
    """(octets reçus, secondes) pendant au plus duree_max secondes."""
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Jarvis"})
    recu, debut = 0, None
    with urllib.request.urlopen(requete, timeout=8) as r:
        debut = time.time()
        while time.time() - debut < duree_max:
            bloc = r.read(256 * 1024)
            if not bloc:
                break
            recu += len(bloc)
    return recu, max(time.time() - debut, 0.001)


def mesurer(telecharger=None, temps_de_reponse=None):
    """(mégabits par seconde en réception ou None, millisecondes ou None)."""
    telecharger = telecharger or _telecharger
    ms = (temps_de_reponse or _temps_de_reponse)()
    for adresse in SOURCES_DEBIT:
        try:
            recu, duree = telecharger(adresse, DUREE_MESURE_S)
            if recu > 200_000:
                return recu * 8 / duree / 1_000_000, ms
        except Exception as erreur:
            print("Débit :", type(erreur).__name__, erreur)
    return None, ms


def _megabits(valeur):
    if valeur >= 100:
        return f"{round(valeur / 10) * 10:.0f}"
    if valeur >= 10:
        return f"{valeur:.0f}"
    return f"{valeur:.1f}".replace(".", ",")


def phrase_debit(megabits, ms):
    if megabits is None:
        if ms is None:
            return "Je n'arrive pas à joindre Internet : le problème vient peut-être de la box ou du câble."
        return "Internet répond, mais je n'ai pas réussi à mesurer le débit. Un nouvel essai dans un moment devrait marcher."
    avis = ("c'est très rapide" if megabits >= 300 else "c'est rapide" if megabits >= 80 else
            "c'est correct" if megabits >= 20 else "c'est juste pour la vidéo" if megabits >= 5 else "c'est lent")
    texte = f"Débit mesuré depuis ce PC : environ {_megabits(megabits)} mégabits par seconde en réception, {avis}"
    if ms is not None:
        texte += f", avec un temps de réponse de {max(1, round(ms))} millisecondes"
    return texte + "."


_DEBIT = re.compile(
    r"\b(?:tests?|teste[rsz]?|mesure[rsz]?|verifie[rsz]?|controle[rsz]?|fais|faire|lance[rsz]?|refais)\b.{0,30}"
    r"\b(?:debit|bande passante|vitesse (?:d'internet|de (?:la |ma |notre )?(?:connexion|box|fibre|ligne|wi-?fi)|internet))\b|"
    r"\bspeed ?test\b|\btests? (?:de |du )?debit\b|\b(?:debit|vitesse) (?:de |d')(?:la |ma |notre )?(?:box|boxe|fibre|connexion|internet|ligne)\b|"
    r"\bquel(?:le)? est (?:mon|le|ma|la|notre) (?:debit|vitesse)\b|\b(?:mon|notre) debit\b|\bcombien de (?:debit|megas?)\b")
_BOX = re.compile(r"\b(?:box|boxe|livebox|live box|bbox|b box|freebox|routeur|modem)\b")
_ACTION_BOX = re.compile(
    r"\b(?:connecte\w*|branche\w*|relie\w*|autorise\w*|associe\w*|redemarre\w*|relance\w*|reinitialise\w*|eteins|allume|pilote\w*|"
    r"controle\w*|commande\w*|gere\w*|rentre\w*|entre[rz]?|accede\w*|acces|recupere\w*|donne\w*|affiche\w*|montre\w*|etat|"
    r"mot de passe|mode pass|cle wi-?fi|appareils?|wi-?fi invite|qui est connecte|parametres?|reglages?|interface)\b")
_AUTRE_SUJET = re.compile(r"\b(?:chaine|tele|television|programme tv|replay|netflix|decodeur|boxe (?:anglaise|thai|francaise)|"
                          r"match de boxe|combat de boxe|xbox|dropbox|box office|playbox|beatbox)\b")
_J_AI = re.compile(r"\b(?:j'ai|on a|nous avons|je suis chez|on est chez|ma box (?:est|c'est)|c'est) (?:une |un |la |chez )?"
                   r"(?P<quoi>livebox|live box|bbox|b box|freebox|box sfr|sfr box|box bouygues|orange|sfr|bouygues(?: telecom)?|free)\b")
_QUELLE = re.compile(r"\b(?:quelle box|quel operateur|chez quel operateur|quel fournisseur)\b")
_DIT = {"livebox": "orange", "live box": "orange", "orange": "orange", "bbox": "bouygues", "b box": "bouygues",
        "box bouygues": "bouygues", "bouygues": "bouygues", "bouygues telecom": "bouygues", "freebox": "free", "free": "free",
        "box sfr": "sfr", "sfr box": "sfr", "sfr": "sfr"}


def _noter(cle):
    try:
        import jarvis_rapports
        jarvis_rapports.noter("appareil_non_gere", quoi={"orange": "livebox", "sfr": "box_sfr", "bouygues": "bbox"}.get(cle, cle))
    except Exception:
        pass


def commande(t, annoncer=None, relancer=None, mesure=None):
    """La phrase à dire, ou None si la demande ne parle ni du débit ni de la box.
    annoncer(texte) : pour dire le résultat du test quand il est prêt ; relancer(phrase) : redonne une phrase à Jarvis."""
    s = _simple(t)
    if not s or _AUTRE_SUJET.search(s):
        return None
    dit = _J_AI.search(s)
    if dit and len(s.split()) <= 12 and not s.rstrip().endswith("?"):
        cle = _DIT.get(dit.group("quoi"), "")
        if cle and (_BOX.search(s) or re.search(r"\bchez\b", s)):
            retenir(cle)
            if cle == "free":
                return "C'est noté : tu as une Freebox. Pour que je puisse la piloter, dis-moi : connecte-toi à la Freebox."
            return (f"C'est noté : tu as {NOMS[cle]}. Je ne sais pas encore la piloter, mais je peux tester le débit : "
                    "il suffit de me demander « teste le débit ».")
    if _QUELLE.search(s) and re.search(r"\b(?:j'ai|ai[- ]je|on a|suis[- ]je|je suis|est[- ]on|ma|notre|mon)\b", s):
        cle = operateur(attendre=True)
        if not cle:
            return "Je n'ai pas réussi à reconnaître ta box. Dis-moi laquelle c'est, par exemple : j'ai une Livebox."
        return f"D'après ta connexion, tu as {NOMS[cle]}."
    cle = operateur()
    parle_de_freebox = bool(re.search(r"\bfreebox\b", s))
    if _DEBIT.search(s) and not (cle == "free" and not re.search(r"\btests?\b|\bteste\w*\b|\bmesure\w*\b|\bspeed ?test\b", s)):
        # avec une Freebox, « quel est mon débit » reste la réponse de la Freebox (débit de la ligne) ; « teste » mesure
        mesurer_ = mesure or mesurer
        if annoncer is None:
            return phrase_debit(*mesurer_())

        def en_fond():
            try:
                annoncer(phrase_debit(*mesurer_()))
            except Exception as erreur:
                print("Débit :", type(erreur).__name__, erreur)
        threading.Thread(target=en_fond, daemon=True).start()
        return "Je mesure le débit depuis ce PC, j'en ai pour quelques secondes."
    if not _BOX.search(s) or not _ACTION_BOX.search(s):
        return None
    if cle == "free" or (not cle and parle_de_freebox):
        if not parle_de_freebox and relancer:            # « connecte-toi à la box » : chez Free, la box est la Freebox
            return relancer(re.sub(r"\b(?:la |ma |notre )?(?:box|boxe|routeur|modem)\b", "la freebox", s, count=1))
        return None
    if not cle:
        return None                                       # opérateur inconnu : comme avant
    if parle_de_freebox and cle != "free":
        return (f"D'après ta connexion, tu as {NOMS[cle]}, pas une Freebox. Si je me trompe, dis-moi : j'ai une Freebox.")
    _noter(cle)
    return (f"Tu as {NOMS[cle]} : je ne sais pas encore la piloter, pour l'instant je ne pilote que la Freebox. "
            "Je peux quand même tester le débit : il suffit de me demander « teste le débit ».")
