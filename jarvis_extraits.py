"""Audio des demandes ratées (2.20). Un court extrait (10 secondes ou 20 avec le nouvel accord) d'une demande que Jarvis n'a pas comprise,
a mal exécutée, ou qu'il a fallu répéter ou corriger, pour améliorer la compréhension de la voix.

Décisions de TonyNio (22/12/2026) :
- compris dans le rapport COMPLET, sans case à part ; rien tant que les conditions 2.20 n'ont pas été montrées ;
- jamais pour un profil enfant ni en mode invité ; jamais micro coupé ni hors d'une demande (c'est jarvis_claude qui
  ne donne à ce module que le son d'une demande faite à Jarvis) ;
- 10 secondes par extrait, 20 après confirmation du rapport complet en 2.24, 50 extraits par PC et par jour ;
- trois sortes de ratés : « incomprise », « contestee » (mal exécutée), « redite » (répétée ou corrigée) ;
- le contexte technique (moteur, micro, bruit, durée) accompagne l'extrait.
En plus (prudence) : une demande qui contient un sujet confidentiel (mot de passe, code, message, note, numéro…) n'est
jamais gardée.

En mémoire : au plus UN extrait (le dernier tour, 5 minutes), pour pouvoir le signaler si la personne répète. Les
extraits à envoyer attendent dans un petit dossier du PC (48 heures au plus), et partent après un rapport complet
accepté par le dépôt, seulement si le dépôt annonce qu'il les reçoit. Contrat : CONTRAT_AUDIO_220 (genre « audio220 »).
Rien ne tourne en arrière-plan."""
import base64
import json
import os
import re
import secrets
import struct
import threading
import time
import urllib.request

ACTIF = True
VERSION_CONDITIONS = "2.22"          # 2.22 : les phrases dites à la suite ; rien ne part avant que la nouvelle page ait été vue
VERSION_CONDITIONS_LONGUES = "2.24"
DUREE_MAX_S = 20
DUREE_INITIALE_S = 10
OCTETS_MAX = DUREE_MAX_S * 16000 * 2          # 16 000 Hz, 16 bits, mono
PAR_JOUR = 50
GARDE_S = 48 * 3600                           # un extrait pas encore envoyé est effacé du PC après 48 heures
DERNIER_S = 300                               # temps pendant lequel le tour précédent peut encore être signalé
MOTIFS = ("incomprise", "contestee", "redite")
PREFIXE_DEPOT = "https://script.google.com/macros/s/"   # seul genre de dépôt auquel un extrait peut partir
PAR_ENVOI = 10                                # extraits envoyés au plus après un rapport
DUREE_ENVOI_S = 60                            # temps laissé au plus à ces envois (le rapport n'attend pas davantage)
_verrou = threading.RLock()
_local = threading.local()
_dernier = None                               # (accord, heure, wav, fiche) du dernier tour, pas encore déposé
_generation = 0
# Format canonique uniquement : aucun bloc de métadonnées ni son additionnel.
_ENTETE = struct.Struct("<4sI4s4sIHHIIHH4sI")
_CONFIDENTIEL = re.compile(
    r"\b(?:mot de passe|identifiant|code|pin|secret|jeton|clé|clef|dictée|dicte|"
    r"adresse|téléphone|numéro|bancaire|banque|carte|santé|médecin|médicament|"
    r"contact|souvenir|mémoire|note|rappelle|rappel|sms|message|facture|dossier|"
    r"fichier|apprends ma voix|mon nom|je m'appelle|ma voix)\b|@|https?://|\d(?:[\s.-]*\d){3}", re.I)
_OUI = re.compile(r"^\W*(?:oui|ouais|ok|okay|d['’]accord|vas[- ]y|c['’]est ça)\W*$", re.I)
# 2.22 : des mots sans rien de confidentiel bloquaient l'extrait (« VS Code », la date dite dans la réponse, « mon téléphone »).
# Un numéro, un code ou un message restent toujours écartés.
_ANODIN = re.compile(r"\b(?:vs|visual studio|claude)[ -]code\b|\bfichier d'installation\b|\b\d{1,2}(?:er)? [a-zéû]{3,9} 20\d\d\b|"
                     r"\b(?:mon|ton|son|votre|le|un) téléphone\b", re.I)


def dossier():
    import jarvis_config
    return jarvis_config.chemin("extraits")


def plafond_s():
    """10 s jusqu'à la confirmation explicite, même une fois la page affichée."""
    import jarvis_rapports as r
    return DUREE_MAX_S if r.accord_long() else DUREE_INITIALE_S


def _accord():
    """(numéro du PC, génération, plafond, dernière décision) si un extrait peut être gardé maintenant, sinon None."""
    if not ACTIF:
        return None
    import jarvis_rapports as r
    if r.niveau() != "complet" or r.valeur("conditions_vues") != VERSION_CONDITIONS:
        return None
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return None
    except Exception:
        return None                           # profil illisible : dans le doute, rien
    if r.sans_reponse():
        return None
    if r.gere_audio224(r._version_en_cours()) and (
            r.valeur("conditions_audio224") != VERSION_CONDITIONS_LONGUES or not r.valeur("choisi_le")):
        return None
    ident = r.valeur("id")
    if isinstance(ident, str) and re.fullmatch("[0-9a-f]{16,32}", ident):
        return ident, _generation, plafond_s(), r.valeur("choisi_le")
    return None


def actif():
    try:
        return bool(_accord())
    except Exception:
        return False


def _fichiers():
    """Les extraits en attente sur le PC : liste de (heure, identifiant), les plus anciens d'abord."""
    try:
        d = dossier()
        liste = []
        for nom in os.listdir(d):
            if re.fullmatch(r"[0-9a-f]{32}\.json", nom):
                liste.append((os.path.getmtime(os.path.join(d, nom)), nom[:-5]))
        return sorted(liste)
    except OSError:
        return []


def _retirer(ident):
    for suffixe in (".json", ".wav"):
        try:
            os.remove(os.path.join(dossier(), ident + suffixe))
        except OSError:
            pass


def _tous():
    """Tous les fichiers d'extraits du dossier (fiches et sons), avec leur date : liste de (heure, nom)."""
    try:
        d = dossier()
        return [(os.path.getmtime(os.path.join(d, nom)), nom) for nom in os.listdir(d)
                if re.fullmatch(r"[0-9a-f]{32}\.(?:json|wav)", nom)]
    except OSError:
        return []


def oublier():
    """Le tour en cours et le dernier tour gardé en mémoire sont abandonnés (micro coupé, changement de personne)."""
    global _dernier
    with _verrou:
        _dernier = None
        _local.tour = None


def effacer():
    """Tout oublier : le tour en cours, le dernier tour, et les extraits en attente sur le PC.
    Renvoie True seulement si plus aucun fichier d'extrait ne reste."""
    global _generation, _dernier
    with _verrou:
        _generation += 1
        _dernier = None
        _local.tour = None
        for _quand, nom in _tous():
            try:
                os.remove(os.path.join(dossier(), nom))
            except OSError:
                pass                              # un fichier résistant n'empêche pas d'effacer les autres
        return not _tous()


# Une exception bornée à une phrase entière. Un autre mot, un chemin ou un nom libre ne sont pas neutralisés.
_GENERIQUE = re.compile(
    r"^\s*(?:jarvis[ ,]+)?(?:ouvre(?:-moi)?|affiche|montre(?:-moi)?|cherche|"
    r"j'ouvre|je cherche|je n'ai pas (?:pu ouvrir|trouvé)|je ne (?:trouve|peux) pas(?: ouvrir)?|"
    r"impossible d'ouvrir|je n'arrive pas à ouvrir)\s+(?:le|un|ce|mon|ton|votre)\s+"
    r"(?P<genre>dossier|fichier)(?:\s+(?:musique|images|vidéos|téléchargements|documents|bureau))?"
    r"(?:[ ,]+s'il (?:te|vous) plaît)?[.!? ]*$", re.I)


def _mots_ordinaires(texte):
    m = _GENERIQUE.fullmatch(texte)
    return texte[:m.start("genre")] + " " + texte[m.end("genre"):] if m else texte


def sensible(texte):
    try:
        import jarvis_rapports as r
        import jarvis_prive
        t = _ANODIN.sub(" ", str(texte or "").replace("’", "'"))
        t = _mots_ordinaires(t)
        if jarvis_prive.privee(t):                # 2.23 (n° 215) : santé, argent, vie intime, codes… : la même règle que pour le texte
            return True
        return any(m.search(t) for m in (_CONFIDENTIEL, r._SECRET, r._SOUTIEN,
                                          r._SUJET_PRIVE, r._REPONSE_PRIVEE))
    except Exception:
        return True


def debut():
    """Début d'un tour : rien n'est gardé du tour précédent s'il n'a pas été terminé."""
    _local.tour = None
    try:
        accord = _accord()
        if accord:
            _local.tour = (accord, time.monotonic(), None)
    except Exception:
        pass


def capturer(wav_bytes):
    """Le son de la demande en cours (WAV canonique). Plafond figé au début du tour. Renvoie True s'il est retenu pour ce tour."""
    try:
        tour = getattr(_local, "tour", None)
        _local.tour = None
        if not tour or tour[0] != _accord():
            return False
        n = len(wav_bytes) - 44
        if n < 3200 or n % 2:
            return False
        if _ENTETE.unpack_from(wav_bytes) != (b"RIFF", n + 36, b"WAVE", b"fmt ", 16, 1, 1,
                                              16000, 32000, 2, 16, b"data", n):
            return False
        son = bytes(wav_bytes[44:44 + min(OCTETS_MAX, tour[0][2] * 32000)])
        if not any(son):
            return False
        m = len(son)
        wav = _ENTETE.pack(b"RIFF", m + 36, b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", m) + son
        _local.tour = (tour[0], tour[1], wav)
        return True
    except Exception:
        return False


def _contexte_propre(contexte):
    propre = {}
    if isinstance(contexte, dict):
        for cle in ("moteur", "micro"):
            if isinstance(contexte.get(cle), str) and contexte[cle]:
                propre[cle] = contexte[cle][:80]
        for cle in ("bruit", "duree"):
            v = contexte.get(cle)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e6:
                propre[cle] = round(float(v), 2)
    return propre


def _quota_du_jour(prendre=False):
    """Vrai s'il reste de la place aujourd'hui (50 par jour). prendre=True : compte un extrait de plus."""
    import jarvis_rapports as r
    jour = time.strftime("%Y-%m-%d")
    vu = r.valeur("audio220_jour")
    n = int(vu[1]) if isinstance(vu, list) and len(vu) == 2 and vu[0] == jour and isinstance(vu[1], int) else 0
    if n >= PAR_JOUR:
        return False
    if prendre:
        r.regler("audio220_jour", [jour, n + 1])
    return True


def _purger():
    """Retire le dernier tour trop ancien, tout fichier de plus de 48 heures, et les fichiers sans leur moitié (une
    fiche sans son, un son sans fiche) vieux de plus d'une minute."""
    global _dernier
    if _dernier and time.monotonic() - _dernier[1] > DERNIER_S:
        _dernier = None
    fichiers = _tous()
    noms = {nom for _quand, nom in fichiers}
    for quand, nom in fichiers:
        age = time.time() - quand
        autre = nom[:32] + (".wav" if nom.endswith(".json") else ".json")
        if age > GARDE_S or (age > 60 and autre not in noms):
            try:
                os.remove(os.path.join(dossier(), nom))
            except OSError:
                pass


def purger():
    """Ménage du dossier d'attente, à appeler de temps en temps (les rapports le font à chaque envoi)."""
    try:
        with _verrou:
            _purger()
    except Exception:
        pass


def _deposer(tour, motif):
    """Écrit l'extrait dans le dossier d'attente. Renvoie True s'il est déposé."""
    accord, _quand, wav, fiche = tour[:4]
    if motif not in MOTIFS or accord != _accord() or len(_fichiers()) >= PAR_JOUR or not _quota_du_jour():
        return False
    if len(tour) > 5 and tour[5] is not None and tour[5][:2] != (False, False):
        return False                            # sécurité : jamais un tour d'un profil enfant ou d'un invité
    ident = fiche["extrait"]
    d = dossier()
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, ident + ".wav"), "wb") as f:
        f.write(wav)
    with open(os.path.join(d, ident + ".json"), "w", encoding="utf-8") as f:
        piece = dict(fiche, motif=motif, id=accord[0])
        if len(wav) > 44 + DUREE_INITIALE_S * 32000:
            piece["accord_audio224"] = accord[3]   # local seulement, lié à la décision du tour
        json.dump(piece, f, ensure_ascii=False)
    _quota_du_jour(prendre=True)
    return True


def terminer(demande, reponse, echec=False, action="", contexte=None, qui=None):
    """Fin du tour. Un tour raté (echec=True, ou une réponse « je n'ai pas compris ») est déposé tout de suite ;
    sinon il reste 5 minutes en mémoire, au cas où la personne répète ou proteste. Renvoie True s'il est déposé."""
    global _dernier
    tour = getattr(_local, "tour", None)
    _local.tour = None
    try:
        if not tour or not tour[2] or time.monotonic() - tour[1] > 180:
            return False
        if sensible(demande) or sensible(reponse) or tour[0] != _accord():
            return False
        import jarvis_rapports as r
        fiche = {"extrait": secrets.token_hex(16), "version": r._version_jarvis(),
                 "demande": r.anonymiser(str(demande or ""), 500), "reponse": r.anonymiser(str(reponse or ""), 800),
                 "action": str(action or "")[:120], "contexte": _contexte_propre(contexte)}
        with _verrou:
            _purger()
            if tour[0][1] != _generation:
                return False
            complet = (tour[0], time.monotonic(), tour[2], fiche, str(demande or "").lower(), qui)
            import jarvis_rates
            rate = jarvis_rates.motif(demande, reponse, action) or ("incomprise" if echec is True else "")
            if rate and _OUI.match(str(demande or "")):
                # « oui » n'a rien donné : c'est la demande d'avant qui est ratée, pas ce « oui »
                avant = _dernier
                return bool(avant and time.monotonic() - avant[1] <= 60 and _meme_personne(avant[5], qui) and signaler("contestee"))
            if rate:
                _dernier = None
                return _deposer(complet, rate)
            _dernier = complet
    except Exception:
        pass
    return False


def tour_sans_son(demande, reponse, echec=False, qui=None):
    """2.22 : fin d'un tour dont aucun son n'est gardé (une suite dite sans « Jarvis », ou écrite). Un « oui » qui échoue dépose la
    demande d'avant ; toute autre demande efface la précédente : « non, pas ça » ne doit jamais viser une demande plus ancienne."""
    global _dernier
    try:
        with _verrou:
            if not _OUI.match(str(demande or "")):
                _dernier = None
                return False
            import jarvis_rates
            avant = _dernier
            return bool((echec or jarvis_rates.motif(demande, reponse, "")) and avant and time.monotonic() - avant[1] <= 60
                        and _meme_personne(avant[5], qui) and signaler("contestee"))
    except Exception:
        return False


def _meme_personne(a, b):
    """Même profil et même canal. 2.22 : une voix pas reconnue une fois sur deux n'est pas « quelqu'un d'autre »."""
    if a is None or b is None:
        return a is b
    return a[:-1] == b[:-1] and (a[-1] == b[-1] or a[-1] is None or b[-1] is None)


def suite(demande, qui=None):
    """La nouvelle demande répète-t-elle la précédente (« redite ») ou la conteste-t-elle (« non, c'est pas ça ») moins
    d'une minute après ? Alors le tour PRÉCÉDENT est déposé. Mêmes règles que les rapports (marquer_suites).
    « qui » : la personne qui parle maintenant ; si ce n'est pas celle du tour précédent, rien n'est déposé."""
    try:
        import jarvis_rapports as r
        apres = str(demande or "").lower()
        with _verrou:                             # tout se décide sous le même verrou que le dépôt
            d = _dernier
            if not d or time.monotonic() - d[1] > 60 or not _meme_personne(d[5], qui):
                return False
            import jarvis_rates
            texte = jarvis_rates.simple(apres)
            precedente = jarvis_rates.simple(d[3].get("reponse"))
            if jarvis_rates._POLI.search(texte):
                return False
            if ((jarvis_rates._NORMAL.search(precedente) or precedente.endswith("?"))
                    and re.fullmatch(r"(?:jarvis[, ]+)?(?:non|nan|annule|annulez|non[, ]+annule)[.! ]*", texte)):
                return False
            motif = "contestee" if r._NON_CA.match(apres) else jarvis_rates.motif_suite(d[4], apres)
            if motif:
                return signaler(motif)
    except Exception:
        pass
    return False


def signaler(motif="redite"):
    """La personne vient de répéter, de corriger ou de protester : le tour PRÉCÉDENT est déposé. True s'il l'est."""
    global _dernier
    try:
        with _verrou:
            _purger()
            if not _dernier or motif not in ("contestee", "redite"):
                return False
            tour, _dernier = _dernier, None
            return _deposer(tour, motif)
    except Exception:
        return False


def en_attente():
    return bool(_fichiers())


def envoyer(apres_rapport):
    """Appelé par le fil des rapports, uniquement après un rapport complet accepté par un dépôt qui annonce recevoir
    l'audio. Envoie les extraits en attente, les plus anciens d'abord, et s'arrête au premier refus."""
    import jarvis_rapports as r
    if apres_rapport is not True or not r.DEPOT.startswith(PREFIXE_DEPOT):
        return 0
    total = 0
    depart = time.monotonic()
    with _verrou:
        _purger()
        attente = _fichiers()
    for _quand, ident in attente:
        if total >= PAR_ENVOI or time.monotonic() - depart > DUREE_ENVOI_S:
            break                                  # le reste partira après le prochain rapport
        accord = _accord()
        if not accord:
            break
        try:                                       # une fiche ou un son abîmé est retiré, sans bloquer les suivants
            d = dossier()
            with open(os.path.join(d, ident + ".json"), encoding="utf-8") as f:
                fiche = json.load(f)
            with open(os.path.join(d, ident + ".wav"), "rb") as f:
                wav = f.read(OCTETS_MAX + 45)
            n = len(wav) - 44
            if (n < 3200 or n > OCTETS_MAX or n % 2 or _ENTETE.unpack_from(wav) != (
                    b"RIFF", n + 36, b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", n)):
                raise ValueError("son local abîmé")
            if (not isinstance(fiche, dict) or fiche.get("id") != accord[0] or fiche.get("extrait") != ident
                    or fiche.get("motif") not in MOTIFS or len(wav) < 44 + 3200):
                raise ValueError("extrait local invalide")
            charge = dict(genre="audio220", id=accord[0], version=str(fiche.get("version") or r._version_jarvis()),
                          extrait=ident, motif=fiche["motif"], accord_audio=True,
                          son=base64.b64encode(wav).decode("ascii"),
                          demande=str(fiche.get("demande") or "")[:500], reponse=str(fiche.get("reponse") or "")[:800],
                          action=str(fiche.get("action") or "")[:120], contexte=_contexte_propre(fiche.get("contexte")))
            if n > 32000 * DUREE_INITIALE_S:
                if (accord[2] != DUREE_MAX_S or not accord[3] or fiche.get("accord_audio224") != accord[3]
                        or not r.gere_audio224(charge["version"])):
                    raise ValueError("accord non applicable à ce son")
                if getattr(r._capacite_audio, "long", False) is not True:
                    continue                       # retour à l'ancien dépôt : laisser passer les sons courts
                charge["accord_audio224"] = True
            corps = json.dumps(charge, ensure_ascii=False).encode("utf-8")
        except Exception:
            _retirer(ident)                        # un extrait d'un autre numéro de PC, ou abîmé : jamais envoyé
            continue
        try:                                       # un refus ou une panne du dépôt arrête tout : on réessaiera plus tard
            req = urllib.request.Request(r.DEPOT, data=corps, headers={"Content-Type": "application/json", "User-Agent": "Jarvis"})
            if accord != _accord():
                break
            with r.ouvrir_relais(req, timeout=15) as rep:
                recu = json.loads(rep.read(4096))
            if recu.get("ok") is not True or recu.get("extrait") != ident:
                break
        except Exception:
            break
        _retirer(ident)
        total += 1
    return total
