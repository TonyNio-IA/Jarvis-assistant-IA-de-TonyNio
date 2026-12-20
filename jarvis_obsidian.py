# -*- coding: utf-8 -*-
"""
Jarvis - notes dans un coffre Obsidian (idée d'un utilisateur, 30/11/2026).

Un coffre Obsidian est un simple dossier de fichiers Markdown (.md) : Jarvis y écrit et y cherche directement,
même si Obsidian n'est pas installé. Trois demandes :
  « note dans mes notes : acheter des piles »   -> ajouté à la fin de la note du jour (jamais rien d'effacé)
  « cherche dans mes notes les piles »          -> les notes qui en parlent, lues à voix haute
  « ouvre ma note du jour »                     -> ouverte dans Obsidian (ou dans l'application des .md)

Désactivé par défaut : chaque profil l'active et choisit son dossier dans les Réglages (Personnes > Comptes).
Jarvis ne lit et n'écrit jamais en dehors de ce dossier, ne remplace ni ne supprime rien, et rien n'est
accessible en mode enfant ni en mode invité. Tant que ce n'est pas activé, « note dans mes notes » et
« cherche dans mes notes » utilisent les notes habituelles de Jarvis.
"""
import datetime
import json
import os
import re
import subprocess
import threading
import time
import unicodedata
import urllib.parse

import jarvis_config

FICHIER = jarvis_config.chemin("obsidian.json")
MAX_FICHIERS = 4000            # fichiers .md lus au plus pendant une recherche
MAX_TAILLE = 1_000_000         # octets lus au plus par note
DUREE_MAX = 4.0                # secondes au plus pour une recherche
_verrou = threading.Lock()

# ---------- réglages (un par profil) ----------


def _profil():
    try:
        import jarvis_profils
        return jarvis_profils.actif() or "_principal"
    except Exception:
        return "_principal"


def _tout():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def reglages():
    """{"actif": bool, "dossier": str} pour le profil en cours."""
    with _verrou:
        r = _tout().get(_profil()) or {}
    return {"actif": bool(r.get("actif")), "dossier": str(r.get("dossier") or "")}


def regler(actif=None, dossier=None):
    with _verrou:
        d = _tout()
        r = d.get(_profil()) or {}
        if actif is not None:
            r["actif"] = bool(actif)
        if dossier is not None:
            if os.path.normcase(str(dossier)) != os.path.normcase(str(r.get("dossier") or "")):
                r.pop("memoire", None)            # autre coffre : la note de mémoire repart de zéro (rien n'est oublié)
            r["dossier"] = str(dossier)
        d[_profil()] = r
        provisoire = FICHIER + ".tmp"
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(provisoire, FICHIER)


def etat_memoire():
    """Ce que Jarvis a écrit la dernière fois dans la note « Mémoire de Jarvis » : {"lignes": [...], "date": mtime},
    ou None s'il ne l'a encore jamais écrite pour ce profil et ce coffre."""
    with _verrou:
        e = (_tout().get(_profil()) or {}).get("memoire")
    return e if isinstance(e, dict) and isinstance(e.get("lignes"), list) else None


def garder_etat_memoire(lignes, fichiers, themes=()):
    """lignes : les souvenirs écrits ; fichiers : la signature des notes de thème (noms et dates) ; themes : leurs noms."""
    with _verrou:
        d = _tout()
        r = d.get(_profil()) or {}
        nouveau = {"lignes": list(lignes), "fichiers": fichiers, "themes": list(themes)}
        if r.get("memoire") == nouveau:
            return                              # rien n'a changé : on ne réécrit pas le fichier toutes les 4 secondes
        r["memoire"] = nouveau
        d[_profil()] = r
        provisoire = FICHIER + ".tmp"
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(provisoire, FICHIER)


def dossier_refuse(chemin):
    """Raison de refuser ce dossier (None s'il convient)."""
    if not chemin or not os.path.isdir(chemin):
        return "Ce dossier n'existe pas."
    reel = os.path.realpath(chemin)
    if len(reel.rstrip("\\/")) <= 2:                       # « C: » : tout un disque
        return "Choisis un dossier précis, pas tout un disque."
    interdits = [os.environ.get(v, "") for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "USERPROFILE")]
    if any(i and os.path.normcase(reel) == os.path.normcase(os.path.realpath(i)) for i in interdits):
        return "Choisis le dossier de tes notes, pas un dossier de Windows ni tout ton dossier personnel."
    return None


def est_coffre(chemin):
    return bool(chemin) and os.path.isdir(os.path.join(chemin, ".obsidian"))


def _enfant_ou_invite():
    try:
        import jarvis_enfant
        if jarvis_enfant.actif():
            return True
    except Exception:
        pass
    try:
        import jarvis_extras
        if jarvis_extras.invite():
            return True
    except Exception:
        pass
    try:
        import jarvis_profils
        ident = jarvis_profils.actif()
        if ident and (jarvis_profils._lire().get(ident) or {}).get("enfant"):
            return True
    except Exception:
        pass
    return False


# ---------- sécurité : jamais en dehors du coffre ----------

def _dans(coffre, chemin):
    base = os.path.normcase(os.path.realpath(coffre))
    cible = os.path.normcase(os.path.realpath(chemin))
    return cible == base or cible.startswith(base.rstrip("\\/") + os.sep)


# ---------- la note du jour ----------

def _format_du_jour(coffre):
    """Dossier et nom de la note du jour, comme dans Obsidian (module « Notes quotidiennes ») s'il est réglé."""
    dossier, modele = "", "YYYY-MM-DD"
    try:
        with open(os.path.join(coffre, ".obsidian", "daily-notes.json"), encoding="utf-8") as f:
            d = json.load(f)
        dossier = str(d.get("folder") or "").strip().strip("/\\")
        modele = str(d.get("format") or "").strip() or modele
    except (OSError, ValueError, AttributeError):
        pass
    if not re.fullmatch(r"(?:YYYY|YY|MM|DD|[-_ ./])+", modele):    # format trop particulier : celui par défaut
        modele = "YYYY-MM-DD"
    nom = modele
    for jeton, code in (("YYYY", "%Y"), ("YY", "%y"), ("MM", "%m"), ("DD", "%d")):
        nom = nom.replace(jeton, code)
    return dossier, nom


def note_du_jour(coffre, jour=None):
    jour = jour or datetime.date.today()
    dossier, nom = _format_du_jour(coffre)
    relatif = jour.strftime(nom).strip("/. ") + ".md"
    chemin = os.path.join(coffre, *[p for p in dossier.split("/") if p], *relatif.split("/"))
    if not _dans(coffre, chemin):
        chemin = os.path.join(coffre, jour.strftime("%Y-%m-%d") + ".md")
    return chemin


def ajouter(coffre, texte):
    """Ajoute une ligne à la fin de la note du jour (la crée si besoin). Ne remplace jamais rien."""
    chemin = note_du_jour(coffre)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    if not _dans(coffre, chemin):
        raise OSError("hors du coffre")
    debut = ""
    try:
        with open(chemin, "rb") as f:
            f.seek(0, 2)
            if f.tell():
                f.seek(-1, 2)
                debut = "" if f.read(1) == b"\n" else "\n"
    except OSError:
        pass
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(debut + "- " + time.strftime("%H:%M") + " " + texte.strip() + "\n")
    return chemin


# ---------- recherche ----------

def _simple(t):
    t = unicodedata.normalize("NFD", t.lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_VIDES = {"le", "la", "les", "l", "de", "des", "du", "d", "un", "une", "mes", "mon", "ma", "sur", "a", "au", "aux",
          "et", "en", "pour", "propos", "sujet", "concernant", "que", "qu", "j", "ai", "note", "notes", "ecrit", "mot",
          "mots", "ce", "ca", "cela", "quoi", "parle", "parlent", "qui"}


def mots_cherches(requete):
    return [m for m in re.findall(r"[a-z0-9]+", _simple(requete)) if m not in _VIDES and len(m) > 1]


def _sans_markdown(ligne):
    ligne = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", ligne)
    ligne = re.sub(r"\[\[([^\]]+)\]\]", r"\1", ligne)
    ligne = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", ligne)
    ligne = re.sub(r"^\s*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|#{1,6}\s+|>\s+|\d+\.\s+)", "", ligne)
    return re.sub(r"[*_`~=]{1,3}", "", ligne).strip()


def chercher(dossier, requete, maximum=3):
    """([(titre, ligne trouvée, chemin)], nombre total) : les notes qui contiennent tous les mots cherchés,
    les plus riches d'abord."""
    mots = mots_cherches(requete)
    if not mots:
        return [], 0
    trouves = []
    debut, lus = time.time(), 0
    for racine, sous, fichiers in os.walk(dossier, followlinks=False):
        sous[:] = [s for s in sous if not s.startswith(".") and not os.path.islink(os.path.join(racine, s))]
        for nom in fichiers:
            if not nom.lower().endswith(".md"):
                continue
            chemin = os.path.join(racine, nom)
            lus += 1
            if lus > MAX_FICHIERS or time.time() - debut > DUREE_MAX:
                break
            try:
                if os.path.islink(chemin) or os.path.getsize(chemin) > MAX_TAILLE or not _dans(dossier, chemin):
                    continue
                with open(chemin, encoding="utf-8", errors="replace") as f:
                    texte = f.read()
            except OSError:
                continue
            titre = nom[:-3]
            entier = _simple(titre + "\n" + texte)
            if not all(m in entier for m in mots):
                continue
            meilleure, score_ligne = "", 0
            for ligne in texte.splitlines():
                propre = _sans_markdown(ligne)
                s = sum(m in _simple(propre) for m in mots)
                if s > score_ligne and len(propre) > 2:
                    meilleure, score_ligne = propre, s
            trouves.append((sum(entier.count(m) for m in mots), os.path.getmtime(chemin), titre, meilleure, chemin))
        if lus > MAX_FICHIERS or time.time() - debut > DUREE_MAX:
            break
    trouves.sort(key=lambda x: (-x[0], -x[1]))
    return [(t, l, c) for _, _, t, l, c in trouves[:maximum]], len(trouves)


def _court(ligne, n=140):
    return ligne if len(ligne) <= n else ligne[:n].rsplit(" ", 1)[0] + "…"


# ---------- ouvrir dans Obsidian ----------

def obsidian_installe():
    """Vrai si Obsidian est installé. 1.85 (PC de test, 01/12/2026) : le lien « obsidian:// » n'est inscrit dans Windows
    qu'au PREMIER lancement d'Obsidian ; juste après l'installation, seul le programme est là. On regarde donc aussi le
    programme lui-même et la liste des programmes installés de Windows."""
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", "")):
        if base and os.path.isfile(os.path.join(base, *(("Programs",) if base == os.environ.get("LOCALAPPDATA") else ()),
                                                "Obsidian", "Obsidian.exe")):
            return True
    try:
        import winreg
    except ImportError:
        return False
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "obsidian"))
        return True
    except OSError:
        pass
    chemin = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    for ruche in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(ruche, chemin) as cle:
                for i in range(winreg.QueryInfoKey(cle)[0]):
                    try:
                        with winreg.OpenKey(cle, winreg.EnumKey(cle, i)) as sous:
                            if str(winreg.QueryValueEx(sous, "DisplayName")[0]).startswith("Obsidian"):
                                return True
                    except OSError:
                        continue
        except OSError:
            continue
    return False


def _identifiant_coffre(coffre):
    """Identifiant du coffre dans Obsidian (s'il le connaît déjà), lu dans %APPDATA%\\obsidian\\obsidian.json."""
    try:
        with open(os.path.join(os.environ.get("APPDATA", ""), "obsidian", "obsidian.json"), encoding="utf-8") as f:
            coffres = (json.load(f) or {}).get("vaults") or {}
        voulu = os.path.normcase(os.path.realpath(coffre))
        for ident, infos in coffres.items():
            if os.path.normcase(os.path.realpath(str((infos or {}).get("path") or ""))) == voulu:
                return ident
    except Exception:
        pass
    return None


def coffres_connus():
    """[(nom, chemin)] des coffres qu'Obsidian connaît sur ce PC (le plus récent d'abord), seulement ceux qui existent."""
    try:
        with open(os.path.join(os.environ.get("APPDATA", ""), "obsidian", "obsidian.json"), encoding="utf-8") as f:
            coffres = (json.load(f) or {}).get("vaults") or {}
    except Exception:
        return []
    liste = []
    for infos in coffres.values():
        chemin = str((infos or {}).get("path") or "")
        if chemin and os.path.isdir(chemin):
            liste.append((float((infos or {}).get("ts") or 0), os.path.basename(chemin.rstrip("\\/")) or chemin, chemin))
    liste.sort(reverse=True)
    return [(nom, chemin) for _, nom, chemin in liste]


def dossier_documents():
    """Le dossier Documents de Windows (même s'il a été déplacé, par exemple dans OneDrive)."""
    try:
        import ctypes
        tampon = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, tampon) == 0 and os.path.isdir(tampon.value):
            return tampon.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def ouvrir_note(coffre, chemin):
    """Dans Obsidian si le coffre y est connu, sinon avec l'application des .md, sinon le Bloc-notes."""
    ident = _identifiant_coffre(coffre) if obsidian_installe() else None
    if ident:
        relatif = os.path.relpath(chemin, coffre).replace("\\", "/")
        if relatif.lower().endswith(".md"):
            relatif = relatif[:-3]
        lien = "obsidian://open?vault=" + urllib.parse.quote(ident, safe="") + "&file=" + urllib.parse.quote(relatif, safe="")
        try:
            os.startfile(lien)
            return "Obsidian"
        except OSError:
            # jamais encore ouvert : le lien « obsidian:// » n'existe pas encore ; on lance Obsidian, qui l'inscrit
            exe = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Obsidian", "Obsidian.exe")
            if os.path.isfile(exe):
                subprocess.Popen([exe, lien])
                return "Obsidian"
    try:
        os.startfile(chemin)
        return ""
    except OSError:
        subprocess.Popen(["notepad.exe", chemin])
        return "le Bloc-notes"


# ---------- les notes habituelles de Jarvis (quand Obsidian n'est pas activé) ----------

def _fichier_notes():
    import sys
    m = sys.modules.get("jarvis_commandes")
    return getattr(m, "FICHIER_NOTES", None) or jarvis_config.chemin("notes.txt")


def _ajouter_note_jarvis(texte):
    import jarvis_notes
    with jarvis_notes.VERROU, open(_fichier_notes(), "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m/%Y %H:%M") + " : " + texte.strip() + "\n")
    return "C'est noté."


def _chercher_notes_jarvis(requete):
    mots = mots_cherches(requete)
    try:
        with open(_fichier_notes(), encoding="utf-8") as f:
            notes = [l.split(" : ", 1)[-1].strip() for l in f if l.strip()]
    except OSError:
        notes = []
    if not mots:
        return "Dis-moi ce que je dois chercher dans tes notes."
    bonnes = [n for n in notes if all(m in _simple(n) for m in mots)]
    if not bonnes:
        return f"Je n'ai rien trouvé sur « {requete} » dans tes notes."
    bonnes = bonnes[-3:][::-1]
    debut = "J'ai trouvé une note : " if len(bonnes) == 1 else f"J'ai trouvé {len(bonnes)} notes. "
    return debut + " ".join(n if n.endswith((".", "!", "?")) else n + "." for n in bonnes)


# ---------- les demandes ----------

_J = r"^\W*(?:jarvis\W+)?"
_OU_OBS = r"(?:obsidian|mon coffre(?: obsidian)?|le coffre(?: obsidian)?|mes notes obsidian|ma note du jour|la note du jour|ma note d'aujourd'hui)"
_OU = r"(?:mes notes obsidian|mes notes|" + _OU_OBS[3:]     # 2.17 : le plus long d'abord (« mes notes obsidian le mot X »)
_VERBE_AJOUT = r"(?:note|notes|prends note|ajoute|rajoute|[ée]cris|[ée]crit|[ée]crire|[ée]crivez|mets|inscris|enregistre|garde)"
_AJOUT = (re.compile(_J + _VERBE_AJOUT + r"(?: [çc]a| cela)?\s+(?:dans|à|a|sur|en)\s+(?P<ou>" + _OU + r")\s*[:,]?\s*(?:que |qu')?(?P<x>.+)$"),
          re.compile(_J + r"(?:dans|sur) (?P<ou>" + _OU + r")\s*[:,]?\s*" + _VERBE_AJOUT + r"\s*[:,]?\s*(?:que |qu')?(?P<x>.+)$"),
          re.compile(_J + _VERBE_AJOUT + r"\s+(?:que |qu')?(?P<x>.+?)\s+(?:dans|à|a|sur)\s+(?P<ou>" + _OU + r")$"),
          # « ajoute mes notes que... » : le « à » n'est pas toujours entendu (essais du 30/11/2026)
          re.compile(_J + r"(?:ajoute|rajoute)\s+(?P<ou>mes notes|ma note du jour)\s*[:,]?\s*(?:que |qu')?(?P<x>.+)$"))
_VERBE_CHERCHE = r"(?:cherche|recherche|trouve|retrouve)(?:[- ]moi)?"
_CHERCHE = (re.compile(_J + _VERBE_CHERCHE + r"\s+(?:dans|parmi)\s+(?P<ou>" + _OU + r")\s*[:,]?\s*(?:ce que j'ai (?:not[ée]|[ée]crit) sur |"
                       r"les notes (?:sur|qui parlent de) |le mot |les mots |)(?P<x>.+)$"),
            re.compile(_J + _VERBE_CHERCHE + r"\s+(?P<x>.+?)\s+(?:dans|parmi)\s+(?P<ou>" + _OU + r")$"),
            re.compile(_J + r"(?:dans|parmi) (?P<ou>" + _OU + r")\s*[:,]?\s*" + _VERBE_CHERCHE + r"\s+(?P<x>.+)$"),
            re.compile(_J + r"(?:qu'est[- ]ce que|est[- ]ce que|qu'est-ce qu') ?j'ai (?:not[ée]|[ée]crit) (?:sur|à propos de|au sujet de|"
                       r"concernant|pour) (?P<x>.+?)(?:\s+(?:dans|sur) (?P<ou>" + _OU + r"))?$"))
_OUVRIR_JOUR = re.compile(_J + r"(?:ouvre|ouvrir|affiche|lance|ouvrez)(?:[- ]moi)?[\s,]+(?:ma|la|mes) notes?[\s,]+(?:du jour|d'aujourd'hui|quotidienne)$")
# « lis-moi ma note du jour », aussi entendu « lit moi ma note du jour », « moi ma note du jour » ou « ma note du jour » seul
_LIRE_JOUR = re.compile(_J + r"(?:(?:lis|relis|lire|lit|dis|montre|qu'est-ce qu'il y a dans)(?:[- ]moi)?[\s,]+|moi[\s,]+)?"
                        r"(?:ma|la) notes?[\s,]+(?:du jour|d'aujourd'hui|quotidienne)$")


# « active les notes Obsidian », « branche Obsidian », « relie mon coffre Obsidian à Jarvis » : le guide pas à pas
_ACTIVER = re.compile(_J + r"(?:active|activer|activez|allume|branche|brancher|relie|relier|connecte|connecter|configure|configurer|"
                      r"installe|installer|ajoute|mets en place|r[ée]gle|aide-moi [àa] (?:installer|configurer|brancher))"
                      r"(?:[- ]moi)?\s+(?:les |mes |la |le |mon )?(?:notes?\s+(?:d'|de |dans |avec )?obsidian|coffre\s+obsidian|obsidian)"
                      r"(?:\s+(?:à|a|avec|sur) (?:jarvis|toi))?$")


# « ouvre ta mémoire dans Obsidian », « montre-moi la mémoire de Jarvis »
_OUVRIR_MEMOIRE = re.compile(_J + r"(?:ouvre|ouvrir|affiche|montre)(?:[- ]moi)?\s+(?:ta|la|sa) m[ée]moire(?: de jarvis)?"
                             r"(?P<obs>\s+(?:dans|sur|avec) obsidian)?$")


# « comment utiliser Obsidian », « comment ça marche Obsidian », « explique-moi Obsidian », « aide Obsidian »
_AIDE = re.compile(_J + r"(?:comment (?:on |je |tu )?(?:utilise[rs]?|marche|fonctionne|se sert|me sers?|sers?-toi)(?: de)?(?: [çc]a)?|"
                   r"comment [çc]a (?:marche|fonctionne)|explique[sz]?[- ]moi(?: comment (?:marche|fonctionne|utiliser))?|"
                   r"aide(?:[- ]moi)?(?: (?:pour|avec|sur))?|mode d'emploi(?: de| d')?|tuto(?:riel)?(?: de| d')?)"
                   r"\s+(?:(?:les |mes )?notes?\s+)?(?:d'|de |avec )?obsidian(?:\s+avec (?:jarvis|toi))?\s*\??$")


def _ouvrir_aide():
    try:
        import jarvis_aide_obsidian
        jarvis_aide_obsidian.ouvrir()
    except Exception as erreur:
        print("Aide Obsidian :", erreur)
        return None
    return "J'ouvre l'aide : comment utiliser tes notes, ma mémoire et ses thèmes dans Obsidian."


def _ouvrir_guide():
    try:
        import jarvis_guide_obsidian
        jarvis_guide_obsidian.ouvrir()
    except Exception as erreur:
        print("Guide Obsidian :", erreur)
        return "Je n'ai pas pu ouvrir le guide. Tu le trouves dans mes Réglages, rubrique Personnes, Comptes."
    return ("J'ouvre le guide : on relie tes notes à Jarvis en quatre étapes, avec ou sans Obsidian, et je t'explique "
            "tout au fur et à mesure.")


def _obsidian_demande(ou):
    return bool(ou) and ou.strip() != "mes notes"


def _pas_active():
    return ("Les notes Obsidian ne sont pas activées. Dis : active les notes Obsidian, et je te guide pas à pas. "
            "Tu les trouves aussi dans mes Réglages, rubrique Personnes, Comptes.")


def _coffre_ou_message():
    r = reglages()
    if not r["actif"] or not r["dossier"]:
        return None, _pas_active()
    if not os.path.isdir(r["dossier"]):
        return None, (f"Je ne trouve plus le dossier de tes notes ({r['dossier']}). Il est peut-être sur un disque "
                      "débranché. Tu peux le choisir à nouveau dans mes Réglages, rubrique Personnes, Comptes.")
    return r["dossier"], None


def commande(t, brut=None):
    """Renvoie la réponse, ou None si la demande ne concerne pas les notes."""
    try:
        return _commande(t, brut or t)
    except Exception as erreur:
        print("Notes Obsidian :", erreur)
        return "Je n'ai pas pu accéder à tes notes. Le dossier est peut-être protégé ou débranché."


def _texte_libre(brut, motifs):
    """Le texte à noter, avec ses majuscules (pris dans la phrase entendue, pas dans la version en minuscules)."""
    propre = brut.strip().strip(" .!?").replace("’", "'")
    try:                                   # « Écride-da-me-note, ... » : les erreurs d'écoute corrigées, majuscules gardées
        import jarvis_corrections
        propre = jarvis_corrections.corriger(propre).strip(" .!?")
    except Exception:
        pass
    for m in motifs:
        r = m.match(propre.lower())
        if r and len(propre) == len(propre.lower()):
            x = propre[r.start("x"):r.end("x")].strip(" ,:")
            if x:
                return x
    return None


def _commande(t, brut):
    t = t.strip(" .!?")
    if _AIDE.match(t):
        if _enfant_ou_invite():
            return None
        r = reglages()
        if not (r["actif"] and os.path.isdir(r["dossier"])):
            return _ouvrir_guide()                    # pas encore relié : d'abord le guide pas à pas
        return _ouvrir_aide()
    memoire = _OUVRIR_MEMOIRE.match(t)
    if memoire:
        if _enfant_ou_invite():
            return None if not memoire.group("obs") else "La mémoire de Jarvis est réservée aux parents."
        try:
            import jarvis_obsidian_memoire
            r = jarvis_obsidian_memoire.ouvrir()
        except Exception as erreur:
            print("Mémoire dans Obsidian :", erreur)
            r = None
        if r or not memoire.group("obs"):
            return r                                  # sans Obsidian : la commande habituelle de la mémoire répond
        return ("Ma mémoire va dans Obsidian seulement quand Obsidian est installé et que tes notes sont reliées. "
                "Dis : active les notes Obsidian, et je te guide pas à pas.")
    if _ACTIVER.match(t):
        if _enfant_ou_invite():
            return "Les notes Obsidian sont réservées aux parents : demande à un adulte de la maison."
        return _ouvrir_guide()
    ajout = next((m for m in (x.match(t) for x in _AJOUT) if m), None)
    cherche = None if ajout else next((m for m in (x.match(t) for x in _CHERCHE) if m), None)
    ouvrir = None if (ajout or cherche) else _OUVRIR_JOUR.match(t)
    lire = None if (ajout or cherche or ouvrir) else _LIRE_JOUR.match(t)
    if not (ajout or cherche or ouvrir or lire):
        return None
    enfant = _enfant_ou_invite()
    r = reglages()
    actif = r["actif"] and bool(r["dossier"])

    if ajout:
        texte = _texte_libre(brut, _AJOUT) or ajout.group("x").strip(" ,:")
        if len(texte.split()) < 1 or len(texte) < 2:
            return "Que dois-je noter ?"
        if enfant:
            return None if not _obsidian_demande(ajout.group("ou")) else "Les notes Obsidian sont réservées aux parents."
        if not actif:
            if _obsidian_demande(ajout.group("ou")):
                return _pas_active()
            return _ajouter_note_jarvis(texte)
        coffre, message = _coffre_ou_message()
        if message:
            return message
        ajouter(coffre, texte)
        return "C'est noté dans ta note du jour."

    if cherche:
        requete = cherche.group("x").strip(" ,:?")
        ou = cherche.groupdict().get("ou")
        if enfant:
            return "Je ne peux pas chercher dans les notes en mode enfant ni en mode invité."
        if not actif:
            if _obsidian_demande(ou):
                return _pas_active()
            return _chercher_notes_jarvis(requete)
        coffre, message = _coffre_ou_message()
        if message:
            return message
        if not mots_cherches(requete):
            return "Dis-moi ce que je dois chercher dans tes notes."
        resultats, total = chercher(coffre, requete)
        if not resultats:
            return f"Je n'ai trouvé aucune note qui parle de « {requete} »."
        debut = (f"J'ai trouvé une note sur « {requete} »." if total == 1 else
                 f"J'ai trouvé {total} notes sur « {requete} »." + (" Voici les trois principales." if total > 3 else ""))
        morceaux = [f"Dans « {titre} » : {_court(ligne)}" if ligne else f"« {titre} »" for titre, ligne, _ in resultats]
        return debut + " " + " ".join(m if m.endswith((".", "!", "?", "…")) else m + "." for m in morceaux)

    if enfant:
        return "Les notes Obsidian sont réservées aux parents."
    if not actif:
        return _pas_active()
    coffre, message = _coffre_ou_message()
    if message:
        return message
    chemin = note_du_jour(coffre)
    if ouvrir:
        if not os.path.exists(chemin):
            os.makedirs(os.path.dirname(chemin), exist_ok=True)
            if _dans(coffre, chemin):
                open(chemin, "a", encoding="utf-8").close()
        avec = ouvrir_note(coffre, chemin)
        return "J'ouvre ta note du jour" + (f" dans {avec}." if avec else ".")
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            lignes = [_sans_markdown(l) for l in f if _sans_markdown(l)]
    except OSError:
        lignes = []
    if not lignes:
        return "Ta note du jour est vide."
    dernieres = lignes[-8:]
    debut = (f"Ta note du jour a {len(lignes)} lignes. Voici les {len(dernieres)} dernières : " if len(lignes) > 8 else "")
    return debut + " ".join(_court(l) if _court(l).endswith((".", "!", "?", "…")) else _court(l) + "." for l in dernieres)
