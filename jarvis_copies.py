# -*- coding: utf-8 -*-
"""JARVIS 2.23 - la dernière bonne copie des fichiers de la personne (problème n° 129).

Avant, un fichier abîmé (coupure de courant, disque plein) était lu comme « vide » : prénom oublié, rappels cachés,
souvenirs réécrits par-dessus, sans un mot. Ici, pour tous les fichiers personnels d'un coup :
  - verifier()   au démarrage, AVANT que les autres modules lisent leurs fichiers : un fichier illisible est mis de côté et
                 la dernière bonne copie est remise ;
  - rafraichir() pendant que Jarvis tourne : un fichier changé et lisible devient la nouvelle bonne copie ;
  - message()    la phrase à dire, une seule fois.

Vie privée : une seule copie par fichier, remplacée dans la minute. Ce que la personne fait effacer disparaît donc aussi de la
copie, et un fichier supprimé pendant que Jarvis tourne fait supprimer sa copie : rien d'effacé ne revient.
Un fichier OCCUPÉ (antivirus, sauvegarde) n'est jamais pris pour un fichier abîmé : on n'y touche pas.
Ce module n'importe aucun autre module de Jarvis en se chargeant (sauf jarvis_compte, qui n'en importe aucun) : le gardien l'appelle avant tout le reste.
"""
import json
import os
import shutil
import threading
import time

import jarvis_compte

DOSSIER = jarvis_compte.donnees()          # 2.24 : les données du compte Windows en cours
NOM = "copies_fichiers"
ETAT = "restaures.json"
# absents au démarrage : remis seulement pour ceux-là (sans eux, Jarvis ne sait plus à qui il parle)
INDISPENSABLES = ("config.json", "profils.json")
# jamais copiés : secrets, états passagers ou fichiers liés aux rapports (on n'y touche pas)
EXCLUS = {"rapports.json", "telegram.json", "mise_a_jour.json", "reprise.json"}
TAILLE_MAX = 8 * 1024 * 1024
_VERROU = threading.RLock()
_VUS = {}                       # (dossier, nom) -> (date, taille) de la dernière copie faite
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def noms(base=None):
    """Les fichiers JSON de la personne, y compris ceux de chaque profil."""
    base = base or DOSSIER
    try:
        import jarvis_personnels
        liste = [n for n in jarvis_personnels.FICHIERS if n.endswith(".json")]
    except Exception:
        liste = ["config.json", "profils.json", "memoire.json", "rappels.json", "liste.json", "preferences.json"]
    for ici, _, fichiers in os.walk(os.path.join(base, "profils")):
        liste += [os.path.relpath(os.path.join(ici, f), base) for f in fichiers if f.endswith(".json")]
    return [n for n in dict.fromkeys(liste) if os.path.basename(n) not in EXCLUS]


def _copie(base, nom):
    return os.path.join(base, NOM, nom.replace("\\", "__").replace("/", "__"))


def _octets(fichier, essais=10):
    """Le contenu ; None si le fichier n'existe pas ; OSError s'il reste occupé."""
    erreur = None
    for i in range(essais):
        try:
            with open(fichier, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None
        except OSError as e:
            erreur = e
            time.sleep(0.03 * (i + 1))
    raise erreur


def _valeur(brut):
    """Le contenu JSON (dictionnaire ou liste), ou None s'il est abîmé."""
    try:
        v = json.loads(brut.decode("utf-8-sig"))
    except (ValueError, AttributeError):
        return None
    return v if isinstance(v, (dict, list)) else None


def _supprimer(*fichiers):
    for f in fichiers:
        try:
            os.remove(f)
        except OSError:
            pass


def _poser(fichier, brut):
    """Écrit d'un coup : jamais un fichier à moitié écrit."""
    os.makedirs(os.path.dirname(fichier), exist_ok=True)
    provisoire = f"{fichier}.{os.getpid()}-{threading.get_ident()}.tmp"
    try:
        with open(provisoire, "wb") as f:
            f.write(brut)
            f.flush()
            os.fsync(f.fileno())
        for i in range(20):
            try:
                os.replace(provisoire, fichier)
                return
            except PermissionError:
                if i == 19:
                    raise
                time.sleep(0.05)
    finally:
        _supprimer(provisoire)


def _garder(base, nom, brut, etat):
    copie = _copie(base, nom)
    _poser(copie, brut)
    os.utime(copie, ns=(etat.st_mtime_ns, etat.st_mtime_ns))     # la date de la copie = celle du fichier : c'est elle qu'on annonce
    _VUS[(base, nom)] = (etat.st_mtime_ns, etat.st_size)


def _oublier(base, nom):
    _supprimer(_copie(base, nom), _copie(base, nom) + ".abime")
    _VUS.pop((base, nom), None)


def _un_au_demarrage(base, nom):
    fichier, copie = os.path.join(base, nom), _copie(base, nom)
    brut = _octets(fichier)
    if brut is not None and _valeur(brut) is not None:
        etat = os.stat(fichier)
        if etat.st_size <= TAILLE_MAX:
            _garder(base, nom, brut, etat)
        return None
    if brut is None and nom not in INDISPENSABLES:
        _oublier(base, nom)                              # supprimé exprès pendant que Jarvis était fermé : la copie part aussi
        return None
    bonne = _octets(copie)
    if brut and brut.strip():
        _poser(copie + ".abime", brut)                   # rien n'est perdu : l'abîmé est gardé à côté
    if bonne is None or _valeur(bonne) is None:
        return None if brut is None else {"nom": nom, "remis": False}      # absent et sans copie : première installation
    quand = os.stat(copie).st_mtime
    _poser(fichier, bonne)
    return {"nom": nom, "remis": True, "copie": quand}


def verifier(base=None):
    """À appeler avant de charger Jarvis. Renvoie la liste des fichiers remis ou perdus ; ne lève jamais d'erreur."""
    base, faits = base or DOSSIER, []
    with _VERROU:
        for nom in noms(base):
            try:
                r = _un_au_demarrage(base, nom)
            except OSError as e:
                print(f"({nom} est occupé : laissé tel quel. {type(e).__name__})")
                continue
            if r:
                faits.append(r)
                print(f"({nom} était abîmé : " + ("la dernière bonne copie est remise.)" if r["remis"] else "aucune copie à remettre.)"))
        if faits:
            etat = os.path.join(base, NOM, ETAT)
            try:
                _poser(etat, json.dumps((_valeur(_octets(etat)) or []) + faits, ensure_ascii=False).encode("utf-8"))
            except OSError:
                pass
    return faits


def reparer(fichier, base=None):
    """Un fichier trouvé abîmé pendant que Jarvis tourne : remet sa dernière bonne copie. True si c'est fait."""
    base = base or DOSSIER
    nom = os.path.relpath(fichier, base)
    if nom.startswith("..") or os.path.basename(nom) in EXCLUS:
        return False
    with _VERROU:
        copie = _copie(base, nom)
        if not os.path.exists(copie):
            return False
        time.sleep(0.1)                                  # un autre module est peut-être en train de l'écrire
        brut = _octets(fichier)
        if brut is not None and _valeur(brut) is not None:
            return True
        if brut is None or time.time() - os.stat(fichier).st_mtime < 2:
            return False
        bonne = _octets(copie)
        if bonne is None or _valeur(bonne) is None:
            return False
        quand = os.stat(copie).st_mtime
        if brut.strip():
            _poser(copie + ".abime", brut)
        _poser(fichier, bonne)
        etat = os.path.join(base, NOM, ETAT)
        _poser(etat, json.dumps((_valeur(_octets(etat) or b"[]") or []) + [{"nom": nom, "remis": True, "copie": quand}],
                                ensure_ascii=False).encode("utf-8"))
        print(f"({nom} était abîmé : la dernière bonne copie est remise.)")
        return True


def rafraichir(base=None):
    """Pendant que Jarvis tourne (toutes les minutes). Renvoie le nombre de copies refaites."""
    base, n = base or DOSSIER, 0
    with _VERROU:
        for nom in noms(base):
            fichier = os.path.join(base, nom)
            try:
                etat = os.stat(fichier)
                if _VUS.get((base, nom)) == (etat.st_mtime_ns, etat.st_size) or etat.st_size > TAILLE_MAX:
                    continue
                brut = _octets(fichier, 3)
                if brut is not None and _valeur(brut) is not None:
                    _garder(base, nom, brut, etat)
                    _supprimer(_copie(base, nom) + ".abime")
                    n += 1
            except OSError:
                continue
        for nom in noms(base):                           # contenus abîmés gardés à côté : effacés au bout d'une semaine
            cote = os.path.join(base, nom) + ".abime"
            if os.path.exists(cote) and time.time() - os.path.getctime(cote) > 7 * 86400:
                _supprimer(cote)
        for (b, nom) in list(_VUS):                      # supprimé pendant que Jarvis tourne (fichier ou profil) : c'est voulu
            if b == base and not os.path.exists(os.path.join(base, nom)):
                _oublier(base, nom)
    return n


def _jour(t, maintenant):
    a = time.localtime(t)[:3]
    if a == time.localtime(maintenant)[:3]:
        return "de tout à l'heure"
    if a == time.localtime(maintenant - 86400)[:3]:
        return "d'hier"
    return f"du {'1er' if a[2] == 1 else a[2]} {_MOIS[a[1] - 1]}"


def message(base=None, maintenant=None):
    """La phrase à dire une seule fois (elle est effacée en la rendant), ou None."""
    etat = os.path.join(base or DOSSIER, NOM, ETAT)
    with _VERROU:
        try:
            faits = _valeur(_octets(etat)) or []
        except OSError:
            return None
        if not faits:
            return None
        _supprimer(etat)
    remis = {f["nom"]: f for f in faits if f.get("remis")}
    perdus = {f["nom"] for f in faits if not f.get("remis")} - set(remis)
    phrases = []
    if remis:
        jours = {_jour(f["copie"], maintenant or time.time()) for f in remis.values()}
        copie = f"la copie {jours.pop()}" if len(jours) == 1 else "leur dernière bonne copie"
        phrases.append(f"Un de mes fichiers était abîmé, j'ai remis {copie}." if len(remis) == 1 else
                       f"{len(remis)} de mes fichiers étaient abîmés, j'ai remis {copie}.")
    if perdus:
        phrases.append("Un de mes fichiers est abîmé et je n'ai pas de copie : il faudra peut-être refaire un réglage."
                       if len(perdus) == 1 else
                       f"{len(perdus)} de mes fichiers sont abîmés et je n'ai pas de copie : il faudra peut-être refaire des réglages.")
    return " ".join(phrases) or None


def veiller(pas=60.0, base=None):
    """Lance le rafraîchissement en arrière-plan (un seul fil, très léger). Renvoie l'événement qui l'arrête."""
    arret = threading.Event()

    def tourner():
        while not arret.wait(pas):
            try:
                rafraichir(base)
            except Exception as e:
                print("(Copies des fichiers :", type(e).__name__, e, ")")
    threading.Thread(target=tourner, daemon=True, name="copies-fichiers").start()
    return arret


def tout_effacer(base=None):
    """« Efface toutes mes données » : les copies partent aussi."""
    with _VERROU:
        shutil.rmtree(os.path.join(base or DOSSIER, NOM), ignore_errors=True)
        _supprimer(*(os.path.join(base or DOSSIER, n) + ".abime" for n in noms(base)))
        _VUS.clear()
