# -*- coding: utf-8 -*-
"""2.24 : les télés associées par Home Assistant (Samsung, LG et les autres) : son, sourdine, source, chaîne, pause.

Allumer, éteindre, le volume en pour cent et l'état existaient déjà (jarvis_maison). Mêmes règles ici : profil adulte, télé
explicitement associée, capacité annoncée vérifiée avant tout ordre, aucun ordre dans le doute, aucun renvoi, et une phrase qui
dit ce que Home Assistant a vraiment confirmé. Une télé Android TV déjà associée à Jarvis (jarvis_tele) garde la priorité.
Essayé sur un faux Home Assistant seulement : aucune télé Samsung ou LG réelle."""
import re
import time

import jarvis_maison as M

MARQUES = {"samsung": "Samsung", "lg": "LG"}
_INDICES = {"samsung": re.compile(r"samsung|tizen"), "lg": re.compile(r"(?:^|[^a-z])lg(?:[^a-z]|$)|webos")}
_TELE = r"(?:(?:la |ma |mon |le |une )?(?:tele|television|tv|televiseur)(?: (?P<m1>samsung|lg))?|(?:la |ma )(?P<m2>samsung|lg)(?: tv)?)"
_PIECE = r"(?: (?:du |de la |dans la |dans le |dans l'|de l'|des |de |d')(?P<piece>[a-z0-9' -]+?))?"
_CIBLE = _TELE + _PIECE
_SUR = r"(?: (?:sur|a|de|avec) " + _CIBLE + ")"
_P = M._PREFIXE
_FIN_PAS = re.compile(r" (?:de|d') ?(?P<n>\d{1,2}|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix)(?: (?:crans?|points?|niveaux?))?$")
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}
_SON = re.compile(_P + r"(?P<v>monte[rz]?|augmente[rz]?|hausse[rz]?|baisse[rz]?|diminue[rz]?)(?:[- ]moi)? (?:(?:le |du )?(?:son|volume) (?:de |sur |du )?)?" + _CIBLE + "$")
_MUET = re.compile(_P + r"(?:(?P<coupe>coupe[rz]?) le son (?:de |sur )?" + _CIBLE + r"|mets? " + _CIBLE.replace("?P<m1>", "?P<n1>").replace("?P<m2>", "?P<n2>").replace("?P<piece>", "?P<p2>")
                   + r" en (?:sourdine|muet|mode muet))$")
_REMETS = re.compile(_P + r"(?:remets?|remettre|retablis|reactive[rz]?) le son (?:de |sur )?" + _CIBLE + "$")
_PAUSE = re.compile(_P + r"mets? " + _CIBLE + r" (?:en |sur )pause$")
_LECTURE = re.compile(r"(?=.*\blecture\b)" + _P + r"(?:reprends?|relance[rz]?|remets?) (?:la lecture (?:de |sur ))?" + _CIBLE + "(?: en lecture)?$")
_SOURCE_TELE = re.compile(_P + r"(?:mets?|passe[rz]?|bascule[rz]?) " + _CIBLE + r" (?:sur|en) (?:la source |l'entree |la prise )?(?P<source>[a-z0-9+' -]{1,40})$")
_HDMI = re.compile(_P + r"(?:mets?|passe[rz]?|bascule[rz]?|va)(?:[- ]moi)? (?:sur |en )?(?:la source |l'entree |la prise )?(?P<source>hdmi ?(?:numero )?(?:\d|un|une|deux|trois|quatre))" + _SUR + "?$")
_APPLI = re.compile(_P + r"(?:lance[rz]?|ouvre[rz]?|mets?)(?:[- ]moi)? (?P<source>[a-z0-9+' -]{2,40}?)" + _SUR + "$")
_CHAINE = re.compile(_P + r"(?:mets?|passe[rz]?|zappe[rz]?|change[rz]?)(?:[- ]moi)? (?:sur |pour )?(?:la )?chaine (?:numero )?(?P<n>\d{1,3}|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix)" + _SUR + "?$")
_ZAPPE = re.compile(_P + r"(?:mets? |passe[rz]? (?:a )?)?(?:la )?chaine (?P<sens>suivante|precedente|d'apres|d'avant)" + _SUR + "?$")
_VOLUME_NU = re.compile(_P + r"(?:mets?|mettre|remets|regle[rz]?) (?:le )?(?:volume|son) (?:de |du |sur )?" + _CIBLE + r" (?:a|sur) (?P<n>\d{1,3})$")
_AVEC_MARQUE = re.compile(r"\b(?:tele|television|tv|televiseur) (?:samsung|lg)\b|\b(?:la|ma) (?:samsung|lg)\b")
# Capacités annoncées par Home Assistant (MediaPlayerEntityFeature) ; il suffit d'une de celles qui sont listées
_PEUT = {"volume_up": 4 | 1024, "volume_down": 4 | 1024, "volume_mute": 8, "media_pause": 1, "media_play": 16384, "select_source": 2048,
         "play_media": 512, "media_next_track": 32, "media_previous_track": 16, "turn_on": 128, "turn_off": 256, "volume_set": 4}
_PAS, _PETIT_PAS, _PAS_MAX = 3, 2, 10
_RELIRE = (0.3, 0.5, 0.8)


def _capable(etat, service):
    capacites = etat.get("attributes", {}).get("supported_features")
    return not isinstance(capacites, int) or isinstance(capacites, bool) or bool(capacites & _PEUT[service])


def refus_allumer(etat, alias):
    """La phrase si Home Assistant annonce qu'il ne sait pas allumer cette télé (Samsung et LG : une automatisation est à faire), sinon None."""
    if etat.get("state") != "off" or _capable(etat, "turn_on") or not alias.startswith("tele"):
        return None
    return (f"Home Assistant ne sait pas encore allumer {alias} : il faut y ajouter son réveil par le réseau. Le guide des télés "
            "l'explique en images. Je n'ai rien envoyé.")


def _marque_connue(ident):
    texte = M.normaliser(ident.replace(".", " ").replace("_", " "))
    return next((m for m, motif in _INDICES.items() if motif.search(texte)), None)


def _ailleurs(piece):
    """Vrai si c'est à la télé Android TV ou à l'Apple TV déjà associée de répondre (comme avant)."""
    try:
        import jarvis_appletv
        if not piece and jarvis_appletv.associe():
            return True
    except Exception:
        pass
    try:
        import jarvis_tele
        if not jarvis_tele.associe():
            return False
        if not piece:
            return True
        cle = M.normaliser(piece)
        return any(M.normaliser(str(mot)) == cle for tv in jarvis_tele.teles() for mot in tv.get("mots") or [])
    except Exception:
        return False


def choisir(appareils, marque=None, piece=None):
    """(alias de la télé, phrase). Un seul des deux, ou aucun si la demande n'est pas pour Home Assistant. On ne devine jamais."""
    teles = M._pieces(appareils, "media_player", "tele")
    if not teles:
        return None, None
    if piece:
        piece = M.normaliser(piece)
        if piece not in teles:
            return None, None
        connue = _marque_connue(teles[piece])
        if marque and connue and connue != marque:
            return None, f"D'après son nom dans Home Assistant, tele {piece} est une {MARQUES[connue]}, pas une {MARQUES[marque]}. Je n'ai rien changé."
        return "tele " + piece, None
    if marque:
        if marque in teles:
            return "tele " + marque, None
        sures = [p for p, i in teles.items() if _marque_connue(i) == marque]
        if len(sures) == 1:
            return "tele " + sures[0], None
        noms = ", ".join("tele " + p for p in sorted(sures or teles))
        return None, (f"Plusieurs télés {MARQUES[marque]} sont associées : {noms}. Précise la pièce. Je n'ai rien changé." if sures else
                      f"Je ne sais pas quelle télé associée est une {MARQUES[marque]}. Dis la pièce, par exemple : {noms}. Je n'ai rien changé.")
    if len(teles) == 1:
        return "tele " + next(iter(teles)), None
    return None, "Quelle télé ? Précise la pièce : " + ", ".join("tele " + p for p in sorted(teles)) + ". Je n'ai rien changé."


def reformuler(t, appareils):
    """« allume la télé Samsung du salon » -> (« allume la tele salon », None) ; ou (None, phrase) dans le doute ; ou (None, None)."""
    if not _AVEC_MARQUE.search(t):
        return None, None
    m = re.search(r"(?P<avant>^|.*? )" + _CIBLE + r"(?P<apres> (?:a|sur) \d{1,3} ?(?:%|pour ?cent)?| (?:est|reste)\b.*)?$", t)
    if not m or not (m["m1"] or m["m2"]):
        return None, None
    essai = f"{m['avant']}la tele salon{m['apres'] or ''}"          # seulement un ordre ou un état, jamais « le prix d'une télé LG »
    base = M._NIVEAU.sub("", essai)
    if not (M._ORDRE.fullmatch(base) or M._VOLUME.fullmatch(base) or M._ETAT.fullmatch(essai)):
        return None, None
    alias, dit = choisir(appareils, m["m1"] or m["m2"], m["piece"])
    if not alias:
        return None, dit
    return f"{m['avant']}la {alias}{m['apres'] or ''}", None


def _analyser(t):
    """(action, valeur, marque, pièce, télé nommée) ou None."""
    def rendu(m, action, valeur=None, noms=("m1", "m2", "piece")):
        d = m.groupdict()
        marque = d.get(noms[0]) or d.get(noms[1])
        nommee = bool(marque or re.search(r"\b(?:tele|television|tv|televiseur)\b", t))
        return action, valeur, marque, d.get(noms[2]), nommee
    leger = bool(M._UN_PEU.search(t))
    sans = " ".join(M._UN_PEU.sub("", t).split())
    pas = _FIN_PAS.search(sans)
    m = _SON.fullmatch(sans[:pas.start()] if pas else sans)
    if m:
        n = (int(pas["n"]) if pas["n"].isdecimal() else _NOMBRES[pas["n"]]) if pas else _PETIT_PAS if leger else _PAS
        return rendu(m, "volume_down" if m["v"].startswith(("baisse", "diminue")) else "volume_up", min(max(n, 1), _PAS_MAX))
    m = _VOLUME_NU.fullmatch(t)
    if m:
        return rendu(m, "volume_set", int(m["n"]))
    m = _MUET.fullmatch(t)
    if m:
        return rendu(m, "volume_mute", True, ("m1", "m2", "piece") if m["coupe"] else ("n1", "n2", "p2"))
    m = _REMETS.fullmatch(t)
    if m:
        return rendu(m, "volume_mute", False)
    m = _PAUSE.fullmatch(t)
    if m:
        return rendu(m, "media_pause")
    m = _LECTURE.fullmatch(t)
    if m:
        return rendu(m, "media_play")
    m = _CHAINE.fullmatch(t)
    if m:
        n = int(m["n"]) if m["n"].isdecimal() else _NOMBRES[m["n"]]
        return rendu(m, "play_media", n) if n else None
    m = _ZAPPE.fullmatch(t)
    if m:
        return rendu(m, "media_next_track" if m["sens"] in ("suivante", "d'apres") else "media_previous_track")
    m = _HDMI.fullmatch(t)
    if m:
        return rendu(m, "select_source", ("source", m["source"]))
    m = _SOURCE_TELE.fullmatch(t)
    if m and not re.search(r"\b(?:veille|marche|route|pause|lecture|mode|sourdine|muet)\b", m["source"]):
        n = _numero_chaine(m["source"])
        return rendu(m, "play_media", n) if n else rendu(m, "select_source", ("source", m["source"]))
    m = _APPLI.fullmatch(t)
    if m and not re.match(r"(?:le |la |les |du |un |une )?(?:son|volume|chaine|lumiere|pause|musiques?|chansons?|films?|series?|videos?|photos?|images?|episodes?|jeux?|de la|du)\b", m["source"]):
        n = _numero_chaine(m["source"])
        return rendu(m, "play_media", n) if n else rendu(m, "select_source", ("appli", m["source"]))
    return None


def _numero_chaine(nom):
    """« la 2 », ou le numéro national (TNT) d'une chaîne nommée, ou None. Canal+ n'en a plus : son numéro dépend de l'opérateur."""
    dite = re.fullmatch(r"la (?:chaine )?(\d{1,3})", nom.strip())
    if dite:
        return int(dite[1]) or None
    try:
        import jarvis_tele
        table = {M.normaliser(k): v for k, v in {**jarvis_tele.CHAINES, **jarvis_tele._CHAINES_2025}.items() if not k.startswith("canal")}
        return table.get(re.sub(r"^(?:la |le |l')", "", nom.strip()))
    except Exception:
        return None


def _trouver_source(voulue, sources):
    """La source de la liste qui correspond, seulement si elle est unique."""
    v = re.sub(r"^(?:le |la |l'|les )", "", voulue)
    h = re.fullmatch(r"hdmi ?(?:numero )?(\d|une?|deux|trois|quatre)", v)
    if h:
        n = h[1] if h[1].isdecimal() else str(_NOMBRES[h[1]])
        trouvees = [s for s in sources if re.search(rf"\bhdmi ?-?{n}\b", M.normaliser(s))]
    else:
        simple = {s: re.sub(r"[^a-z0-9+]", "", M.normaliser(s)) for s in sources}
        cle = re.sub(r"[^a-z0-9+]", "", v)
        trouvees = [s for s, x in simple.items() if x == cle]
        if not trouvees and len(cle) >= 5:           # « prime video » pour « Amazon Prime Video »
            trouvees = [s for s, x in simple.items() if cle in x]
    return trouvees[0] if len(trouvees) == 1 else None


def _relire(cfg, ident, bon):
    """L'état après l'ordre, relu quelques fois tant qu'il n'a pas suivi (jamais un second ordre). None si illisible."""
    lu = None
    for pause in (0,) + _RELIRE:
        if pause:
            time.sleep(pause)
        try:
            lu = M._etat(cfg, ident)
            if bon(lu):
                return lu
        except Exception:
            pass
    return lu


def _niveau(etat):
    v = etat.get("attributes", {}).get("volume_level") if etat else None
    return round(v * 100) if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 else None


@M._suivi_erreur
def _agir(cfg, alias, ident, action, valeur):
    avant = M._etat(cfg, ident)
    doute = M._genre_lu(avant, alias, "tele")
    if doute:
        return M._dire_contraire(alias, "tele") + " Je n'ai rien changé."
    if avant["state"] in ("off", "standby"):
        return f"D'après Home Assistant, {alias} est éteinte. Je n'ai rien changé."
    if not _capable(avant, action):
        return f"Home Assistant ne propose pas cela pour {alias}. Je n'ai rien changé."
    a, params, attendu = avant.get("attributes", {}), {"entity_id": ident}, None
    if action == "volume_mute":
        if a.get("is_volume_muted") is valeur:
            return f"Le son de {alias} est déjà " + ("coupé." if valeur else "actif.") + " Je n'ai rien changé."
        params["is_volume_muted"] = valeur
    elif action == "play_media":
        params.update(media_content_type="channel", media_content_id=str(valeur))
    elif action == "select_source":
        sources = [s for s in a.get("source_list") or [] if isinstance(s, str) and s.strip()] if isinstance(a.get("source_list"), list) else []
        attendu = _trouver_source(valeur[1], sources)
        if not attendu:
            quoi = valeur[1].upper() if valeur[1].startswith("hdmi") else "« " + valeur[1] + " »"
            if not sources:
                return f"Home Assistant ne donne pas la liste des sources de {alias}. Je n'ai rien changé."
            return (f"Je ne trouve pas une seule source {quoi} pour {alias}. Home Assistant propose : " + ", ".join(s[:30] for s in sources[:6])
                    + (" et d'autres" if len(sources) > 6 else "") + ". Je n'ai rien changé.")
        params["source"] = attendu
    chemin, partis, repondu = "services/media_player/" + action, 0, True
    for _ in range(valeur if action in ("volume_up", "volume_down") else 1):
        repondu = M._envoyer(cfg, chemin, dict(params))
        partis += 1
        if not repondu:                              # sort inconnu : ni renvoyé, ni suivi d'un autre cran
            break
    sans_reponse = "" if repondu else " Home Assistant n'a pas répondu à temps : je ne recommence pas."
    if action in ("volume_up", "volume_down"):
        sens, debut = (1 if action == "volume_up" else -1), _niveau(avant)
        apres = _niveau(_relire(cfg, ident, lambda e: debut is not None and _niveau(e) not in (None, debut)))
        if debut is not None and apres is not None and (apres - debut) * sens > 0:
            M._bilan(True)
            return f"Le son de {alias} est passé de {debut} à {apres} pour cent." + sans_reponse
        M._bilan(False)
        if debut is not None and debut == (100 if sens > 0 else 0):
            return f"Le son de {alias} est déjà au " + ("maximum." if sens > 0 else "minimum.")
        return f"J'ai demandé de {'monter' if sens > 0 else 'baisser'} le son de {alias}, mais le nouveau niveau n'est pas confirmé." + sans_reponse
    if action == "volume_mute":
        lu = _relire(cfg, ident, lambda e: e.get("attributes", {}).get("is_volume_muted") is valeur)
        fait = bool(lu) and lu.get("attributes", {}).get("is_volume_muted") is valeur
        M._bilan(fait)
        return (f"Le son de {alias} est " + ("coupé." if valeur else "remis.")) if fait else f"J'ai envoyé l'ordre à {alias}, mais le son n'est pas confirmé " + ("coupé." if valeur else "remis.") + sans_reponse
    if action == "select_source":
        lu = _relire(cfg, ident, lambda e: e.get("attributes", {}).get("source") == attendu)
        fait = bool(lu) and lu.get("attributes", {}).get("source") == attendu
        M._bilan(fait)
        return f"{alias} est sur {attendu}." if fait else f"J'ai demandé {attendu} à {alias}, mais ce n'est pas confirmé." + sans_reponse
    if action in ("media_pause", "media_play"):
        voulu = "paused" if action == "media_pause" else "playing"
        lu = _relire(cfg, ident, lambda e: e.get("state") == voulu)
        fait = bool(lu) and lu.get("state") == voulu
        M._bilan(fait)
        return f"{alias} est " + ("en pause." if action == "media_pause" else "en lecture.") if fait else f"J'ai envoyé l'ordre à {alias}, mais ce n'est pas confirmé." + sans_reponse
    M._bilan(False)                                  # une chaîne ne se relit pas : on ne dit jamais qu'elle est mise
    quoi = f"Chaîne {valeur} demandée" if action == "play_media" else "Chaîne " + ("suivante" if action == "media_next_track" else "précédente") + " demandée"
    return f"{quoi} à {alias}. Je ne peux pas le confirmer." + sans_reponse


def commande(t, appareils, profil):
    """t : la phrase normalisée. La phrase à dire, ou None si ce n'est pas pour une télé de Home Assistant."""
    vu = _analyser(t)
    if not vu:
        return None
    action, valeur, marque, piece, nommee = vu
    if not M._pieces(appareils, "media_player", "tele") or not marque and _ailleurs(piece):
        return None
    alias, dit = choisir(appareils, marque, piece)
    if not alias and not dit:
        return None
    import jarvis_enfant, jarvis_extras
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Le pilotage de la maison est réservé au profil adulte associé."
    if not alias:
        return dit
    try:
        cfg = M.charger(profil)
        ident = cfg["appareils"].get(alias) or ""
        if not re.fullmatch(r"media_player\.[a-z0-9_]+", ident):
            return "Cet appareil n'est pas associé sous ce nom. Je n'ai rien changé."
        if action == "volume_set":
            if valeur > 100:
                return "Le volume de la télé va de 0 à 100. Je n'ai rien changé."
            fait, dit = M._agir(cfg, alias, ident, "media_player", False, M._Niveau(("", str(valeur), "%")), True, "tele")
            return M._dire_contraire(alias, "tele") + " Je n'ai rien changé." if fait is None else dit
        return _agir(cfg, alias, ident, action, valeur)
    except Exception:
        return "Je n'ai pas pu confirmer la commande auprès de Home Assistant."


def allumee_ou_eteinte(cfg, ident, allumer, etat):
    """L'état relu quelques fois après un allumage ou une extinction : une télé met souvent une ou deux secondes. Aucun second ordre."""
    bons = M._ALLUME if allumer else ("off",)
    return etat if etat["state"] in bons else _relire(cfg, ident, lambda e: e["state"] in bons) or etat


def marque_associee(marque):
    """Vrai si une télé est associée par Home Assistant pour ce profil (sert à ne pas dire « je ne sais pas piloter cette marque »)."""
    try:
        return choisir(M._association()[1], marque)[0] is not None
    except Exception:
        return False
