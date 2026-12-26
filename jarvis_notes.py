"""2.17 (objectif 17) : supprimer UNE note à la voix (« supprime ma dernière note », « efface la note sur le pain »).
Règles : une cible précise et une seule, redite dans la question ; rien n'est supprimé sans un « oui » ; au moment du
« oui » tout est revérifié (même profil, même fichier, même contenu, même note) et le moindre changement annule ;
seules les notes du profil en cours sont lues ; jamais en mode invité ; l'écriture se fait par remplacement du fichier,
puis elle est relue. « Toutes mes notes » d'un coup n'est pas proposé (aucun retour en arrière possible)."""
import hashlib
import tempfile
import threading

VERROU = threading.RLock()
import os
import re
import sys
import unicodedata

_DEBUT = r"^(?:jarvis[ ,]+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|tu pourrais) )?"
_VERBE = r"(?:supprime[rz]?|efface[rz]?|enleve[rz]?|retire[rz]?|oublie[rz]?|jette[rz]?|jeter)(?:[- ]moi)?"
_DERNIERE = re.compile(_DEBUT + _VERBE + r" (?:ma|la) (?:toute )?derniere note(?: que (?:j'ai|je t'ai) (?:prise|dictee|donnee))?$")
_SUJET = re.compile(_DEBUT + _VERBE + r" (?:ma|la) note (?:sur|qui parle (?:de |d'|du |des )|qui dit|a propos (?:de |d'|du |des )|"
                    r"au sujet (?:de |d'|du |des )|concernant|pour) ?(?P<sujet>.+)$")
_TOUTES = re.compile(_DEBUT + _VERBE + r" (?:toutes )?(?:mes|les) notes$")
_VAGUE = re.compile(_DEBUT + _VERBE + r" (?:une|la|ma|cette|des|quelques|plusieurs) notes?$")
_VIDES = {"le", "la", "les", "l", "un", "une", "des", "du", "de", "d", "au", "aux", "a", "et", "mon", "ma", "mes", "que", "qu"}
RIEN = "Je n'ai rien supprimé."
TAILLE_MAXI = 2_000_000


def _simple(s):
    s = unicodedata.normalize("NFD", str(s or "").casefold().replace("’", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w' -]", " ", s).split())


def _mots(s):
    return [m for m in re.split(r"[\s'-]+", _simple(s)) if m and m not in _VIDES]


def _contexte():
    """(profil en cours, invité) ; None si on ne peut pas le savoir (alors on ne supprime rien)."""
    try:
        import jarvis_profils, jarvis_extras
        return str(jarvis_profils.actif() or ""), bool(jarvis_extras.invite())
    except Exception:
        return None


def _lire(chemin):
    """(octets, lignes, positions des notes) du fichier de notes ; None s'il n'est pas un vrai fichier de notes lisible."""
    try:
        if (os.path.basename(chemin).lower() != "notes.txt" or os.path.islink(chemin) or not os.path.isfile(chemin)
                or os.path.getsize(chemin) > TAILLE_MAXI):
            return None
        with open(chemin, "rb") as f:
            brut = f.read()
        lignes = brut.decode("utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return None
    return brut, lignes, [i for i, ligne in enumerate(lignes) if ligne.strip()]


def _contenu(ligne):
    return ligne.split(" : ", 1)[-1].strip()


def _fichier_en_cours():
    module = sys.modules.get("jarvis_commandes")
    return getattr(module, "FICHIER_NOTES", None)


def _supprimer(cible):
    with VERROU:
        return _confirmer(cible)


def _confirmer(cible):
    """Appelée par le « oui ». Tout est revérifié : au moindre écart, rien n'est supprimé."""
    change = "Tes notes ou ton profil ont changé depuis ta demande. " + RIEN
    contexte = _contexte()
    if contexte is None or contexte != (cible["profil"], False):
        return change
    en_cours = _fichier_en_cours()
    if not en_cours or os.path.realpath(en_cours) != cible["chemin"]:
        return change
    lu = _lire(cible["chemin"])
    if lu is None:
        return "Je n'ai pas pu relire tes notes. " + RIEN
    brut, lignes, positions = lu
    if hashlib.sha256(brut).hexdigest() != cible["empreinte"] or cible["position"] not in positions \
            or lignes[cible["position"]] != cible["ligne"]:
        return change
    restantes = lignes[:cible["position"]] + lignes[cible["position"] + 1:]
    provisoire = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=os.path.dirname(cible["chemin"]),
                                         prefix=".jarvis-note-", suffix=".tmp", delete=False) as f:
            provisoire = f.name
            f.write("".join(restantes).encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        # Un éditeur ou un changement de profil peut intervenir pendant l'écriture.
        if (_contexte() != contexte or _fichier_en_cours() != en_cours or
                os.path.realpath(en_cours) != cible["chemin"] or _lire(cible["chemin"]) != lu):
            return change
        import jarvis_donnees
        jarvis_donnees._remplacer(provisoire, cible["chemin"])
        provisoire = None
    except OSError:
        return "Je n'ai pas pu modifier le fichier de notes. " + RIEN
    finally:
        if provisoire:
            try:
                os.remove(provisoire)
            except OSError:
                pass
    relu = _lire(cible["chemin"])
    if relu is None or relu[1] != restantes:
        return "La suppression n'est pas confirmée : vérifie tes notes."
    reste = len(relu[2])
    return (f"C'est fait, j'ai supprimé la note « {_contenu(cible['ligne'])} ». "
            + ("Tu n'as plus aucune note." if not reste else f"Il te reste {reste} note{'s' if reste > 1 else ''}."))


def commande_supprimer(t, chemin, demander_confirmation):
    """La phrase à dire, ou None si la demande n'est pas une suppression de note."""
    s = _simple(t)
    derniere, sujet = _DERNIERE.fullmatch(s), _SUJET.fullmatch(s)
    if not (derniere or sujet or _TOUTES.fullmatch(s) or _VAGUE.fullmatch(s)):
        return None
    if _TOUTES.fullmatch(s):
        return ("Je ne supprime pas toutes les notes d'un coup. Dis « supprime ma dernière note » ou « supprime la note "
                "sur… », suivi de son sujet. " + RIEN)
    if _VAGUE.fullmatch(s):
        return "Quelle note ? Dis « supprime ma dernière note » ou « supprime la note sur… », suivi de son sujet. " + RIEN
    contexte = _contexte()
    if contexte is None:
        return "Je n'ai pas pu vérifier à qui sont ces notes. " + RIEN
    if contexte[1]:
        return "En mode invité, je ne touche pas aux notes. " + RIEN
    if not chemin or not os.path.exists(chemin):
        return "Tu n'as aucune note. " + RIEN
    lu = _lire(chemin)
    if lu is None:
        return "Je n'ai pas pu lire tes notes. " + RIEN
    brut, lignes, positions = lu
    if not positions:
        return "Tu n'as aucune note. " + RIEN
    if derniere:
        position = positions[-1]
    else:
        cherches = _mots(sujet["sujet"])
        if not cherches:
            return "Quelle note ? Dis-moi son sujet. " + RIEN
        trouvees = [p for p in positions if all(m in _mots(_contenu(lignes[p])) for m in cherches)]
        if not trouvees:
            return f"Aucune note ne parle de {sujet['sujet']}. " + RIEN
        if len(trouvees) > 1 and len({" ".join(sorted(_mots(_contenu(lignes[p])))) for p in trouvees}) == 1:
            trouvees = trouvees[-1:]                   # 2.23 (n° 305) : la même note plusieurs fois
        if len(trouvees) > 1:
            return (f"{len(trouvees)} notes parlent de {sujet['sujet']} : je ne sais pas laquelle tu veux. "
                    "Précise son sujet avec d'autres mots. " + RIEN)
        position = trouvees[0]
    cible = {"chemin": os.path.realpath(chemin), "profil": contexte[0], "empreinte": hashlib.sha256(brut).hexdigest(),
             "position": position, "ligne": lignes[position]}
    try:
        demander_confirmation(lambda: _supprimer(cible))
    except Exception:
        return "Je ne peux pas demander de confirmation ici. " + RIEN
    return f"Supprimer la note « {_contenu(lignes[position])} » ? Dis oui pour confirmer."
