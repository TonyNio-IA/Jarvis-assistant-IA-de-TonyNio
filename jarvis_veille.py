# -*- coding: utf-8 -*-
"""
JARVIS - la veille d'un sujet (1.85, décidé avec Tonynio le 01/12/2026).

« Surveille les prix des PS5 pour moi » : Jarvis regarde de temps en temps les actualités d'Internet sur ce sujet
(Google Actualités, en lecture seule : titres et noms des journaux, rien d'autre) et te dit s'il y a du nouveau.
- ÉTEINTE PAR DÉFAUT : on l'allume dans les Réglages (Alertes), pour chaque profil séparément.
- 5 sujets au plus par profil.
- Jamais en pleine phrase : le nouveau est dit à ta prochaine demande (après la réponse de Jarvis), en une ou deux phrases.
- Jamais en mode enfant ni invité, jamais pendant les heures calmes.
- Jarvis ne dit que ce que les journaux ont publié : le titre et le nom du journal, jamais un détail inventé.
À la voix :
  « surveille les prix des PS5 pour moi »   « fais une veille sur la fusée Starship »   « tiens-moi au courant de GTA 6 »
  « quels sujets surveilles-tu ? »   « y a-t-il du nouveau sur ma veille ? »   « arrête la veille sur GTA 6 »
"""
import datetime
import email.utils
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import jarvis_config
import jarvis_donnees
import jarvis_routines as R

FICHIER = jarvis_config.chemin("veille.json")
ACTIF_AFFICHE = False            # valeur montrée dans les Réglages (le vrai état est par profil, dans veille.json)
MAX_SUJETS = 5
MAX_TITRES_DITS = 2
INTERVALLE_S = 2 * 3600          # un coup d'œil toutes les deux heures
PREMIER_COUP_S = 180
FRAICHEUR_J = 3                  # les articles plus vieux que ça ne sont pas du nouveau
MAX_VUS = 200
ADRESSE = "https://news.google.com/rss/search?"
AGENT = "Mozilla/5.0 (Jarvis veille)"
lecteur = None                   # essais : fonction(sujet) -> [{"titre", "source", "date": timestamp ou None}]
maintenant = None                # essais : fonction() -> timestamp
_verrou = threading.RLock()
_etat = {"lance": False}
_a_dire = []                     # [(profil, texte)] prêts à être dits à la prochaine demande

_PC = re.compile(r"\b(?:pc|ordinateur|ordi|batterie|processeur|cpu|ram|memoire|disque|temperature|reseau|wifi|internet|connexion|"
                 r"jarvis|camera|maison|bebe|enfants?|four|minuteur|telechargements?|imprimante|micro|ecran)\b")
_AJOUT = re.compile(r"\b(?:surveille|surveiller|garde un oeil sur|fais(?: moi)? (?:une |la |ma )?veille (?:sur|de|du|des|d')|"
                    r"tiens moi au courant (?:de|du|des|d'|sur)|tenir au courant (?:de|du|des|d'|sur)|suis l'actualite (?:de|du|des|d'|sur)|"
                    r"suis les actualites (?:de|du|des|d'|sur)|mets en veille le sujet|ajoute .{1,60} a ma veille)\b")
_RETRAIT = re.compile(r"\b(?:arrete|arreter|retire|retirer|enleve|enlever|supprime|supprimer|annule|annuler|stoppe|plus de)\b")
_LISTE = re.compile(r"\b(?:quels?|quelles?|liste|dis moi|montre|donne)\b.*\b(?:sujets?|veille|surveilles?)\b|"
                    r"\bque (?:surveilles|suis) tu\b|\bmes veilles\b|\bqu'est ce que tu surveilles\b")
_NOUVEAU = re.compile(r"\b(?:du nouveau|des nouveautes|quoi de neuf|rien de nouveau|un nouveau)\b.*\b(?:veille|sujets?)\b|"
                      r"\bma veille\b.*\b(?:nouveau|nouveautes|quoi de neuf)\b|\b(?:fais|lance) (?:le |un )?point (?:de|sur) ma veille\b")
_OUI = re.compile(r"^(?:oui|ouais|ok|d'accord|vas y|c'est bon|parfait|bien sur)\b")


# ---------- le fichier (par profil) ----------

def _now():
    return float(maintenant()) if maintenant else time.time()


def _lire():
    d = jarvis_donnees.lire_json(FICHIER, signaler=False)
    return d if isinstance(d, dict) else {}


def _ecrire(d):
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER, d)


def _cle(profil=None):
    return (R._profil() if profil is None else profil) or "_"


def _donnees(profil=None):
    d = _lire().get(_cle(profil))
    return d if isinstance(d, dict) else {}


def _modifier(profil, fonction):
    with _verrou:
        d = _lire()
        p = d.setdefault(_cle(profil), {})
        fonction(p)
        _ecrire(d)


def actif(profil=None):
    return bool(_donnees(profil).get("actif"))


def regler_actif(valeur, profil=None):
    global ACTIF_AFFICHE
    _modifier(profil, lambda p: p.__setitem__("actif", bool(valeur)))
    ACTIF_AFFICHE = bool(valeur)


def actualiser_affichage():
    global ACTIF_AFFICHE
    ACTIF_AFFICHE = actif()


def sujets(profil=None):
    s = _donnees(profil).get("sujets")
    return s if isinstance(s, dict) else {}


def ajouter(profil, nom):
    cle = R._n(nom)

    def f(p):
        p.setdefault("sujets", {})[cle] = {"nom": nom, "vus": [], "amorce": False}
    _modifier(profil, f)
    return cle


def retirer(profil, cle):
    avant = sujets(profil).get(cle)
    _modifier(profil, lambda p: p.get("sujets", {}).pop(cle, None))
    if avant:
        with _verrou:
            _a_dire[:] = [(pr, t) for pr, t in _a_dire if not (pr == _cle(profil) and f"« {avant['nom']} »" in t)]
    return avant


# ---------- lire les actualités ----------

def _titre_propre(titre, source):
    titre = re.sub(r"\s+", " ", (titre or "")).strip()
    if source and titre.endswith(" - " + source):
        titre = titre[: -len(source) - 3].strip()
    return titre


def lire_flux(octets):
    """Les articles d'un flux RSS de Google Actualités : [{"titre", "source", "date"}]."""
    racine = ET.fromstring(octets)
    articles = []
    for item in racine.iter("item"):
        source = (item.findtext("source") or "").strip()
        titre = _titre_propre(item.findtext("title"), source)
        date = None
        try:
            date = email.utils.parsedate_to_datetime(item.findtext("pubDate")).timestamp()
        except Exception:
            pass
        if titre:
            articles.append({"titre": titre, "source": source, "date": date})
    return articles


def actualites(sujet):
    """Les actualités du sujet (les plus récentes d'abord). Lève une exception sans Internet."""
    if lecteur:
        return lecteur(sujet)
    adresse = ADRESSE + urllib.parse.urlencode({"q": sujet + " when:3d", "hl": "fr", "gl": "FR", "ceid": "FR:fr"})
    requete = urllib.request.Request(adresse, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=10) as r:
        articles = lire_flux(r.read(600000))
    articles.sort(key=lambda a: a["date"] or 0, reverse=True)
    return articles


def _empreinte(titre):
    return hashlib.sha1(R._n(titre).encode("utf-8")).hexdigest()[:12]


def _coup_d_oeil(profil, cle):
    """Regarde un sujet : renvoie la liste des articles nouveaux (titre, source). Le premier regard ne fait que noter."""
    v = sujets(profil).get(cle)
    if not v:
        return []
    articles = actualites(v["nom"])
    limite = _now() - FRAICHEUR_J * 86400
    vus = set(v.get("vus") or [])
    nouveaux, tous = [], []
    for a in articles:
        e = _empreinte(a["titre"])
        tous.append(e)
        if e in vus or (a.get("date") and a["date"] < limite):
            continue
        nouveaux.append(a)
    if not v.get("amorce"):                      # premier regard : on retient ce qui existe déjà, sans le dire
        nouveaux = []

    def f(p):
        s = p["sujets"][cle]
        s["vus"] = (list(vus) + [e for e in tous if e not in vus])[-MAX_VUS:]
        s["amorce"] = True
        s["dernier"] = _now()
    _modifier(profil, f)
    return nouveaux


def _phrase(nom, articles):
    morceaux = []
    for a in articles[:MAX_TITRES_DITS]:
        morceaux.append(a["titre"] + (f" ({a['source']})" if a.get("source") else ""))
    reste = len(articles) - MAX_TITRES_DITS
    texte = f"Du nouveau sur « {nom} » : " + " ; ".join(morceaux) + "."
    if reste > 0:
        texte += f" Et {reste} autre{'s' if reste > 1 else ''} article{'s' if reste > 1 else ''}."
    return texte


# ---------- le contexte ----------

def _contexte_ok():
    try:
        import jarvis_enfant
        import jarvis_extras
        return not (jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _heures_calmes():
    try:
        import jarvis_voix
        return bool(jarvis_voix.mode_nuit())
    except Exception:
        return False


def un_tour(profil=None, contexte_ok=None, calmes=None):
    """Regarde tous les sujets du profil. Renvoie la liste des sujets où il y a du nouveau."""
    profil = R._profil() if profil is None else profil
    if not actif(profil) or not (contexte_ok() if contexte_ok else _contexte_ok()):
        return []
    if calmes() if calmes else _heures_calmes():
        return []
    trouves = []
    for cle, v in list(sujets(profil).items()):
        try:
            nouveaux = _coup_d_oeil(profil, cle)
        except Exception as erreur:              # pas d'Internet, flux illisible : on réessaiera plus tard
            print("Veille :", type(erreur).__name__)
            continue
        if nouveaux:
            with _verrou:
                _a_dire.append((_cle(profil), _phrase(v["nom"], nouveaux)))
            trouves.append(cle)
    return trouves


def a_dire(profil=None):
    """Le nouveau à dire maintenant (une fois), ou None. À appeler après une réponse de Jarvis."""
    try:                                     # 2.04 : en mode jeu, rien de spontané (gardé pour la fin)
        import jarvis_mode_jeu
        if jarvis_mode_jeu.actif():
            return None
    except Exception:
        pass
    if not _contexte_ok():
        return None
    cle = _cle(profil)
    with _verrou:
        for i, (pr, texte) in enumerate(_a_dire):
            if pr == cle and actif(profil):
                del _a_dire[i]
                return texte
    return None


def surveiller():
    if _etat["lance"]:
        return
    _etat["lance"] = True
    actualiser_affichage()

    def boucle():
        time.sleep(PREMIER_COUP_S)
        while True:
            try:
                un_tour()
            except Exception as erreur:
                print("Veille :", type(erreur).__name__, erreur)
            time.sleep(INTERVALLE_S)
    threading.Thread(target=boucle, daemon=True, name="veille").start()


# ---------- la voix ----------

def _nettoyer_sujet(n):
    m = _AJOUT.search(n)
    reste = n[m.end():] if m else n
    reste = re.sub(r"\b(?:pour moi|s'il te plait|stp|en continu|tous les jours|regulierement|le sujet|sur le sujet)\b", " ", reste)
    reste = re.sub(r"^\s*(?:le |la |les |l'|un |une |des |du |de |d')+", "", reste.strip())
    reste = re.sub(r"^(?:actualites?|actus?|infos?|informations|nouvelles) (?:sur |de |du |des |d'|autour de )(?:le |la |les |l')?(?=\S{3})", "", reste)      # 2.23
    return re.sub(r"\s+", " ", reste).strip(" '")


def commande(t, enfant=False, invite=False):
    """La phrase à dire si la demande concerne la veille, sinon None."""
    n = R._n(t)
    if not n or len(n) > 200:
        return None
    profil = R._profil()
    bouton = re.fullmatch(r"(?:jarvis )?(?P<v>active|allume|rallume|reactive|mets|desactive|eteins|coupe|arrete)(?: moi)? (?:la |ma )?veille (?:d'?|de |des |sur les )?(?:l'?)?actualites?", n)
    if bouton:
        if enfant or invite:
            return R._tv("Demande à un adulte pour la veille.", "Demandez à un adulte pour la veille.")
        oui = bouton["v"] in ("active", "allume", "rallume", "reactive", "mets")
        regler_actif(oui, profil)
        return ("La veille d'actualités est allumée. Dis par exemple : surveille l'actualité sur les volcans." if oui
                else "La veille d'actualités est éteinte. Tes sujets sont gardés.")
    liste = _LISTE.search(n) and re.search(r"\b(?:veilles?|sujets?|surveilles?|suis tu)\b", n)
    nouveau = _NOUVEAU.search(n)
    ajout = _AJOUT.search(n)
    retrait = _RETRAIT.search(n) and re.search(r"\bveille\b|\bsurveill\w*\b", n)
    if not (liste or nouveau or ajout or retrait):
        return None
    if ajout and not retrait and _PC.search(n):
        return None                              # « surveille ma batterie » : pas une veille d'actualités
    if enfant or invite:
        return R._tv("Demande à un adulte pour la veille.", "Demandez à un adulte pour la veille.")
    if retrait:
        return _retirer_voix(n, profil)
    if nouveau:
        return _point(profil)
    if liste:
        return _lister(profil)
    if ajout:
        return _ajouter_voix(n, profil)
    return None


def _ajouter_voix(n, profil):
    nom = _nettoyer_sujet(n)
    if len(nom) < 3 or len(nom) > 80:
        return "Quel sujet veux-tu que je surveille ?"
    allumee = not actif(profil)
    if allumee:                                  # 2.23 : la demande est claire : pas besoin d'aller dans les Réglages
        regler_actif(True, profil)
    cle = R._n(nom)
    if cle in sujets(profil):
        return f"Je surveille déjà « {nom} »."
    if len(sujets(profil)) >= MAX_SUJETS:
        return f"Je surveille déjà {MAX_SUJETS} sujets : arrête-en un d'abord."
    ajouter(profil, nom)
    try:
        import jarvis_permissions
        jarvis_permissions.enregistrer_annulation(f"je ne surveille plus « {nom} »", lambda: retirer(profil, cle))
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('annulation non retenue', 'annuler la dernière action', erreur_incident,
                                            "« Annule ça » ne pourra pas défaire cette action : elle n'a pas pu être retenue.")
    threading.Thread(target=_premier_regard, args=(profil, cle), daemon=True).start()
    return ("J'allume la veille d'actualités. " if allumee else "") + (f"C'est noté, je surveille « {nom} » dans les actualités d'Internet. Je te dirai le nouveau à ta prochaine demande, "
            f"jamais en pleine conversation.")


def _premier_regard(profil, cle):
    try:
        _coup_d_oeil(profil, cle)
    except Exception as erreur:
        print("Veille (premier regard) :", type(erreur).__name__)


def _retirer_voix(n, profil):
    s = sujets(profil)
    if re.search(r"\b(?:toute la veille|tous les sujets|toute ma veille|la veille)\s*$", n) and not _trouver(n, s):
        if not s:
            return "Je ne surveille rien."
        for cle in list(s):
            retirer(profil, cle)
        return "J'ai arrêté toute la veille."
    cle = _trouver(n, s)
    if not cle and _PC.search(n):
        return None                              # « arrête de surveiller ma batterie » : pas une veille d'actualités
    if not cle:
        return "Je ne trouve pas ce sujet dans ma veille." if s else "Je ne surveille rien."
    nom = s[cle]["nom"]
    avant = retirer(profil, cle)
    try:
        import jarvis_permissions
        jarvis_permissions.enregistrer_annulation(f"je surveille de nouveau « {nom} »",
                                                  lambda: _modifier(profil, lambda p: p.setdefault("sujets", {}).__setitem__(cle, avant)))
    except Exception as erreur_incident:
        __import__("jarvis_incidents").noter('annulation non retenue', 'annuler la dernière action', erreur_incident,
                                            "« Annule ça » ne pourra pas défaire cette action : elle n'a pas pu être retenue.")
    return f"J'ai arrêté de surveiller « {nom} »."


def _trouver(n, s):
    for cle in sorted(s, key=len, reverse=True):
        if cle and cle in n:
            return cle
    mots = {m for m in n.split() if len(m) > 3}
    for cle in s:
        if mots & set(cle.split()):
            return cle
    return None


def _lister(profil):
    s = sujets(profil)
    if not s:
        return "Je ne surveille aucun sujet pour l'instant." + ("" if actif(profil) else " La veille est éteinte dans les Réglages.")
    texte = "Je surveille : " + " ; ".join(v["nom"] for v in s.values()) + "."
    return texte + ("" if actif(profil) else " Mais la veille est éteinte dans les Réglages.")


def _point(profil):
    if not actif(profil):
        return "La veille est éteinte dans les Réglages."
    if not sujets(profil):
        return "Je ne surveille aucun sujet pour l'instant."
    try:
        un_tour(profil, lambda: True, lambda: False)
    except Exception:
        pass
    textes = []
    while True:                                  # à la demande : tout le nouveau d'un coup
        texte = a_dire(profil)
        if not texte:
            break
        textes.append(texte)
    return " ".join(textes) or "Rien de nouveau sur tes sujets pour le moment."
