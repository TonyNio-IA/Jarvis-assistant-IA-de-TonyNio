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
    r"\bquel(?:le)? est (?:mon|le|ma|la|notre) (?:debit|vitesse)\b|\b(?:mon|notre) debit\b|\bcombien de (?:debit|megas?)\b|"
    r"\b(?:teste[rsz]?|mesure[rsz]?) (?:ma|la|notre) connexion(?: (?:a )?internet)?$|"      # 2.17 : « teste ma connexion »
    # retours 2.16 : « j'aimerais savoir le débit de réseau que j'ai sur ce PC » partait à la Freebox, même sans Freebox
    r"\bdebit (?:de |du |de mon |de ce |de notre )?(?:reseau|wi-?fi|pc|ordinateur)\b|"
    r"\b(?:savoir|connaitre|donne[rsz]?(?:-moi)?|dis-moi) (?:quel est )?(?:le|mon|notre) debit\b")
_BOX = re.compile(r"\b(?:box|boxe|livebox|live box|bbox|b box|freebox|routeur|modem)\b")
_ACTION_BOX = re.compile(
    r"\b(?:connecte\w*|branche\w*|relie\w*|autorise\w*|associe\w*|redemarre\w*|relance\w*|reinitialise\w*|eteins|allume|pilote\w*|"
    r"controle\w*|commande\w*|gere\w*|rentre\w*|entre[rz]?|accede\w*|acces|recupere\w*|donne\w*|affiche\w*|montre\w*|etat|"
    r"mot de passe|mode pass|cle wi-?fi|appareils?|wi-?fi invite|qui est connecte|parametres?|reglages?|interface)\b")
_AUTRE_SUJET = re.compile(r"\b(?:chaine|tele|television|programme tv|replay|netflix|decodeur|boxe (?:anglaise|thai|francaise)|"
                          r"match de boxe|combat de boxe|xbox|dropbox|box office|playbox|beatbox)\b")
_J_AI = re.compile(r"\b(?:j'ai|on a|nous avons|je suis chez|on est chez|ma box (?:est|c'est)|c'est) (?:une |un |la |chez )?"
                   r"(?P<quoi>livebox|live box|bbox|b box|freebox|box sfr|sfr box|box bouygues|orange|sfr|bouygues(?: telecom)?|free)\b")
# 2.17 : « quel est mon opérateur », « c'est quoi ma box », « qui est mon fournisseur internet » (partaient à l'IA)
_QUELLE = re.compile(r"\b(?:quelle box|quel operateur|chez quel operateur|quel fournisseur|"
                     r"(?:quel|qui) est (?:mon|notre) (?:operateur|fournisseur|fai)|(?:quelle|c'est quoi) (?:est )?(?:ma|notre) box|"
                     r"c'est quoi (?:mon|notre) (?:operateur|fournisseur))\b")
_DIT = {"livebox": "orange", "live box": "orange", "orange": "orange", "bbox": "bouygues", "b box": "bouygues",
        "box bouygues": "bouygues", "bouygues": "bouygues", "bouygues telecom": "bouygues", "freebox": "free", "free": "free",
        "box sfr": "sfr", "sfr box": "sfr", "sfr": "sfr"}


# 2.17 (objectif 13) : ce que seule la Freebox sait faire aujourd'hui ; avec une autre box, « qui est connecté au wifi » et
# « active le wifi invité » (sans le mot « box ») s'entendaient répondre « connecte-toi à la Freebox »
_RESERVE_FREEBOX = re.compile(r"\b(?:combien|quels?)\b.{0,20}\bappareils?\b.{0,25}\b(?:connectes|reseau|wi-?fi|box)\b|"
                              r"\bqui est connecte\b|\bwi-?fi\b.{0,15}\binvites?\b|\bcode wi-?fi pour\b")
# retours 2.16 : « affiche-moi les appareils qui sont connectés sur le wifi » partait à l'IA, qui échouait
_LISTE_APPAREILS = re.compile(r"\b(?:affiche[rsz]?|montre[rsz]?|liste[rsz]?|donne[rsz]?|dis|voir|savoir|connaitre)\b.{0,30}"
                              r"\bappareils?\b.{0,30}\b(?:connectes|reseau|wi-?fi|box)\b")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _freebox_reliee():
    """Vrai si une Freebox a déjà été reliée à Jarvis (lecture seule, sans réseau). Dans le doute : vrai, comme avant."""
    if not _reseau_permis():
        return True                                  # essais : le coffre d'identifiants réel n'est jamais consulté
    try:
        import jarvis_freebox, jarvis_mails
        ident = jarvis_mails.identifiants(jarvis_freebox.CIBLE)
        return bool(ident and ident[1])
    except Exception:
        return True


def _sans_box_connue():
    """Opérateur inconnu et aucune Freebox reliée : ne pas répondre « connecte-toi à la Freebox » d'office."""
    if _vous():
        return ("Je ne sais pas quelle box vous avez, et je ne peux lister les appareils du réseau qu'avec une Freebox reliée. "
                "Si vous avez une Freebox, dites : connecte-toi à la Freebox. Sinon, dites « ouvre la page du routeur » : "
                "la liste des appareils connectés s'y trouve.")
    return ("Je ne sais pas quelle box tu as, et je ne peux lister les appareils du réseau qu'avec une Freebox reliée. "
            "Si tu as une Freebox, dis : connecte-toi à la Freebox. Sinon, dis « ouvre la page du routeur » : "
            "la liste des appareils connectés s'y trouve.")
_PILOTABLE = re.compile(r"\b(?:piloter|commander|controler|pilotables?)\b")
_BOX_NOMMEE = re.compile(r"\b(?P<quoi>livebox|live box|bbox|b box|box sfr|sfr box|box bouygues|freebox)\b")
_PANNE = re.compile(r"\b(?:box|boxe|livebox|live box|bbox|freebox|routeur|modem)\b.{0,25}"
                    r"\b(?:ne (?:marche|fonctionne|repond) (?:plus|pas)|(?:marche|fonctionne|repond) (?:plus|pas)|est en panne|a plante|"
                    r"est plantee|bugue?|deconne)\b")
_CHANGE = re.compile(r"\b(?:j'ai|on a|nous avons) change d(?:e (?:box|fournisseur|fai)|'operateur)\b")
_CAPACITES = re.compile(r"\b(?:qu'est-ce que|que|quoi)\b.{0,12}\b(?:sais|peux|sait|peut)\b.{0,12}\bfaire\b.{0,25}"
                        r"\b(?:box|boxe|livebox|live box|bbox|freebox|routeur)\b|"
                        r"\b(?:sais|peux)[- ]tu (?:piloter|commander|controler) (?:la|ma|notre) (?:box|boxe|livebox|live box|bbox|freebox)\b|"
                        r"\btu (?:sais|peux) (?:piloter|commander|controler) (?:la|ma|notre) (?:box|boxe|livebox|live box|bbox|freebox)\b")
_DEBIT_TOUJOURS = "Je teste le débit depuis ce PC et je te dis si Internet répond, quelle que soit la box."


def capacites(cle):
    """Ce que Jarvis sait réellement faire avec la box de ce foyer, sans rien promettre d'autre."""
    if cle == "free":
        return ("Avec la Freebox, une fois que tu m'y as connecté : les appareils connectés, l'état de la connexion, les "
                "appels reçus et le Wi-Fi invité. Je ne sais pas la redémarrer. " + _DEBIT_TOUJOURS)
    relier = ("une fois que tu m'as donné son mot de passe (dis « connecte-toi à la box », je te guide pas à pas). "
              "C'est une première version : dis-moi si quelque chose ne marche pas. ")
    if cle == "sfr":                                 # 2.19 (jarvis_box_locale)
        return ("Avec la box SFR : l'état de la connexion et les appareils connectés (modèles NB4 à NB6), et le "
                "redémarrage " + relier + _DEBIT_TOUJOURS)
    if cle == "orange":
        return ("Avec la Livebox : l'état de la connexion ; les appareils connectés et le redémarrage " + relier
                + _DEBIT_TOUJOURS)
    if cle == "bouygues":
        return ("Avec la Bbox : les appareils connectés et le redémarrage " + relier + _DEBIT_TOUJOURS)
    if cle in NOMS:
        return (f"Avec {NOMS[cle]}, je ne sais rien piloter pour l'instant : ni appareils connectés, ni redémarrage, ni "
                "Wi-Fi invité. " + _DEBIT_TOUJOURS)
    return (_DEBIT_TOUJOURS + " Pour le reste, dis-moi laquelle tu as, par exemple : j'ai une Livebox. Aujourd'hui je ne "
            "pilote que la Freebox.")


def _noter(cle):
    try:
        import jarvis_rapports
        jarvis_rapports.noter("appareil_non_gere", quoi={"orange": "livebox", "sfr": "box_sfr", "bouygues": "bbox"}.get(cle, cle))
    except Exception:
        pass


def _passerelle_locale():
    """Lire la route Windows active sans contacter de matériel ni chercher d'autres hôtes."""
    import ipaddress, subprocess
    if not _reseau_permis():
        return None
    lignes = subprocess.check_output(
        [os.path.join(os.environ["SystemRoot"], "System32", "route.exe"), "print", "-4"],
        timeout=3, creationflags=subprocess.CREATE_NO_WINDOW).decode("ascii","ignore")
    routes = []
    for ligne in lignes.splitlines():
        champs = ligne.split()
        if len(champs)!=5 or champs[:2]!=["0.0.0.0","0.0.0.0"] or not champs[4].isdigit():
            continue
        routes.append((int(champs[4]),champs[2]))
    if not routes:
        return None
    meilleure = min(routes)[0]
    cibles = {ip for cout,ip in routes if cout==meilleure}
    if len(cibles)!=1:
        return None
    adresse = ipaddress.IPv4Address(cibles.pop())
    if any(adresse in ipaddress.ip_network(plage) for plage in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        return str(adresse)


def acces_local(t, restreint):
    s = _simple(t).strip(" .!?,")
    if not re.search(r"\b(?:box|live ?box|light ?box|bbox|freebox|routeur|modem|appareils connectes)\b", s):
        return None
    s = re.sub(r"^(?:jarvis[ ,]+)?(?:est-ce que )?(?:peux-tu |tu peux |pourrais-tu )?(?:me |m')?", "", s)
    page = re.fullmatch(r"(?:ouvre|ouvrir|aller sur|va sur|affiche|afficher|montre|montrer)(?:-moi)? "
                        r"(?:(?:la |l')?(?:page|interface|console)(?: d'administration)? (?:de |du )?)?"
                        r"(?:mon |ma |la |le |notre )?(?P<box>live ?box|light ?box|bbox|freebox|box|routeur|modem)",s)
    liste = re.fullmatch(r"(?:(?:affiche|afficher|donne|donner|montre|montrer|liste|lister)(?:-moi)? |"
                         r"quels sont |connecte-toi a la box et dis-moi quels sont )?(?:la liste de[s]? |les |tous les )?"
                         r"appareils connectes(?: (?:sur|a|au|de) (?:la |ma |mon |notre )?(?:box|live ?box|bbox|freebox|routeur|reseau|wi-fi))?",s)
    if not (page or liste):
        return None
    if restreint:
        return "L'accès aux réglages de la box est réservé au profil adulte."
    if liste:
        if operateur() == "free" or "freebox" in s:
            import jarvis_freebox
            return jarvis_freebox.commande("quels appareils sont connectés à la freebox") or "Relie d'abord la Freebox à Jarvis."
        try:                                         # 2.19 : la box donne elle-même la liste (jarvis_box_locale)
            import jarvis_box_locale
            lue = jarvis_box_locale.commande("appareils connectes", operateur())
            if lue:
                return lue
        except Exception as erreur:
            print("Box (lecture locale) :", type(erreur).__name__)
        return "Je ne peux pas confirmer la liste depuis ce PC. Dis « ouvre la page du routeur » puis consulte les appareils connectés."
    cible = page["box"].replace(" ","")
    attendu = {"lightbox":"orange","livebox":"orange","bbox":"bouygues","freebox":"free"}.get(cible)
    if attendu and operateur()!=attendu:
        return "Je ne peux pas identifier cette box avec certitude. Tu peux demander la page du routeur actuel."
    try:
        ip = _passerelle_locale()
        if ip:
            import jarvis_web
            jarvis_web.ouvrir_devant("http://"+ip+"/")
            return "J'ai demandé au navigateur d'ouvrir la passerelle locale. Vérifie que c'est bien ta box."
    except Exception:
        return "Je n'ai pas pu ouvrir la page du routeur."
    return "Je ne trouve pas de passerelle locale unique pour ouvrir la page du routeur."


def commande(t, annoncer=None, relancer=None, mesure=None, confirmer=None):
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
    if _CHANGE.search(s):
        return "Laquelle as-tu maintenant ? Dis-moi par exemple : j'ai une Livebox, ou j'ai une Freebox."
    if _CAPACITES.search(s):
        return capacites(operateur())
    if _PANNE.search(s) and relancer and not _DEBIT.search(s):
        return relancer("est-ce qu'internet marche")      # ce que le PC peut vérifier lui-même, quelle que soit la box
    liste = bool(_LISTE_APPAREILS.search(s)) and not _RESERVE_FREEBOX.search(s)
    reserve = bool(_RESERVE_FREEBOX.search(s) or liste) and not _PILOTABLE.search(s) and not re.search(r"\bfreebox\b", s)
    # Ne pas rechercher le fournisseur pour une commande sans rapport avec la box.
    if not _DEBIT.search(s) and not (_BOX.search(s) and _ACTION_BOX.search(s)) and not reserve:
        return None
    cle = operateur()
    reserve = reserve and not (_BOX.search(s) and _ACTION_BOX.search(s)) and not _DEBIT.search(s)
    if reserve and cle not in ("orange", "sfr", "bouygues"):
        if not cle and not re.search(r"\binvites?\b|\bcode wi-?fi\b", s) and not _freebox_reliee():
            return _sans_box_connue()                     # retours 2.16 : ni Freebox reliée ni opérateur connu
        if liste and relancer:                            # la formulation que la Freebox comprend
            return relancer("quels appareils sont connectés à la freebox")
        return None                                       # Freebox ou opérateur inconnu : comme avant
    nommee = _BOX_NOMMEE.search(s)
    nommee = _DIT.get(nommee.group("quoi"), "") if nommee else ""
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
    if (not _BOX.search(s) or not _ACTION_BOX.search(s)) and not reserve:
        return None
    if nommee and nommee != "free" and not cle:
        # 2.17 : « redémarre la Livebox » sans opérateur connu (partait à la Freebox) ; rien n'est retenu
        _noter(nommee)
        return (f"Je ne sais pas encore piloter {NOMS[nommee]}, pour l'instant je ne pilote que la Freebox. "
                "Je peux quand même tester le débit : il suffit de me demander « teste le débit ».")
    if cle == "free" and not nommee and re.search(r"\b(?:redemarre\w*|relance\w*|reinitialise\w*|eteins|rallume)\b", s) \
            and re.search(r"\b(?:la|ma|notre|le|mon) (?:box|boxe|routeur|modem)\b", s):
        return "Je ne sais pas redémarrer ni éteindre la Freebox. Je n'ai rien changé."    # partait à l'IA
    if cle == "free" or (not cle and parle_de_freebox):
        if not parle_de_freebox and relancer:            # « connecte-toi à la box » : chez Free, la box est la Freebox
            return relancer(re.sub(r"\b(?:la |ma |notre )?(?:box|boxe|routeur|modem)\b", "la freebox", s, count=1))
        return None
    if not cle:
        # 2.17 : opérateur inconnu (pas d'Internet, VPN, 4G…) : « redémarre la box » partait à l'IA ; Jarvis demande laquelle.
        # Seulement pour les actions qu'aucun autre module ne prend : « connecte-toi à la box », les appareils connectés…
        # restent à la Freebox comme avant (essai_rapports_0412_soir).
        if re.search(r"\b(?:la|le|ma|mon|notre) (?:box|boxe|routeur|modem)\b", s) \
                and re.search(r"\b(?:redemarre\w*|relance\w*|reinitialise\w*|eteins|allume)\b", s):
            return ("Je ne sais pas encore quelle box tu as. Dis-moi laquelle, par exemple : j'ai une Livebox, ou j'ai une "
                    "Freebox.")
        if (_RESERVE_FREEBOX.search(s) or liste) and not _PILOTABLE.search(s) \
                and not re.search(r"\binvites?\b|\bcode wi-?fi\b", s) and not _freebox_reliee():
            return _sans_box_connue()                     # retours 2.16 : « combien d'appareils sont connectés à la box »
        return None                                       # opérateur inconnu : comme avant
    if parle_de_freebox and cle != "free":
        return (f"D'après ta connexion, tu as {NOMS[cle]}, pas une Freebox. Si je me trompe, dis-moi : j'ai une Freebox.")
    try:                                             # 2.19 : box SFR, Livebox, Bbox : état, appareils, redémarrage, guide
        import jarvis_box_locale
        lue = jarvis_box_locale.commande(s, cle, confirmer)
        if lue:
            return lue
    except Exception as erreur:
        print("Box (lecture locale) :", type(erreur).__name__)
    _noter(cle)
    return (f"Tu as {NOMS[cle]} : je ne sais pas encore la piloter, pour l'instant je ne pilote que la Freebox. "
            "Je peux quand même tester le débit : il suffit de me demander « teste le débit ».")
