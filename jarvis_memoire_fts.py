# -*- coding: utf-8 -*-
"""
JARVIS - recherche plein texte dans la mémoire (SQLite FTS5) et archive des conversations (1.74).

memoire.json reste la mémoire principale (faits retenus + fil des 30 derniers échanges). Ce module ajoute, à côté, un fichier
memoire_index.db (SQLite, sur ce PC seulement, dans le dossier du profil actif) qui sert à deux choses :

  - retrouver vite les faits qui parlent d'un sujet, même avec une autre forme du mot (« voiture » / « voitures »,
    « clé » / « cle ») : l'index se reconstruit tout seul à partir de memoire.json s'il a changé ;
  - garder l'archive des échanges au-delà des 30 derniers (5000 au plus), pour répondre à « de quoi on avait parlé sur
    le jardin ? » sans rien demander à Claude : tout se passe sur le PC.

L'archive suit la mémoire : oublier un fait retire les échanges qui le redisent, « efface ta mémoire » ou « efface nos
conversations » la vide. Rien n'est enregistré en mode invité. Ce module ne lève jamais d'erreur vers Jarvis : en cas
de problème, la recherche répond « rien trouvé » et Jarvis continue avec la mémoire habituelle.
"""
import datetime
import hashlib
import os
import re
import sqlite3
import threading
import unicodedata

NOM_BASE = "memoire_index.db"
TAILLE_ARCHIVE = 5000
_verrou = threading.RLock()
_base_forcee = None                 # chemin imposé (essais)

_VIDES = set("""
le la les l un une des de du d et ou que qu qui quoi je j tu t il elle on nous vous ils elles mon ma mes ton ta tes son sa ses
notre nos votre vos leur leurs est es suis sommes sont etait etais ete avait avais avons avions ai as a ont eu en au aux ce cet
cette ces c se s ne n pas plus y sur sous dans pour par avec sans chez vers entre propos sujet concernant parle parles parlé
parlee parler parlons parlait dit dis dire disait demande demandé demandes retrouve retrouver cherche chercher conversation
conversations echange echanges quand moi toi lui me te m si ca cela ceci ici la-bas bien tout tous toute toutes comment
pourquoi combien quel quelle quels quelles deja encore alors donc mais aussi trop tres peu avoir etre faire fait fais
""".split())


def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def mots(texte):
    """Les mots utiles d'une demande (sans accents, sans petits mots, sans doublons, dans l'ordre)."""
    vus, resultat = set(), []
    for m in _simple(texte).split():
        if m in _VIDES or m in vus or not (len(m) >= 3 or m.isdigit()):
            continue
        vus.add(m)
        resultat.append(m)
    return resultat


def _racine(m):
    """Le début d'un mot long (« voitures » et « voiture » se retrouvent) ; un mot court reste entier."""
    return m[:5] if len(m) > 5 else m


def _terme(m):
    return f'"{_racine(m)}"*' if len(m) >= 4 else f'"{m}"'


_index_essai = None


def chemin():
    global _index_essai
    if _base_forcee:
        cible = _base_forcee
    else:
        import jarvis_memoire
        cible = os.path.join(os.path.dirname(jarvis_memoire.FICHIER), NOM_BASE)
    if not (os.environ.get("JARVIS_JOURNAL_ESSAI") or os.environ.get("JARVIS_DONNEES_ESSAI")):
        return cible
    # Certains essais n'isolent que le journal. Ne jamais ouvrir l'index du projet dans ce cas.
    racine = os.path.normcase(os.path.realpath(os.path.dirname(__file__)))
    chemin_reel = os.path.normcase(os.path.realpath(cible))
    if not chemin_reel.startswith(racine + os.sep):
        return cible
    import tempfile
    with _verrou:
        if _index_essai is None:
            _index_essai = tempfile.TemporaryDirectory(prefix="jarvis-index-essai-")
        identifiant = hashlib.sha256(os.fsencode(chemin_reel)).hexdigest()
        return os.path.join(_index_essai.name, identifiant + ".db")


_TOKEN = "tokenize='unicode61 remove_diacritics 2'"


def _connexion():
    c = sqlite3.connect(chemin(), timeout=5)
    c.execute("CREATE TABLE IF NOT EXISTS meta (cle TEXT PRIMARY KEY, valeur TEXT)")
    c.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS faits USING fts5(texte, {_TOKEN})")
    c.execute(f"CREATE VIRTUAL TABLE IF NOT EXISTS echanges USING fts5(date UNINDEXED, demande, reponse, {_TOKEN})")
    return c


def _meta(c, cle):
    ligne = c.execute("SELECT valeur FROM meta WHERE cle=?", (cle,)).fetchone()
    return ligne[0] if ligne else None


def _poser(c, cle, valeur):
    c.execute("INSERT OR REPLACE INTO meta (cle, valeur) VALUES (?,?)", (cle, valeur))


# ---------- les faits ----------

def indices_faits(sujet, textes, n=40):
    """Positions (dans « textes ») des faits qui parlent du sujet, du plus pertinent au moins pertinent."""
    termes = [_terme(m) for m in mots(sujet)]
    if not termes or not textes:
        return []
    try:
        with _verrou:
            c = _connexion()
            try:
                signature = hashlib.sha1("\n".join(textes).encode("utf-8")).hexdigest()
                if _meta(c, "faits") != signature:                  # l'index n'est plus à jour : on le refait
                    with c:
                        c.execute("DELETE FROM faits")
                        c.executemany("INSERT INTO faits (rowid, texte) VALUES (?,?)", list(enumerate(textes)))
                        _poser(c, "faits", signature)
                lignes = c.execute("SELECT rowid FROM faits WHERE faits MATCH ? ORDER BY bm25(faits) LIMIT ?",
                                   (" OR ".join(termes), int(n))).fetchall()
            finally:
                c.close()
        return [int(l[0]) for l in lignes]
    except Exception as erreur:
        print("Mémoire (index) :", erreur)
        return []


# ---------- l'archive des échanges ----------

def amorcer(echanges):
    """Première utilisation : reprend les échanges déjà dans memoire.json (une seule fois par fichier d'index)."""
    try:
        with _verrou:
            c = _connexion()
            try:
                if _meta(c, "amorce"):
                    return
                with c:
                    c.executemany("INSERT INTO echanges (date, demande, reponse) VALUES (?,?,?)",
                                  [(str(e.get("date", "")), str(e.get("demande", "")), str(e.get("reponse", ""))) for e in echanges])
                    _poser(c, "amorce", "oui")
            finally:
                c.close()
    except Exception as erreur:
        print("Mémoire (archive) :", erreur)


def archiver(date, demande, reponse):
    try:
        with _verrou:
            c = _connexion()
            try:
                with c:
                    c.execute("INSERT INTO echanges (date, demande, reponse) VALUES (?,?,?)", (date, demande, reponse))
                    c.execute("DELETE FROM echanges WHERE rowid <= (SELECT MAX(rowid) FROM echanges) - ?", (TAILLE_ARCHIVE,))
            finally:
                c.close()
    except Exception as erreur:
        print("Mémoire (archive) :", erreur)


def compter():
    try:
        with _verrou:
            c = _connexion()
            try:
                return c.execute("SELECT COUNT(*) FROM echanges").fetchone()[0]
            finally:
                c.close()
    except Exception:
        return 0


def purger(parle_de):
    """Retire de l'archive les échanges pour lesquels parle_de(demande, reponse) est vrai. Renvoie leur nombre."""
    try:
        with _verrou:
            c = _connexion()
            try:
                a_retirer = [rowid for rowid, demande, reponse in c.execute("SELECT rowid, demande, reponse FROM echanges").fetchall()
                             if parle_de(demande, reponse)]
                with c:
                    c.executemany("DELETE FROM echanges WHERE rowid=?", [(r,) for r in a_retirer])
                return len(a_retirer)
            finally:
                c.close()
    except Exception as erreur:
        print("Mémoire (archive) :", erreur)
        return 0


def vider():
    try:
        with _verrou:
            c = _connexion()
            try:
                with c:
                    c.execute("DELETE FROM echanges")
                    c.execute("DELETE FROM faits")
                    c.execute("DELETE FROM meta WHERE cle='faits'")
                    _poser(c, "amorce", "oui")          # vidé exprès : on ne reprend pas l'ancien fil
            finally:
                c.close()
        return True
    except Exception as erreur:
        print("Mémoire (archive) :", erreur)
        return False


_VIDES_SUJET = {"decide", "decides", "decidee", "decider", "avait", "avions", "dit", "dite", "parle", "parler", "rappelle", "rappeler", "choisi", "choisir", "prevu", "propos", "sujet", "deja", "conversation",
                "discute", "vu", "fait", "chose", "truc", "derniere", "dernier", "fois", "hier", "avant"}


def chercher_echanges(sujet, n=2):
    """2.23 (n° 266) : un échange n'est rendu que s'il parle vraiment du sujet (tous ses mots importants, ou deux, ou le plus long)."""
    voulus = [m for m in mots(sujet) if _simple(m) not in _VIDES_SUJET]
    if not voulus:
        return []
    noms = [_simple(p) for p in re.findall(r"\b[A-ZÉÈÀ][a-zéèêàîôû]{2,}", str(sujet))]
    gardes = []
    for d, q, r in _chercher_echanges(" ".join(voulus), max(6, int(n) * 3)):
        ligne = _simple(q + " " + r).split()
        trouves = [m for m in voulus if any(x == _simple(m) or (len(m) >= 4 and x.startswith(_racine(_simple(m)))) for x in ligne)]
        if len(trouves) == len(voulus) or len(trouves) >= 2 or max(voulus, key=len) in trouves or any(p in ligne for p in noms):
            gardes.append((d, q, r))
    return gardes[-int(n):]


def _chercher_echanges(sujet, n=2):
    """Les échanges de l'archive qui parlent du sujet : [(date, demande, reponse)], du plus ancien au plus récent."""
    voulus = mots(sujet)
    if not voulus:
        return []
    termes = [_terme(m) for m in voulus]
    try:
        with _verrou:
            c = _connexion()
            try:
                lignes = c.execute("SELECT rowid, date, demande, reponse FROM echanges WHERE echanges MATCH ? "
                                   "ORDER BY bm25(echanges) LIMIT 30", (" AND ".join(termes),)).fetchall()
                if not lignes and len(voulus) >= 2:
                    # aucun échange ne les a tous : on accepte ceux qui en ont au moins la moitié
                    lignes = c.execute("SELECT rowid, date, demande, reponse FROM echanges WHERE echanges MATCH ? "
                                       "ORDER BY bm25(echanges) LIMIT 60", (" OR ".join(termes),)).fetchall()
                    moitie = (len(voulus) + 1) // 2

                    def nb(l):
                        mots_ligne = _simple(l[2] + " " + l[3]).split()
                        return sum(1 for m in voulus if any(x == m or (len(m) >= 4 and x.startswith(_racine(m))) for x in mots_ligne))
                    lignes = [l for l in lignes if nb(l) >= moitie]
            finally:
                c.close()
    except Exception as erreur:
        print("Mémoire (archive) :", erreur)
        return []
    meilleurs = lignes[:int(n)]
    return [(d, q, r) for _, d, q, r in sorted(meilleurs, key=lambda l: (l[1], l[0]))]


# ---------- la réponse à dire ----------

def _court(texte, limite):
    texte = " ".join(str(texte).split())
    return texte if len(texte) <= limite else texte[:limite - 1].rstrip() + "…"


def quand(date, maintenant=None):
    """« aujourd'hui à 14h12 », « hier à 9h05 », « le 27/11 à 14h12 »."""
    try:
        t = datetime.datetime.strptime(date, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return "un jour"
    ajd = (maintenant or datetime.datetime.now()).date()
    heure = f"{t.hour}h{t.minute:02d}"
    if t.date() == ajd:
        return f"aujourd'hui à {heure}"
    if t.date() == ajd - datetime.timedelta(days=1):
        return f"hier à {heure}"
    annee = "" if t.year == ajd.year else f"/{t.year}"
    return f"le {t.day:02d}/{t.month:02d}{annee} à {heure}"


def raconter(sujet, seulement_quand=False, n=2):
    """Ce qu'on s'était dit sur ce sujet, à dire à voix haute ; None si rien n'a été retrouvé."""
    trouves = chercher_echanges(sujet, n)
    if not trouves:
        return None
    if seulement_quand:
        d = trouves[-1][0]
        return f"On en a parlé {quand(d)}."
    parties = [f"{quand(d)}, tu m'as dit : « {_court(q, 110)} », et j'ai répondu : « {_court(r, 130)} »" for d, q, r in trouves]
    debut = "J'ai retrouvé un échange : " if len(parties) == 1 else f"J'ai retrouvé {len(parties)} échanges. "
    return debut + " ; ".join(parties) + "."
