# -*- coding: utf-8 -*-
"""
JARVIS - récupération de la version précédente depuis la publication officielle signée (17/12/2026).

Pourquoi : avant une mise à jour, Jarvis garde une copie de ses programmes (dossier version_precedente) pour que le
gardien puisse revenir en arrière si la nouvelle version ne démarre pas. Cette copie peut manquer ou être inutilisable
(constaté à la mise à jour 2.14 : le gardien d'avant l'effaçait trop tôt ; ou fichiers verrouillés, disque plein...).
Ce module refait alors la copie à partir de la publication officielle de la version d'avant, sur GitHub, et ne la
rend utilisable QUE si tout concorde :
  1. le manifeste (manifeste.json) est signé par TonyNio (RSA-3072 / SHA-256, mêmes clés publiques que jarvis_maj) ;
  2. il porte exactement l'étiquette (« v2.14 ») et le numéro de version attendus ;
  3. chaque programme jarvis_*.py de l'archive de la version a EXACTEMENT l'empreinte SHA-256 du manifeste signé,
     aucun n'est en trop, aucun ne manque (jarvis_reacteur / jarvis_gardien / jarvis_claude obligatoires) ;
  4. le numéro VERSION écrit dans jarvis_claude.py est bien celui attendu.
Au moindre doute (pas d'Internet, GitHub en panne, téléchargement coupé, fichier abîmé, signature fausse, disque
presque plein), rien n'est gardé : le gardien continue comme avant. Seuls des fichiers jarvis_*.py sont concernés :
réglages, profils, mémoires et données personnelles ne sont jamais lus, copiés ni modifiés.
Module volontairement autonome (aucun import de Jarvis) : il doit marcher même si la nouvelle version est cassée.
"""

import base64
import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
import zipfile

DEPOT = "TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"
# Mêmes clés PUBLIQUES que jarvis_maj.CLES_PUBLIQUES (un essai vérifie qu'elles restent identiques).
CLES_PUBLIQUES = {
    "principale": ("ybCA8Kk7xHDqWkgiqox/5pdReNlmviBQFcC2l2sBOXRmMqWs6nV58pDSZiu5DoUoRLqiR8GwPuwzvPeyJp1oIKaNp2EMCnfDeSLr2Wenl112c98IuewF71BDR8lNNVCQb4GmSaC7YbTzf+by0cZI8hh9oClVG/x0fzUvTXfmq8R2nEyE+7EJEgnmpXnCiaJfDM8WXbiI+H3N0hdh1I5JdV2QqKzLhG2DcZpa4C+VHSIjnEDV2TgMictz5xKZiFHFBSQxl880q6+cUzRRdSmqBsXWvxfq7Ww+psLcJ+CGj4dz5EfNUBemqzZM5wvTFhyNRoACfGdmhN6txIuA7j8eSgd1fQxvnpc8t+yP66rfABiqv9ffD0Gv3jYNeSYarhuxeg5LAYY/hR+bKrqLO6Vn3a9D90pKjK7WmYYcqG288Ws5x7cMEsbAr6AlwIiyMIPdI6l8OifYqSUFp782RMuP/ZW2kAByXKWsxnY0Al4Y4cX/TrceHaOgQSyZ7qOZD/7P", 65537),
    "secours": ("1EYKlOz7NQHGX/kBSaqUrpuDl7I8id7y91Su5COWL5bN/6qce0D+TFSUg/eom5lBJVlgI2UhdakjQv7BY31MIIqtExqHkixquJgq3fvcaAHfbJ4YSNLDbW1/FXiBwwdH58cxrSTkeEdKo4HDfUJbxvz8vR4ZxUHFMCsdSZF1qqGr20xqf55eHr6cWIxpfwwYKsm/9pNCb1Tzf2MzQLU/3Ek49BDY1usyHbP1UuaFtMqtbLm5UUXtOn7RWV+oomO7T8/0Hocpb5ck4w2bzgWtSHhNJFI/Eg3BJ9KsaRIn3wJNJOfgUxfN4oIjCQ4xHJJFlmUhLkEq0+uT4kV0lAz/Whpw0md1c5N1XwZqjyPz1QX5ycx/PqijKYmHFRjrRNhS955DEHd2fK/edCHsAkHwI3BxyoTiVng+G3BLfPxpY7p3EON9S/asvB2IuPRbrPLiIk0/qJ3SO+AjubXKVGQVnsx6noxjCV7GfyXvh8BW5lDatpbL+iAY1BkPsRhak2lH", 65537),
}
_PREFIXE_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")
TEXTES_SIGNES = (".py", ".md", ".txt", ".json", ".gitignore", ".gitattributes", ".ps1", ".bat", ".cs", ".gs", ".yml",
                 ".yaml", ".html", ".css", ".js")
OBLIGATOIRES = ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py")
LIBRE_MINIMUM_MO = 300            # place libre exigée avant de télécharger (l'archive de la version fait ~20 Mo)
TAILLE_MAX_MO = 400               # une archive plus grosse n'est pas la bonne : on arrête
DELAI_TOTAL_S = 420               # 7 minutes au plus pour tout télécharger
DELAI_LECTURE_S = 45              # sans aucune donnée pendant 45 s : coupé


class Echec(Exception):
    """genre : internet, github, introuvable, disque, signature, version, corrompu, interrompu."""
    def __init__(self, genre, detail):
        super().__init__(f"{genre} : {detail}")
        self.genre, self.detail = genre, detail


def nombres(version):
    return tuple(int(x) for x in re.findall(r"\d+", str(version)))


def version_valide(version):
    return bool(re.fullmatch(r"\d+(?:\.\d+){1,3}", str(version or "")))


def verifier_signature(donnees, signature):
    """Nom de la clé si « signature » (base64) est la signature RSA PKCS#1 v1.5 / SHA-256 de « donnees », sinon None."""
    try:
        brute = base64.b64decode(signature.strip() if isinstance(signature, (bytes, str)) else b"", validate=True)
    except (ValueError, TypeError):
        return None
    attendu_fin = _PREFIXE_SHA256 + hashlib.sha256(donnees).digest()
    for nom, (module64, exposant) in CLES_PUBLIQUES.items():
        n = int.from_bytes(base64.b64decode(module64), "big")
        k = (n.bit_length() + 7) // 8
        if len(brute) != k:
            continue
        s = int.from_bytes(brute, "big")
        if s >= n:
            continue
        em = pow(s, exposant, n).to_bytes(k, "big")
        attendu = b"\x00\x01" + b"\xff" * (k - 3 - len(attendu_fin)) + b"\x00" + attendu_fin
        if hashlib.sha256(em).digest() == hashlib.sha256(attendu).digest():
            return nom
    return None


def empreinte_canonique(nom, donnees):
    """SHA-256 en majuscules ; fichiers texte : fins de ligne ramenées à « \\n » (même calcul qu'à la publication)."""
    if nom.lower().endswith(TEXTES_SIGNES) or os.path.basename(nom).startswith("."):
        donnees = donnees.replace(b"\r\n", b"\n")
    return hashlib.sha256(donnees).hexdigest().upper()


# ---------- réseau (deux fonctions que les essais remplacent) ----------

def _classer(erreur):
    if isinstance(erreur, urllib.error.HTTPError):
        return Echec("github" if erreur.code >= 500 or erreur.code in (403, 429) else "introuvable", f"HTTP {erreur.code}")
    return Echec("internet", f"{type(erreur).__name__} {erreur}"[:160])


def _certificat_refuse(erreur):
    """Python n'a pas pu vérifier le certificat du site (Windows tout neuf : sa liste de certificats n'est pas encore
    complète). Windows lui-même, lui, sait la compléter : on réessaie par lui, toujours avec vérification du certificat."""
    import ssl
    raison = getattr(erreur, "reason", erreur)
    return isinstance(raison, ssl.SSLCertVerificationError) or isinstance(erreur, ssl.SSLCertVerificationError)


def _telecharger_par_windows(adresse, chemin, delai):
    """Téléchargement par PowerShell (certificats vérifiés par Windows). Lève Echec si impossible ; Windows seulement."""
    import subprocess
    if os.name != "nt" or not adresse.startswith("https://"):
        raise Echec("internet", "certificat du site non vérifiable")
    commande = ("$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12,Tls13'; "
                "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri $env:JARVIS_URL "
                "-OutFile $env:JARVIS_SORTIE -UserAgent Jarvis")
    env = dict(os.environ, JARVIS_URL=adresse, JARVIS_SORTIE=chemin)
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", commande], env=env,
                           capture_output=True, timeout=delai, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        raise Echec("internet", f"{type(e).__name__} {e}"[:160])
    if r.returncode != 0 or not os.path.isfile(chemin):
        raise Echec("internet", "téléchargement par Windows impossible")


def telecharger_octets(adresse, timeout=30, maximum=2_000_000):
    """Petit fichier (manifeste, signature) en mémoire."""
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Jarvis"})
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as r:
            donnees = r.read(maximum + 1)
    except (urllib.error.URLError, OSError, ValueError) as e:
        if not _certificat_refuse(e):
            raise _classer(e)
        import tempfile
        provisoire = tempfile.mktemp(prefix="jarvis_dl_")
        try:
            _telecharger_par_windows(adresse, provisoire, max(timeout, 60))
            with open(provisoire, "rb") as f:
                donnees = f.read(maximum + 1)
        except OSError as e2:
            raise _classer(e2)
        finally:
            _supprimer(provisoire)
    if len(donnees) > maximum:
        raise Echec("corrompu", "fichier beaucoup trop gros")
    return donnees


def telecharger_vers(adresse, chemin, maximum_mo=TAILLE_MAX_MO, delai_total=DELAI_TOTAL_S):
    """Archive vers un fichier provisoire (jamais tout en mémoire). Arrêt si trop long, trop gros ou coupé."""
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Jarvis"})
    debut = time.monotonic()
    total = 0
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_LECTURE_S) as r, open(chemin, "wb") as f:
            attendu = r.headers.get("Content-Length")
            while True:
                bloc = r.read(256 * 1024)
                if not bloc:
                    break
                total += len(bloc)
                if total > maximum_mo * 1024 * 1024:
                    raise Echec("corrompu", "archive plus grosse que prévu")
                if time.monotonic() - debut > delai_total:
                    raise Echec("interrompu", "téléchargement trop long")
                f.write(bloc)
            if attendu and attendu.isdigit() and int(attendu) != total:
                raise Echec("interrompu", f"téléchargement coupé ({total} octets sur {attendu})")
    except Echec:
        raise
    except (urllib.error.URLError, OSError, ValueError) as e:
        if not _certificat_refuse(e):
            raise _classer(e)
        _telecharger_par_windows(adresse, chemin, delai_total)             # même contrôles de taille après coup
        total = os.path.getsize(chemin)
        if total > maximum_mo * 1024 * 1024:
            _supprimer(chemin)
            raise Echec("corrompu", "archive plus grosse que prévu")
    return total


# ---------- la récupération ----------

def _place_libre_mo(dossier):
    try:
        return shutil.disk_usage(dossier).free / (1024 * 1024)
    except OSError:
        return None


def _supprimer(chemin):
    try:
        os.remove(chemin)
    except OSError:
        pass


def recuperer(avant, destination, apres=None, libre_minimum_mo=LIBRE_MINIMUM_MO):
    """Refait dans « destination » la copie des programmes jarvis_*.py de la version « avant », prise sur la
    publication officielle et vérifiée. Renvoie {"version", "fichiers", "cle"}. Lève Echec. Un dossier
    « destination » n'existe à la fin que si TOUT a été vérifié (écriture dans un dossier voisin, puis renommage)."""
    if not version_valide(avant):
        raise Echec("version", f"numéro de version illisible : {avant!r}")
    etiquette = f"v{avant}"
    parent = os.path.dirname(os.path.abspath(destination))
    try:
        os.makedirs(parent, exist_ok=True)
    except OSError as e:
        raise Echec("disque", f"{type(e).__name__} {e}"[:160])
    libre = _place_libre_mo(parent)
    if libre is not None and libre < libre_minimum_mo:
        raise Echec("disque", f"{libre:.0f} Mo libres, il en faut au moins {libre_minimum_mo}")
    base = f"https://github.com/{DEPOT}"
    donnees = telecharger_octets(f"{base}/releases/download/{etiquette}/manifeste.json")
    signature = telecharger_octets(f"{base}/releases/download/{etiquette}/manifeste.sig")
    cle = verifier_signature(donnees, signature)
    if not cle:
        raise Echec("signature", "signature du manifeste absente ou fausse")
    try:
        m = json.loads(donnees.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise Echec("corrompu", "manifeste illisible")
    if not isinstance(m, dict) or not isinstance(m.get("code"), dict):
        raise Echec("corrompu", "manifeste incomplet")
    if m.get("etiquette") != etiquette or nombres(m.get("version")) != nombres(avant):
        raise Echec("version", f"le manifeste est celui de {m.get('etiquette')} ({m.get('version')}), pas de {etiquette}")
    attendus = {rel: str(h).upper() for rel, h in m["code"].items()
                if "/" not in rel and rel.startswith("jarvis_") and rel.endswith(".py")}
    for nom in OBLIGATOIRES:
        if nom not in attendus:
            raise Echec("version", f"le manifeste signé ne liste pas {nom}")
    provisoire = destination + ".archive.tmp"
    preparation = destination + ".prep"
    _supprimer(provisoire)
    shutil.rmtree(preparation, ignore_errors=True)
    try:
        telecharger_vers(f"{base}/archive/refs/tags/{etiquette}.zip", provisoire)
        try:
            archive = zipfile.ZipFile(provisoire)
        except (zipfile.BadZipFile, OSError) as e:
            raise Echec("corrompu", f"archive illisible ({e})")
        trouves = {}
        with archive:
            for info in archive.infolist():
                if info.is_dir() or "/" not in info.filename:
                    continue
                rel = info.filename.split("/", 1)[1]
                if "/" in rel or not (rel.startswith("jarvis_") and rel.endswith(".py")):
                    continue
                if rel not in attendus:
                    raise Echec("version", f"{rel} n'est pas dans la version signée")
                try:
                    contenu = archive.read(info)
                except (zipfile.BadZipFile, OSError, RuntimeError, EOFError) as e:
                    raise Echec("corrompu", f"{rel} illisible ({e})")
                if empreinte_canonique(rel, contenu) != attendus[rel]:
                    raise Echec("corrompu", f"{rel} n'a pas l'empreinte de la version signée")
                trouves[rel] = contenu
        manquants = sorted(set(attendus) - set(trouves))
        if manquants:
            raise Echec("corrompu", f"{len(manquants)} programme(s) manquent dans l'archive, dont {manquants[0]}")
        lu = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', trouves["jarvis_claude.py"].decode("utf-8", "replace"))
        if not lu or nombres(lu.group(1)) != nombres(avant):
            raise Echec("version", f"jarvis_claude.py annonce la version {lu.group(1) if lu else '?'}, pas la {avant}")
        os.makedirs(preparation)
        for rel, contenu in trouves.items():
            with open(os.path.join(preparation, rel), "wb") as f:
                f.write(contenu)
        with open(os.path.join(preparation, "version.json"), "w", encoding="utf-8") as f:
            json.dump({"version": avant, "vers": apres, "quand": int(time.time()), "fichiers": len(trouves),
                       "empreintes": {rel: hashlib.sha256(c).hexdigest() for rel, c in trouves.items()},
                       "origine": "publication officielle signée"}, f)
        if os.path.exists(destination):
            # on met l'ancienne copie de côté d'un seul geste : si un fichier est verrouillé, elle reste intacte
            vieille = destination + ".vieille"
            shutil.rmtree(vieille, ignore_errors=True)
            try:
                os.replace(destination, vieille)
            except OSError:
                raise Echec("disque", "l'ancienne copie ne peut pas être remplacée")
            shutil.rmtree(vieille, ignore_errors=True)
        os.replace(preparation, destination)
    except OSError as e:
        raise Echec("disque", f"{type(e).__name__} {e}"[:160])
    finally:
        shutil.rmtree(preparation, ignore_errors=True)
        _supprimer(provisoire)
    return {"version": avant, "fichiers": len(trouves), "cle": cle}
