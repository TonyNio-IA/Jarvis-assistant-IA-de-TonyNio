# -*- coding: utf-8 -*-
"""JARVIS 2.23 - ce qu'on demande à une page ouverte (problèmes n° 175, 235, 310, 311, 313, 314, 315, 317).

« cherche le mot musée dans la page », « traduis cette page », « ouvre les extensions de Chrome », « va au deuxième onglet »,
« va à l'onglet Lille », « copie l'adresse », « reviens deux pages en arrière », « remonte en haut », « mets la vidéo en vitesse 2 ».
Même règle que jarvis_navigateur_voix : une touche ne part que vers un navigateur qui est devant ; sinon rien n'est envoyé et c'est dit."""
import re
import threading
import time
import urllib.parse

import jarvis_navigateur_voix as N

CTRL, MAJ, ALT = N.CTRL, N.MAJ, N.ALT
_V = r"(?:(?:peux[- ]tu |tu peux |est-ce que tu peux )?(?:me )?(?:recherche[rz]?|cherche[rz]?|trouve[rz]?))(?:[- ]moi)?"
_P = r"(?:dans|sur) (?:la |cette )page(?: web| internet| ouverte| actuelle| en cours)?"
_MOT = [re.compile(_V + r" (?:(?:le|les) (?:mots?|termes?|noms?|phrase) |l'expression |la phrase )?(?P<mot>.{1,60}?) " + _P), re.compile(_V + " " + _P + r" (?:(?:le|les) mots? )?(?P<mot>.{1,60})")]
_PAS_MOT = re.compile(r"\bpage (?:facebook|instagram|wikipedia|youtube|d'accueil|suivante|precedente)\b|\bpage \d+\b")
_LANGUES = {"francais": "fr", "anglais": "en", "espagnol": "es", "allemand": "de", "italien": "it", "portugais": "pt", "neerlandais": "nl", "arabe": "ar", "polonais": "pl", "russe": "ru", "turc": "tr", "roumain": "ro", "chinois": "zh-CN", "japonais": "ja"}
_TRADUIRE = re.compile(r"(?:(?:tu peux|peux[- ]tu) (?:me )?)?(?:traduis|traduire|traduisez)(?:[- ]moi)? (?:cette|la) page(?: (?:web|internet|ouverte))?(?: en (?P<l>" + "|".join(_LANGUES) + r"))?")
_NOMS = r"(?:google )?chrome|(?:microsoft )?edge|(?:mozilla )?firefox|brave|vivaldi|opera"
_REGLAGES = re.compile(r"(?:ouvre|affiche|montre|va dans)(?:[- ]moi)? (?:les |la page des )?(?P<p>parametres|reglages|options|extensions|telechargements|mots de passe) (?:de |d'|du )(?P<n>" + _NOMS + r"|navigateur)")
_PAGES = {"parametres": ("settings", "preferences"), "reglages": ("settings", "preferences"), "options": ("settings", "preferences"), "extensions": ("extensions", "addons"), "telechargements": ("downloads", "downloads"), "mots de passe": ("password-manager/passwords", "logins")}
_RANG = {"premier": 1, "deuxieme": 2, "second": 2, "troisieme": 3, "quatrieme": 4, "cinquieme": 5, "sixieme": 6, "septieme": 7, "huitieme": 8, "neuvieme": 9, "dixieme": 10}
_CHIFFRE = {"un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}
_ONGLET_N = re.compile(r"(?:va|aller|passe|ouvre|reviens|retourne|affiche|mets(?:[- ]toi)?)(?:[- ]moi)? (?:au |sur le |a l'|sur l'|le |l')?(?:(?P<r>" + "|".join(_RANG) + r") onglet|onglet (?:numero )?(?P<c>\d+|" + "|".join(_CHIFFRE) + r"))")
_ONGLET_NOM = re.compile(r"(?:va|aller|passe|reviens|retourne|affiche|bascule)(?:[- ]moi)? (?:a |sur )?(?:l')?onglet (?:de |du |d'|qui parle de )?(?P<n>(?!suivant|precedent|d'avant|d'apres|apres$|avant$|de (?:gauche|droite)|a (?:gauche|droite)).{2,40})")
_COPIE = re.compile(r"copie[rz]?(?:[- ]moi)? (?:l'adresse|le lien|l'url)(?: (?:de |du )?(?:la |cette |ce )?(?:page|site))?")
_RETOUR = re.compile(r"(?:reviens|retourne|recule|va) (?:de |d')?(?P<c>\d|deux|trois|quatre|cinq) (?:pages?|fois)(?: en arriere)?")
_HAUT = re.compile(r"(?!remonte en haut de la page$)(?:remonte[rz]?|reviens|retourne[rz]?|va|monte[rz]?) (?:tout )?(?:en haut|au debut|au sommet)(?: de (?:la |cette )page)?|(?:tout )?en haut de la page")
_BAS = re.compile(r"(?:descends|descendre) (?:tout )?en bas(?: de (?:la |cette )page)?")
_ROUVRE = re.compile(r"(?:rouvre[rz]?|reouvre[rz]?|remets?|restaure[rz]?|recupere[rz]?) (?:mes |les |l'|le dernier |mon dernier )?onglets?(?: fermes?)?")
_STOP_LIRE = re.compile(r"(?:arrete|stoppe|cesse)(?: de)? (?:lire|la lecture(?: de la page)?|ta lecture)")
_VITESSE = re.compile(r"(?:(?:mets|passe|regle|lis)(?:[- ]moi)? )?(?:la |cette )?(?:video )?(?:en |a |a la )?vitesse (?P<v>normale|0[.,]5|0[.,]75|1[.,]25|1[.,]5|1[.,]75|1|2|un|deux|double|une fois et demie)(?: (?:sur |de )?(?:youtube|la video))?|"
                      r"remets (?:la )?vitesse (?P<n>normale) (?:de |sur )(?:la video|youtube)|(?P<a>accelere|ralentis)(?:r)? (?:la |cette )?video|(?:mets )?(?:la )?video (?P<b>plus vite|moins vite|plus lentement)")
_CONSENT = re.compile(r"\b(?:pause|lecture|play|video|vitesse|plein ecran|publicite|pub|sous-titres|avance|recule|chanson|clip)\b")
RETOUR_YT = "YouTube demande d'abord ton accord sur les cookies : clique toi-même sur « Tout accepter » ou « Tout refuser », comme tu préfères. Ensuite, redemande-le-moi."


def _devant_titre():
    import jarvis_fenetres, jarvis_pratique
    h = jarvis_pratique._premiere_fenetre()
    return (h, jarvis_fenetres._texte(h) or "") if h else (None, "")


def _copier(texte):
    import jarvis_ecran
    return jarvis_ecran.ecrire_presse_papiers(texte)


def _touches(*codes):
    import jarvis_pratique
    return jarvis_pratique.touches(*codes)


def _chercher_mot(mot):
    """Ctrl+F, puis le mot est écrit dans la case de recherche du navigateur."""
    dit = N._envoyer((CTRL, 0x46), "de chercher « " + mot + " » dans la page : les endroits trouvés sont en couleur")
    if not dit.startswith("J'ai demandé"):
        return dit
    programme = N._navigateur_devant()

    def ecrire():
        time.sleep(0.45)
        if programme and N._navigateur_devant() == programme:
            from jarvis_commandes_base import taper
            taper(mot)
            _touches(0x0D)
    threading.Thread(target=ecrire, daemon=True).start()
    return dit


_DOCUMENTS = {"winword", "excel", "powerpnt", "acrobat", "acrord32", "notepad", "notepad++", "wordpad", "write", "soffice", "soffice.bin", "onenote", "sumatrapdf", "foxitpdfreader", "code"}


def _document_devant():
    """Un document est devant : « la page », c'est la sienne."""
    import jarvis_web
    return str(jarvis_web._programme_actif() or "").lower() in _DOCUMENTS


def _onglet_nomme(nom):
    """L'onglet qui porte ce nom, trouvé dans la barre d'onglets du navigateur de devant."""
    import jarvis_web as W
    if not N._navigateur_devant():
        return "Mets d'abord le navigateur au premier plan, puis redemande-le-moi. " + N.RIEN
    try:
        onglets = [e for e in W._elements_visibles(hors_ecran=True) if e.genre == 50019 and not e.dans_page]
    except Exception as erreur:
        print("Onglets :", type(erreur).__name__)
        onglets = []
    if not onglets:
        return "Je n'arrive pas à lire les noms des onglets de ce navigateur. Dis plutôt « onglet suivant », ou « va au deuxième onglet »."
    notes = sorted(((W._note(nom, e.nom), i) for i, e in enumerate(onglets)), reverse=True)
    if notes[0][0] < 0.78:
        return f"Je ne vois pas d'onglet « {nom} ». Je n'ai pas bougé."
    e = onglets[notes[0][1]]
    try:
        motif = e.brut.GetCurrentPattern(10010)                  # « SelectionItem » : choisir l'onglet, sans la souris
        motif.QueryInterface(W._UIA.IUIAutomationSelectionItemPattern).Select()
    except Exception:
        W._activer(e)
    return f"Voilà l'onglet {re.split(r' [-–—|] ', e.nom)[0][:60]}."


def _vitesse(m):
    h, titre = _devant_titre()
    if "youtube" not in titre.lower() or not N._navigateur_devant():
        return "Je ne vois pas de vidéo YouTube devant. Mets la vidéo devant, puis redemande-le-moi. " + N.RIEN
    plus, moins = (MAJ, 0xBE), (MAJ, 0xBC)                         # Maj+; et Maj+, : les raccourcis de YouTube
    if m["a"] or m["b"]:
        vite = (m["a"] == "accelere") or m["b"] == "plus vite"
        return "J'ai demandé à YouTube d'aller " + ("un peu plus vite." if vite else "un peu moins vite.") if _touches(*(plus if vite else moins)) == 4 else "Je n'ai pas pu envoyer la commande à YouTube."
    v = (m["v"] or "normale").replace(",", ".")
    v = {"normale": 1.0, "un": 1.0, "deux": 2.0, "double": 2.0, "une fois et demie": 1.5}.get(v) or float(v)
    ok = all(_touches(*moins) == 4 for _ in range(8)) and all(_touches(*plus) == 4 for _ in range(round((v - 0.25) / 0.25)))
    if not ok:
        return "Je n'ai pas pu envoyer la commande à YouTube."
    return "J'ai demandé à YouTube la vitesse normale." if v == 1 else f"J'ai demandé à YouTube la vitesse {('%g' % v).replace('.', ',')}."


def commande(t, lire_adresse=None):
    """La réponse, ou None. t : la demande telle qu'elle a été dite."""
    s = N._simple(t)
    if not s or len(s) > 120:
        return None
    if _CONSENT.search(s) and len(s.split()) <= 9:
        titre = _devant_titre()[1]
        if re.match(r"(?i)\W*avant d['’]acc[ée]der [àa] youtube|before you continue to youtube", titre):
            return RETOUR_YT
    if not _PAS_MOT.search(s):
        for motif in _MOT:
            m = motif.fullmatch(s)
            if m:
                mot = _vrais_mots(t, m["mot"])
                return _chercher_mot(mot)
    m = _TRADUIRE.fullmatch(s)
    if m:
        import jarvis_sites_perso, jarvis_web
        adresse = (lire_adresse or jarvis_sites_perso.adresse_de_la_page)()
        if not adresse:
            return "Mets d'abord la page à traduire devant, dans ton navigateur, puis redemande-le-moi."
        if not re.match(r"https?://", adresse):
            adresse = "https://" + adresse
        if re.match(r"https?://(?:localhost|127\.|192\.168\.|10\.)", adresse):
            return "Cette page est sur ton réseau : Google Traduction ne peut pas la lire."
        jarvis_web.ouvrir_devant("https://translate.google.com/translate?sl=auto&tl=" + _LANGUES[m["l"] or "francais"] + "&u=" + urllib.parse.quote(adresse, safe=""))
        return "J'ouvre la page traduite avec Google Traduction. Les pages qui demandent un mot de passe ne peuvent pas être traduites."
    m = _REGLAGES.fullmatch(s)
    if m:
        return _page_du_navigateur(m)
    m = _ONGLET_N.fullmatch(s)
    if m:
        n = _RANG[m["r"]] if m["r"] else _CHIFFRE.get(m["c"]) or int(m["c"])
        if n < 1 or n > 8:
            return "Je ne peux aller directement qu'aux huit premiers onglets. Pour les autres : « onglet suivant », ou « va à l'onglet » suivi de son nom."
        return N._envoyer((CTRL, 0x30 + n), f"d'aller à l'onglet {n}")
    if _COPIE.fullmatch(s):
        import jarvis_sites_perso
        adresse = (lire_adresse or jarvis_sites_perso.adresse_de_la_page)()
        if not adresse:
            return "Mets d'abord la page devant, dans ton navigateur, puis redemande-le-moi."
        _copier(adresse if re.match(r"https?://", adresse) else "https://" + adresse)
        return "L'adresse de la page est copiée. Pour la mettre quelque part : contrôle V."
    m = _RETOUR.fullmatch(s)
    if m:
        n = _CHIFFRE.get(m["c"]) or int(m["c"])
        dit = N._envoyer((ALT, 0x25), f"de revenir {n} pages en arrière")
        if dit.startswith("J'ai demandé"):
            def suite():
                for _ in range(n - 1):
                    time.sleep(0.6)
                    if not N._navigateur_devant():
                        return
                    _touches(ALT, 0x25)
            threading.Thread(target=suite, daemon=True).start()
        return dit
    if _HAUT.fullmatch(s) and (N._navigateur_devant() or ("page" in s and not _document_devant())):
        return N._envoyer((CTRL, 0x24), "d'aller tout en haut de la page")
    if _BAS.fullmatch(s) and (N._navigateur_devant() or ("page" in s and not _document_devant())):
        return N._envoyer((CTRL, 0x23), "d'aller tout en bas de la page")
    if _ROUVRE.fullmatch(s) and N._navigateur_devant():
        return N._envoyer((CTRL, MAJ, 0x54), "de rouvrir le dernier onglet fermé")
    m = _VITESSE.fullmatch(s)
    if m and not (m["v"] and "video" not in s and "youtube" not in s and "youtube" not in _devant_titre()[1].lower()):
        return _vitesse(m)
    m = _ONGLET_NOM.fullmatch(s)
    if m:
        return _onglet_nomme(_vrais_mots(t, m["n"]))
    return None


def _vrais_mots(t, morceau):
    """Le morceau trouvé sans accents, avec les vrais mots de la personne."""
    brut = " ".join(str(t).replace("’", "'").split())
    sans = "".join(__import__("unicodedata").normalize("NFD", c)[0].lower()[:1] or c for c in brut)
    i = sans.find(morceau)
    return brut[i:i + len(morceau)] if i >= 0 else morceau


def _page_du_navigateur(m):
    import jarvis_web as W
    if N._restreint() and m["p"] in ("mots de passe", "extensions"):
        return "Je n'ouvre pas cette page avec ce profil."
    if m["n"] == "navigateur":
        programme = N._navigateur_devant() or W.navigateur_par_defaut()["programme"]
    else:
        programme = N._NOMMES[m["n"]]
    if not W.navigateur_installe(programme):
        return f"{N._NOMS.get(programme, 'Ce navigateur')} n'est pas installé sur ce PC."
    chrome, renard = _PAGES[m["p"]]
    nom = W.lancer_navigateur(("about:" + renard) if programme in ("firefox", "librewolf", "waterfox") else "chrome://" + chrome, programme=programme)
    dit = {"parametres": "ses paramètres", "reglages": "ses réglages", "options": "ses réglages", "extensions": "ses extensions", "telechargements": "ses téléchargements", "mots de passe": "ses mots de passe enregistrés"}[m["p"]]
    return f"J'ouvre {nom}, avec {dit}." if nom else "Je n'ai pas réussi à ouvrir cette page."


# ---------- Lire une page : sans le message sur les cookies (n° 317) ----------

_COOKIES = re.compile(r"cookies?|traceurs?|nos partenaires|consentement|tout (?:accepter|refuser)|param[ée]trer mes choix|donn[ée]es personnelles|finalit[ée]s", re.I)


def sans_cookies(texte):
    lignes = str(texte or "").split("\n")
    return "\n".join(l for i, l in enumerate(lignes) if not (_COOKIES.search(l) and (i < 15 or i > len(lignes) - 15)))
