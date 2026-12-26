"""
JARVIS - réglages à la voix (de Jarvis et du PC).

  - le mode nuit : « active le mode nuit », « désactive le mode nuit », « parle normalement ».
    En mode nuit, Jarvis répond par écrit au-dessus du réacteur, sans voix ni bip ; les rappels et le
    réveil sonnent quand même. Il s'active tout seul aux heures choisies dans config.json (22 h à 7 h
    par défaut) ; ce qui est dit à la voix vaut jusqu'au prochain changement d'horaire ;
  - la voix : « prends une voix de femme » (Denise), « reprends la voix d'Henri » ;
  - la vitesse : « parle plus vite », « parle plus lentement », « parle à vitesse normale » ;
  - la luminosité : « monte la luminosité », « baisse la luminosité », « luminosité à 60 »,
    « luminosité au maximum » (écran d'un portable, et écrans externes qui l'acceptent par DDC/CI) ;
  - le Bluetooth : « active le Bluetooth », « coupe le Bluetooth », « le Bluetooth est activé ? ».
Chaque fonction « commande_... » renvoie la phrase à dire, ou None si la demande ne la concerne pas.
"""

import ctypes
import ctypes.wintypes
import re
import subprocess

import jarvis_voix

SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PAS_LUMINOSITE = 15
PAS_VITESSE = 10


def _sans_jarvis(t):
    return re.sub(r"^\W*(?:jarvis\W+)?", "", t.replace("’", "'")).strip(" .!?")


# ---------- Mode nuit ----------

# Le mode nuit mal entendu (relevé dans les enregistrements) : « des actives le mode nuit »,
# « le mot de nuit », « le mois de nuit », « le moins nuit », « modnues », « active le mot de mu »...
_NUIT_MAL_ENTENDU = re.compile(r"\bmo(?:t|is|ins|de)?(?: de)? (?:nuit|nui|nuits|nu|nue|nues|mu)\b|\bmodnu\w*\b")
_DESACTIVE_MAL_ENTENDU = re.compile(r"\b(?:des|dés|d'est) ?actives?\b|\bdéactive\b")


def _garder_nuit():
    """« Annule ta dernière action » remet le mode nuit comme avant."""
    try:
        import jarvis_permissions
        avant = jarvis_voix._nuit_forcee

        def remettre():
            jarvis_voix._nuit_forcee = avant
            jarvis_voix._enregistrer_reglages()
        jarvis_permissions.enregistrer_annulation("le mode nuit est revenu comme avant", remettre)
    except Exception as erreur:
        print("Retour en arrière (mode nuit) :", erreur)


def _regler_voix(**changement):
    """Change la voix ou la vitesse et garde l'état d'avant (« annule ta dernière action »)."""
    try:
        import jarvis_permissions
        nom = next(n for n, v in jarvis_voix.VOIXS.items() if v == jarvis_voix.VOIX)
        vitesse = int(jarvis_voix.VITESSE.rstrip("%"))
        jarvis_permissions.enregistrer_annulation("ma voix et ma vitesse sont revenues comme avant",
                                                  lambda: jarvis_voix.regler_voix(voix=nom, vitesse=vitesse))
    except Exception as erreur:
        print("Retour en arrière (voix) :", erreur)
    return jarvis_voix.regler_voix(**changement)


def commande_mode_nuit(t):
    t = _sans_jarvis(t)
    t = _DESACTIVE_MAL_ENTENDU.sub("désactive", t)
    t = re.sub(r"\bh[âa]tive\b", "active", t)
    if re.search(r"\b(?:active|désactive|desactive|mets|passe|enlève|enleve|coupe|arrête|arrete|quitte|sors)\b", t):
        t = _NUIT_MAL_ENTENDU.sub("mode nuit", t)
    if not re.search(r"\bmode (?:nuit|silencieux|silence|jour)\b|\bparle normalement\b|\btu peux (?:re)?parler\b(?: (?:maintenant|de nouveau|stp|svp|s'il te pla[iî]t))?[ .!?]*$|"
                     r"\bne parle plus\b|\bchuchote\b", t):
        return None
    if re.search(r"\bmode (?:nuit|silencieux|silence)\b", t):          # 2.23 (n° 271)
        import jarvis_nature
        sens = jarvis_nature.sens_mode(t)
        if sens == "rien":
            return "D'accord, je ne change rien."
        if sens == "couper":
            t = "désactive le mode nuit"
    # une question (« est-ce que le mode nuit est activé ? », écrit parfois « … est active ») ne change jamais rien
    if (re.search(r"\b(?:est-ce que|est-ce qu'|es-tu|tu es|t'es|c'est)\b.*\bmode nuit\b|\bmode nuit\b.*\b(?:activé|actif)\s*$", t)
            and not re.search(r"\b(active|désactive|desactive|passe|mets|enlève|enleve|coupe|arrête|arrete)\b", t)
                 and not re.search(r"\b(?:peux|pourrais|veux|voudrais)\b", t)) \
            or (re.search(r"\bmode nuit (?:est|il est)\s+(?:activ[ée]e?|actif|allumé|en marche|mis)\b", t)
                and not re.search(r"\b(?:peux|pourrais|veux|voudrais|faut)\b", t)):
        return "Le mode nuit est activé : je réponds par écrit." if jarvis_voix.mode_nuit() else \
            "Le mode nuit n'est pas activé."
    arreter = re.search(r"\b(désactive|desactive|enlève|enleve|retire|arrête|arrete|coupe|quitte|sors du|stop|fin du|"
                        r"sans)\b.*\bmode (?:nuit|silencieux|silence)\b|\bparle normalement\b|\btu peux (?:re)?parler\b(?: (?:maintenant|de nouveau|stp|svp|s'il te pla[iî]t))?[ .!?]*$|"
                        r"\bmode jour\b", t)
    if arreter:
        if arreter.group(0) == "parle normalement" and not jarvis_voix.mode_nuit():
            # 2.17 (objectif 15) : rien à désactiver ; on ne l'annonce pas à tort
            return ("Le mode nuit n'est pas activé : je parle déjà normalement. Pour retrouver mon style habituel, "
                    "dis « reprends ton style normal ».")
        _garder_nuit()
        jarvis_voix.forcer_nuit(False)
        return "Mode nuit désactivé : je parle de nouveau."
    if not re.search(r"\b(?:active|mets|passe|lance|démarre|demarre|chuchote|ne parle plus|silencieux|silence)\b"
                     r"|\ben mode (?:nuit|silencieux|silence)\b", t):
        # « le mode nuit » tout seul (souvent un mot mal entendu) : on demande plutôt que deviner
        return "Tu veux que j'active ou que je désactive le mode nuit ?"
    _garder_nuit()
    jarvis_voix.forcer_nuit(True)
    return "Mode nuit activé : je te réponds par écrit, au-dessus du réacteur. Les rappels sonnent quand même."


# ---------- Voix et vitesse ----------


# En mode nuit, quelqu'un qui demande à Jarvis de parler (« parle un peu », « pourquoi tu ne parles plus »,
# « rallume le micro ») ne sait pas qu'il est en mode nuit : on lui dit pourquoi et comment en sortir.
_POURQUOI_SILENCE = re.compile(
    r"\bparle (?:un peu|un coup|à voix haute|a voix haute|moi)\b"
    r"|\bparle(?:s)? (?:pas|plus)\b(?! (?:vite|lentement|fort|doucement|bas|haut))"
    r"|\bpourquoi (?:tu|vous|il) (?:ne |n')?(?:parle|réponds|reponds|répond|repond|dis)"
    r"|\bpourquoi\b.*\b(?:par écrit|par ecrit|en écrit|en ecrit)\b"
    r"|\b(?:rallume|ralume|ralumer|rallumer|réactive|reactive|remets|remet)\b.*\bmicro\b"
    r"|\bje (?:ne )?t'entends (?:pas|plus)\b"
    r"|\b(?:réponds|reponds|répondre|repondre)\b.*\b(?:voix|oral)\b")


# 05/12/2026 (rapport du PC 4f6d84 : « test tes systeme je tentend pas », tapé au clavier, parti vers l'IA qui a répondu
# à côté). Hors mode nuit, Jarvis parle : si on ne l'entend pas, c'est le son du PC. Il regarde et le dit.
_ENTENDS_PAS = re.compile(
    r"\bje (?:ne |n')?(?:t'? ?|te |vous )(?:en ?tend\w*|entant\w*) (?:pas|plus|rien)\b"
    r"|\bje (?:ne )?t ?en ?tend\w* (?:pas|plus|rien)\b"
    r"|\bje ten ?tend\w* (?:pas|plus|rien)\b"
    r"|\bon (?:ne |n')?(?:t'? ?|te |vous )entend\w* (?:pas|plus|rien)\b"
    r"|\bpourquoi (?:tu|vous) (?:ne |n')?parle\w* (?:pas|plus)\b"
    r"|\btu (?:ne )?parles? (?:pas|plus)\b(?! (?:vite|lentement|fort|doucement|bas|haut|de|du|des|d'))", re.I)


def _son_du_pc():
    """(volume en pour cent, son coupé ?) du haut-parleur que Jarvis utilise, ou None si on ne peut pas le lire."""
    try:
        import jarvis_audio_choix
        v = jarvis_audio_choix.volume_choisi()
        return int(round(v.GetMasterVolumeLevelScalar() * 100)), bool(v.GetMute())
    except Exception:
        return None


# 06/12/2026 (questionnaire du PC da06b9 : « j'aimerais qu'il me réponde oralement ») : la demande de réponse à voix haute
# partait vers l'IA hors mode nuit. Jarvis parle déjà : il regarde le son du PC, comme pour « je ne t'entends pas ».
_ORAL = re.compile(
    r"\b(?:r[ée]ponds?|r[ée]pondre|r[ée]pondez|parle|parles|parler|parlez)[- ]?(?:moi|nous)?\b.{0,25}"
    # 2.17 : « parle avec une voix de femme » est un choix de voix (il était pris pour « réponds à voix haute »)
    r"\b(?:oralement|[àa] voix haute|[àa] haute voix|"
    r"avec (?:ta|votre|une) voix(?! (?:de |d'|f[ée]minine|masculine|grave|aigu[ëe]?|douce|plus|diff[ée]rente|d'homme))|"
    r"de vive voix|en vocal|"
    r"vocalement|en parlant|au lieu d'[ée]crire|pas par [ée]crit)\b"
    r"|\b(?:j'aimerais|je voudrais|je veux|il faut) (?:que )?(?:tu|qu'il|que tu) (?:me )?(?:r[ée]ponde?s?|parles?)\b.{0,20}"
    r"\b(?:oralement|[àa] voix haute|avec (?:ta|sa) voix|vocalement)\b", re.I)


def _pourquoi_pas_de_son(t):
    oral = bool(_ORAL.search(t)) and not _ENTENDS_PAS.search(t)
    if not (oral or _ENTENDS_PAS.search(t)) or len(t.split()) > 20:
        return None
    son = _son_du_pc()
    if oral and son is not None and not son[1] and son[0] > 10:
        return (f"Je réponds déjà à voix haute, et le volume de ton PC est à {son[0]} pour cent. Si tu ne m'entends pas, "
                "le son sort peut-être sur un autre appareil : choisis le bon haut-parleur dans mes réglages, Voix et son.")
    if son is None:
        return ("Je parle normalement. Si tu ne m'entends pas, regarde le volume de Windows et le haut-parleur choisi : "
                "réglages de Jarvis, Voix et son.")
    volume, coupe = son
    if coupe:
        return "Le son de ton PC est coupé, c'est pour ça que tu ne m'entends pas. Dis « remets le son », ou écris-le-moi."
    if volume <= 10:
        return (f"Le volume de ton PC est à {volume} pour cent, c'est pour ça que tu ne m'entends pas. "
                "Dis « mets le volume à 50 », ou écris-le-moi.")
    return (f"Je parle normalement et le volume est à {volume} pour cent. Si tu ne m'entends pas, le son sort peut-être "
            "sur un autre appareil : choisis le bon haut-parleur dans mes réglages, Voix et son.")


def commande_pourquoi_silence(t):
    """En mode nuit : explique pourquoi Jarvis répond par écrit et comment le désactiver. Hors mode nuit (05/12/2026) :
    « je t'entends pas » -> Jarvis regarde le son du PC et dit ce qui cloche."""
    if not jarvis_voix.mode_nuit():
        return _pourquoi_pas_de_son(_sans_jarvis(t))
    t = _sans_jarvis(t)
    if not _POURQUOI_SILENCE.search(t):
        return None
    texte = "Je suis en mode nuit, donc je réponds par écrit. Dis « désactive le mode nuit » pour que je reparle."
    if jarvis_voix.jarvis_config.HEURES_NUIT:
        texte += (" Les horaires de nuit me remettent en silence tout seuls : pour les enlever, "
                  "règle « Mode nuit automatique » dans les réglages, onglet Apparence.")
    return texte


# Un prénom dans une phrase ne sélectionne pas une voix. Accepter le choix
# direct et les demandes de changement, sans avaler une apostrophe ou un récit.
_CHOIX_VOIX = re.compile(
    r"^(?:(?:s'il (?:te|vous) pla[iî]t|merci de|est-ce que|tu peux|vous pouvez|peux[- ]tu|pouvez[- ]vous|"
    r"je (?:veux|voudrais|souhaite|pr[ée]f[èe]re)|j'aimerais|que tu)[, ]+)*"
    r"(?:(?:re)?pren(?:ds?|dre|ez|nes?)|met(?:s|tre|tez)|passe[rz]?|parle[rz]?|r[ée]pond(?:s|re|ez)|utilise[rz]?|choisi(?:s|r|ssez)|"
    r"adopte[rz]?|change[rz]?|active[rz]?|cherche[rz]?|bascule[rz]?|reviens?|retourne[rz]?|essaie|remets?|donne[rz]?|veux|voudrais|pr[ée]f[èe]re|je veux|je voudrais|j'aimerais|je pr[ée]f[èe]re)"
    r"(?:[- ](?:moi|toi))? (?:avec |pour |comme |sur |en |[àa] |de |la |ta |une |d'|un |le |voix |mode |nouvelle |autre )*"
    r"(?:henri|denise|homme|femme|gar[cç]on|fille|masculine|f[ée]minine|voix|normale|habituelle)"
    r"(?:[, ]+(?:merci|s'il (?:te|vous) pla[iî]t|maintenant|pour voir))?$")


def commande_voix(t):
    t = _sans_jarvis(t.lower())
    # Numéro de liste isolé devant une commande de voix complète uniquement.
    suite = re.sub(r"^\d{1,2}[.)]?\s+", "", t)
    if suite != t and "voix" in suite and _CHOIX_VOIX.fullmatch(suite):
        t = suite
    # « parle » est souvent entendu « par le » ou « par là » (« par le plus vite », « par là, à vitesse normale »)
    t = re.sub(r"^par (?:le|là|la)\b[\s,]*(?:à |a )?(?=plus |moins |vitesse |lentement|normalement)", "parle ", t)
    # 2.17 (objectif 16) : la voix d'enfant ne se demande pas à la voix ; elle appartient aux profils enfants
    if re.search(r"(?i)\bvoix (?:d'|de |d'un |d'une |de la |du )?(?:enfants?|gamine?|b[ée]b[ée]|petite fille|petit gar[çc]on|[ée]lo[ïi]se)\b", t) \
            and re.search(r"\b(?:prends|prendre|mets|mettre|passe|parle|parler|utilise|active|change|avec|veux|voudrais|adopte)\b", t):
        if jarvis_voix.voix_enfant_active():
            return "C'est déjà la voix que j'utilise avec ce profil."
        return ("La voix d'enfant est réservée aux profils enfants : je ne la prends pas avec ce profil. "
                "Je peux parler avec la voix d'Henri ou de Denise.")
    # « parle à Henri » ou « mets Denise » peuvent viser une personne.
    # Sans le mot voix, demander un changement de personnage doit être explicite.
    if re.search(r"\b(?:henri|denise)\b", t) and not re.search(r"\bvoix\b", t):
        if not re.fullmatch(r"(?:(?:passe en mode|choisis|reprends|reviens [àa]|passe [àa]) )?(?:henri|denise)", t):
            return None
    if re.search(r"\bvoix\b", t) and not (
            _CHOIX_VOIX.fullmatch(t) or re.fullmatch(
                r"(?:(?:une |la |ta |autre |ancienne )?voix(?: de | d'| )?)?"
                r"(?:denise|henri|masculine|f[ée]minine|femme|homme|normale|habituelle)|(?:autre|ancienne) voix|change de voix", t)):
        # Les réglages de vitesse et les questions sur la voix suivent leur propre chemin.
        if re.search(r"\b(?:denise|henri|change|changer|autre|ancienne|reprends|normale|voix (?:d'|de )?(?:femme|homme|fille|gar[cç]on|masculine|f[ée]minine))\b", t) and not re.search(r"\bvitesse\b", t):
            return None
    if re.search(r"\b(?:voix (?:de |d')?(?:femme|féminine|feminine|fille)|voix de denise|denise|"
                 r"(?:change|changer|change de|autre) voix)\b", t) and re.search(r"\b(voix|denise)\b", t) \
            and not re.search(r"\b(henri|homme|masculine)\b", t):
        if re.search(r"\b(change|changer|autre)\b", t) and not re.search(r"\b(femme|féminine|feminine|fille|denise)\b", t):
            voix = "henri" if jarvis_voix.VOIX == jarvis_voix.VOIXS["denise"] else "denise"
        else:
            voix = "denise"
        _regler_voix(voix=voix)
        return "Voilà ma nouvelle voix." if voix == "denise" else "Je reprends la voix d'Henri."
    if re.search(r"\b(?:voix (?:d'|de )?(?:homme|masculine|garçon|garcon)|voix d'henri|voix de henri|"
                 r"reprends (?:ta|la) voix|ta voix normale|ancienne voix|henri)\b", t) and re.search(r"\b(voix|henri)\b", t):
        _regler_voix(voix="henri")
        return "Je reprends la voix d'Henri."
    # « tu vas trop vite », « tu parles trop vite », « ralentis un peu » : pas besoin du mot « voix »
    if not re.search(r"\b(?:parle|parles|parler|lis|cause|débit|debit|voix|vitesse|"
                     r"(?:vas|va|parles?|vois|dis|lis)\s+(?:beaucoup |vraiment |un peu |bien |tellement )?(?:trop|très|si) (?:vite|lentement)|"
                     r"ralenti\w*|accélér\w*|accelér\w*)\b", t):
        return None
    actuelle = int(jarvis_voix.VITESSE.rstrip("%"))
    if re.search(r"\b(?:vitesse normale|normalement|vitesse habituelle|comme avant)\b", t):
        _regler_voix(vitesse=jarvis_voix.VITESSE_NORMALE)
        return "Je reprends ma vitesse normale."
    # « tu parles trop lentement » = va plus vite ; « trop vite » = va plus lentement (traité plus bas)
    if re.search(r"\b(?:plus vite|plus rapidement|accélère|accélères|accélérer|accelere|accelerer|augmente (?:la )?vitesse|"
                 r"moins lentement|trop lentement|trop lent|pas assez vite)\b", t) and not re.search(r"\btrop vite\b", t):
        if actuelle >= 50:
            return "Je parle déjà le plus vite possible."
        _regler_voix(vitesse=actuelle + PAS_VITESSE)
        return "D'accord, je parle plus vite."
    if re.search(r"\b(?:plus lentement|moins vite|ralentis|ralentir|ralentissez|ralentisse|plus doucement|lentement|"
                 r"trop vite|trop rapide(?:ment)?|diminue (?:la )?vitesse|baisse (?:la )?vitesse|"
                 r"vas trop vite|va trop vite)\b", t):
        if actuelle <= -30:
            return "Je parle déjà le plus lentement possible."
        _regler_voix(vitesse=actuelle - PAS_VITESSE)
        return "D'accord, je parle plus lentement."
    return None


# ---------- Luminosité ----------

class _ECRAN_PHYSIQUE(ctypes.Structure):
    _fields_ = [("poignee", ctypes.wintypes.HANDLE), ("description", ctypes.c_wchar * 128)]


def _ecrans_ddc():
    """Écrans réglables par DDC/CI (souvent les écrans externes) : liste de (poignée, min, actuel, max)."""
    dxva2 = ctypes.windll.dxva2
    user32 = ctypes.windll.user32
    # Types précisés : sur Windows 64 bits, une poignée passée sans type peut être tronquée
    dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [ctypes.wintypes.HMONITOR, ctypes.POINTER(ctypes.wintypes.DWORD)]
    dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [ctypes.wintypes.HMONITOR, ctypes.wintypes.DWORD, ctypes.c_void_p]
    for f in (dxva2.GetMonitorBrightness, dxva2.SetMonitorBrightness, dxva2.DestroyPhysicalMonitor):
        f.argtypes = None
    dxva2.DestroyPhysicalMonitor.argtypes = [ctypes.wintypes.HANDLE]
    dxva2.SetMonitorBrightness.argtypes = [ctypes.wintypes.HANDLE, ctypes.wintypes.DWORD]
    dxva2.GetMonitorBrightness.argtypes = [ctypes.wintypes.HANDLE] + [ctypes.POINTER(ctypes.wintypes.DWORD)] * 3
    moniteurs = []
    rappel = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.wintypes.HMONITOR, ctypes.wintypes.HDC,
                                ctypes.POINTER(ctypes.wintypes.RECT), ctypes.wintypes.LPARAM)
    user32.EnumDisplayMonitors(None, None, rappel(lambda h, dc, r, p: moniteurs.append(h) or 1), 0)
    ecrans = []
    for h in moniteurs:
        nombre = ctypes.wintypes.DWORD()
        if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(h, ctypes.byref(nombre)) or not nombre.value:
            continue
        tableau = (_ECRAN_PHYSIQUE * nombre.value)()
        if not dxva2.GetPhysicalMonitorsFromHMONITOR(h, nombre.value, tableau):
            continue
        for e in tableau:
            mini, actuel, maxi = ctypes.wintypes.DWORD(), ctypes.wintypes.DWORD(), ctypes.wintypes.DWORD()
            if dxva2.GetMonitorBrightness(e.poignee, ctypes.byref(mini), ctypes.byref(actuel), ctypes.byref(maxi)):
                ecrans.append((e.poignee, mini.value, actuel.value, maxi.value))
            else:
                dxva2.DestroyPhysicalMonitor(e.poignee)
    return ecrans


def _powershell(script, delai=15):
    r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, text=True, timeout=delai, creationflags=SANS_FENETRE)
    return r.stdout.strip()


def _luminosite_portable(niveau=None):
    """Luminosité de l'écran intégré d'un portable (par WMI) : renvoie la valeur actuelle, ou None s'il n'y en a pas."""
    try:
        if niveau is None:
            sortie = _powershell("(Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness "
                                 "-ErrorAction Stop | Select-Object -First 1).CurrentBrightness")
        else:
            sortie = _powershell("Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods "
                                 f"-ErrorAction Stop | ForEach-Object {{ Invoke-CimMethod -InputObject $_ "
                                 f"-MethodName WmiSetBrightness -Arguments @{{Timeout=1; Brightness=[byte]{niveau}}} "
                                 f"| Out-Null }}; {niveau}")
        return int(sortie) if sortie.strip().isdigit() else None
    except Exception:
        return None


def luminosite():
    """(valeur actuelle en pour cent, nombre d'écrans réglables)."""
    valeurs = []
    portable = _luminosite_portable()
    if portable is not None:
        valeurs.append(portable)
    ecrans = []
    try:
        ecrans = _ecrans_ddc()
        for _, mini, actuel, maxi in ecrans:
            valeurs.append(round(100 * (actuel - mini) / max(1, maxi - mini)))
    finally:
        for poignee, *_ in ecrans:
            ctypes.windll.dxva2.DestroyPhysicalMonitor(poignee)
    return (round(sum(valeurs) / len(valeurs)) if valeurs else None), len(valeurs)


def regler_luminosite(pour_cent):
    """Règle tous les écrans qui l'acceptent ; renvoie le nombre d'écrans réglés."""
    pour_cent = max(0, min(100, int(pour_cent)))
    regles = 0
    if _luminosite_portable() is not None and _luminosite_portable(pour_cent) is not None:
        regles += 1
    ecrans = []
    try:
        ecrans = _ecrans_ddc()
        for poignee, mini, _, maxi in ecrans:
            if ctypes.windll.dxva2.SetMonitorBrightness(poignee, mini + round((maxi - mini) * pour_cent / 100)):
                regles += 1
    finally:
        for poignee, *_ in ecrans:
            ctypes.windll.dxva2.DestroyPhysicalMonitor(poignee)
    return regles


def commande_luminosite(t):
    t = _sans_jarvis(t)
    # 2.17 : le constat plutôt que l'ordre (« l'écran est trop sombre », « ça m'éblouit ») partait à l'IA
    constat = re.search(r"\b(?:écran|ecran|image)\b.{0,15}\btrop (?P<s>sombre|noir|lumineux|lumineuse|clair|claire|brillant|fort)\b|"
                        r"\b(?:ça|ca) m'(?P<e>éblouit|eblouit)\b|\bje vois (?:mal|rien) (?:sur|à|a) l'(?:écran|ecran)\b", t)
    if constat:
        t = "monte la luminosité" if (constat.group("s") in ("sombre", "noir") or (not constat.group("s")
                                                                                     and not constat.group("e"))) \
            else "baisse la luminosité"
    if not re.search(r"\b(?:luminosité|luminosite|lumière de l'écran|lumiere de l'ecran|écran plus clair|"
                     r"écran plus sombre|ecran plus clair|ecran plus sombre)\b", t):
        return None
    actuelle, nombre = luminosite()
    if actuelle is None:
        return "Je ne peux pas régler la luminosité de cet écran : il ne l'accepte pas depuis Windows."
    m = re.search(r"\b(\d{1,3})\s*(?:%|pour ?cent)?\s*$", t)
    if re.search(r"\b(?:maximum|max|à fond|a fond|au plus fort)\b", t):
        cible = 100
    elif re.search(r"\b(?:minimum|min|au plus faible|au plus bas)\b", t):
        cible = 10
    elif m and re.search(r"\b(?:à|a|sur|mets|règle|regle)\b", t):
        cible = int(m.group(1))
    elif re.search(r"\b(?:monte|augmente|plus fort|plus clair|plus lumineux|éclaircis|eclaircis)\b", t):
        cible = actuelle + PAS_LUMINOSITE
    elif re.search(r"\b(?:baisse|diminue|moins fort|plus sombre|moins lumineux|assombris)\b", t):
        cible = actuelle - PAS_LUMINOSITE
    elif re.search(r"\b(?:quelle|combien|niveau)\b", t):
        return f"La luminosité est à {actuelle} pour cent."
    else:
        return None
    cible = max(5, min(100, cible))
    if not regler_luminosite(cible):
        return "Je n'ai pas réussi à régler la luminosité."
    try:                                       # « annule ta dernière action » remet la luminosité comme avant
        import jarvis_permissions
        jarvis_permissions.enregistrer_annulation(f"la luminosité est revenue à {actuelle} pour cent",
                                                  lambda: regler_luminosite(actuelle))
    except Exception as erreur:
        print("Retour en arrière (luminosité) :", erreur)
    return f"Luminosité à {cible} pour cent."


# ---------- Bluetooth ----------

_RADIO = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$methode = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Attendre($op, $type) { $t = $methode.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[Windows.Devices.Radios.Radio, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
[Windows.Devices.Radios.RadioAccessStatus, Windows.System.Devices, ContentType = WindowsRuntime] | Out-Null
Attendre ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null
$radios = Attendre ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
$bt = $radios | Where-Object { $_.Kind -eq 'Bluetooth' } | Select-Object -First 1
if (-not $bt) { 'AUCUN'; return }
if ('ETAT' -ne 'LIRE') { Attendre ($bt.SetStateAsync('ETAT')) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null; Start-Sleep -Milliseconds 400 }
$bt.State.ToString()
"""


def bluetooth(etat=None):
    """Lit (etat=None) ou règle (« On » / « Off ») le Bluetooth. Renvoie « On », « Off », « AUCUN » ou ""."""
    return _powershell(_RADIO.replace("ETAT", etat or "LIRE"), delai=20)


# 02/12/2026 (essai sur le PC d'essai (Celeron)) : « retiens que j'aime le Bluetooth », « rappelle-moi d'activer le Wi-Fi demain »,
# « note que je dois réparer le Bluetooth » ne sont pas des ordres pour la radio : la mémoire, les rappels, les notes
# s'en occupent (avant, Jarvis donnait l'état du Bluetooth, ou allumait le Wi-Fi tout de suite).
_PAS_POUR_LA_RADIO = re.compile(
    r"^(?:(?:est-ce que |est ce que )?(?:tu peux |peux-tu |pourrais-tu )?(?:retiens|retenir|souviens|souviens-toi|"
    r"rappelle[- ]moi|rappelle[- ]toi|n'oublie pas|note|noter|écris|ecris|ajoute|mets dans|programme|planifie)|"
    r"je (?:dois|devrai|voudrais savoir pourquoi)|j'(?:aime|adore|ai besoin)|j aime|j adore)\b"
    r"|\b(?:demain|ce soir|tout à l'heure|tout a l'heure|dans \d+ (?:minutes?|heures?)|à \d+ ?h|a \d+ ?h)\b"
    r"|\b(?:retiens|tiens|tient|souviens-toi|n'oublie pas) que\b|\bj'(?:aime|adore)\b|\bj (?:aime|adore)\b", re.I)


def commande_bluetooth(t):
    t = _sans_jarvis(t)
    if not re.search(r"\b(?:bluetooth|blue tooth|bloutouze|blutooth|bleu ?tout)\b", t) or _PAS_POUR_LA_RADIO.search(t):
        return None
    if re.search(r"\b(?:éteins|eteins|coupe|désactive|desactive|arrête|arrete|stoppe|enlève|enleve)\b", t):
        etat, voulu = "Off", "coupé"
    elif re.search(r"\b(?:allume|active|mets|lance|démarre|demarre|rallume|réactive|reactive)\b", t):
        etat, voulu = "On", "activé"
    else:
        etat, voulu = None, None
    try:
        resultat = bluetooth(etat)
    except Exception as erreur:
        print("Bluetooth :", erreur)
        return "Je n'arrive pas à régler le Bluetooth."
    if resultat == "AUCUN":
        return "Je ne trouve pas de Bluetooth sur ce PC."
    if etat is None:
        return "Le Bluetooth est activé." if resultat == "On" else "Le Bluetooth est coupé."
    if resultat != etat:
        return "Windows n'a pas accepté de changer le Bluetooth."
    return f"Bluetooth {voulu}."


_RADIO_WIFI = _RADIO.replace("$_.Kind -eq 'Bluetooth'", "$_.Kind -eq 'WiFi'")


def wifi(etat=None):
    """Lit (etat=None) ou règle (« On » / « Off ») le Wi-Fi du PC. Renvoie « On », « Off », « AUCUN » ou ""."""
    return _powershell(_RADIO_WIFI.replace("ETAT", etat or "LIRE"), delai=20)


def commande_wifi(t):
    """« active le wifi », « coupe le wifi », « le wifi est activé ? » (le Wi-Fi du PC, pas le Wi-Fi invité de la Freebox)."""
    t = _sans_jarvis(t)
    if not re.search(r"\b(?:wi-?fi|wi fi|ouifi|wifi)\b", t) or re.search(r"\b(?:invit[ée]s?|mot de passe|code|qr|freebox|box|r[ée]seau)\b", t) \
            or _PAS_POUR_LA_RADIO.search(t):
        return None
    if re.search(r"\b(?:éteins|eteins|coupe|désactive|desactive|arrête|arrete|stoppe|enlève|enleve)\b", t):
        etat, voulu = "Off", "coupé"
    elif re.search(r"\b(?:allume|active|mets|lance|démarre|demarre|rallume|réactive|reactive|remets)\b", t):
        etat, voulu = "On", "activé"
    elif re.search(r"\b(?:est|il est|activé|active|allumé|marche)\b.*\?|^(?:le )?wi-?fi\W*$|\b(?:est-ce que|est ce que)\b", t):
        etat, voulu = None, None
    else:
        return None
    try:
        resultat = wifi(etat)
    except Exception as erreur:
        print("Wi-Fi :", erreur)
        return "Je n'arrive pas à régler le Wi-Fi."
    if resultat == "AUCUN":
        return "Je ne trouve pas de Wi-Fi sur ce PC : il est sans doute branché par câble."
    if etat is None:
        return "Le Wi-Fi est activé." if resultat == "On" else "Le Wi-Fi est coupé."
    if resultat != etat:
        return "Windows n'a pas accepté de changer le Wi-Fi."
    if etat == "Off":
        return "Wi-Fi coupé. Je n'ai plus Internet : dis « Jarvis, active le Wi-Fi » pour le remettre."
    return f"Wi-Fi {voulu}."


def rapide(t):
    t = _sans_jarvis(t)
    return bool(re.search(r"\bmode nuit\b|\bbluetooth\b|\bluminosit", t))
