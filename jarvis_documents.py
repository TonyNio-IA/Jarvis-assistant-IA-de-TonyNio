# -*- coding: utf-8 -*-
"""Documents locaux avec références (1.82) : Jarvis retrouve un passage dans TES documents, sur ce PC, sans Claude.

  « indexe mes documents »  /  « indexe mon bureau »  /  « indexe mes téléchargements »
  « cherche dans mes documents la facture d'électricité »  /  « que disent mes documents sur le contrat »
  « mets à jour l'index des documents »  /  « combien de documents sont indexés ? »  /  « oublie l'index des documents »

La réponse donne le nom du fichier, l'endroit (page, diapositive, feuille, lignes) et un court extrait.
Rien ne quitte le PC : l'index est une base SQLite dans le dossier du profil. Jarvis ne lit que les dossiers
que tu lui as demandé d'indexer, jamais la racine d'un disque, Windows, Program Files, AppData ni Jarvis lui-même.
Formats : txt, md, csv, log, docx, xlsx, pptx, pdf (pdf avec pypdf ; un PDF scanné, sans texte, est signalé)."""
import os
import re
import sqlite3
import threading
import time
import unicodedata
import zipfile
import xml.etree.ElementTree as ET

NOM_BASE = "documents_index.db"
_base_forcee = None                  # essais : chemin imposé de la base
asynchrone = True                    # essais : False pour indexer tout de suite
annonceur = None                     # essais : fonction(texte) ; sinon jarvis_annonces
_verrou = threading.RLock()
_appdata_interdit = os.path.dirname(os.path.expandvars("%APPDATA%")).lower() if os.environ.get("APPDATA") else ""   # essais : ""

TAILLE_MAX = 40 * 1024 * 1024        # un fichier plus gros est ignoré
CARACTERES_MAX = 400_000             # par fichier
FICHIERS_MAX = 5000                  # par indexation
PASSAGE = 900                        # taille d'un passage (caractères)
EXTENSIONS = {".txt": "texte", ".md": "texte", ".csv": "texte", ".log": "texte", ".docx": "docx", ".xlsx": "xlsx",
              ".pptx": "pptx", ".pdf": "pdf"}
_IGNORES = {".git", "node_modules", "__pycache__", "$recycle.bin", "system volume information", "appdata"}
_INTERDITS = ("c:\\windows", "c:\\program files", "c:\\program files (x86)", "c:\\programdata")

_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
       "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
       "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("\u2019", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-,;:!?]", " ", t)).strip(" .")


# ---------- la base ----------

def chemin():
    if _base_forcee:
        return _base_forcee
    import jarvis_memoire
    return os.path.join(os.path.dirname(jarvis_memoire.FICHIER), NOM_BASE)


def _connexion():
    c = sqlite3.connect(chemin(), timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS dossiers (chemin TEXT PRIMARY KEY, quand REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS fichiers (id INTEGER PRIMARY KEY, chemin TEXT UNIQUE, mtime REAL, taille INTEGER,"
              " type TEXT, passages INTEGER, note TEXT)")
    c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(texte, fichier_id UNINDEXED, ref UNINDEXED,"
              " tokenize='unicode61 remove_diacritics 2')")
    return c


def compter():
    """(nombre de fichiers lus, nombre de dossiers suivis)."""
    try:
        with _verrou:
            c = _connexion()
            try:
                f = c.execute("SELECT COUNT(*) FROM fichiers WHERE passages>0").fetchone()[0]
                d = c.execute("SELECT COUNT(*) FROM dossiers").fetchone()[0]
            finally:
                c.close()
        return f, d
    except Exception as erreur:
        print("Documents (compter) :", erreur)
        return 0, 0


def vider():
    try:
        with _verrou:
            c = _connexion()
            try:
                with c:
                    c.execute("DELETE FROM passages")
                    c.execute("DELETE FROM fichiers")
                    c.execute("DELETE FROM dossiers")
            finally:
                c.close()
        return True
    except Exception as erreur:
        print("Documents (vider) :", erreur)
        return False


# ---------- les dossiers permis ----------

def dossier_permis(chemin_dossier):
    """(True, chemin absolu) ou (False, raison courte)."""
    try:
        p = os.path.abspath(os.path.expandvars(str(chemin_dossier)))
    except Exception:
        return False, "je ne comprends pas ce dossier"
    bas = p.lower().rstrip("\\/")
    if len(bas) <= 3 and bas.endswith(":"):
        return False, "je n'indexe pas un disque entier"
    if re.fullmatch(r"[a-z]:", bas):
        return False, "je n'indexe pas un disque entier"
    if any(bas == i or bas.startswith(i + "\\") for i in _INTERDITS):
        return False, "c'est un dossier du système"
    if _appdata_interdit and bas.startswith(_appdata_interdit):
        return False, "c'est un dossier technique de Windows"
    jarvis = os.path.dirname(os.path.abspath(__file__)).lower()
    if bas == jarvis or bas.startswith(jarvis + "\\"):
        return False, "c'est mon propre dossier"
    if not os.path.isdir(p):
        return False, "je ne trouve pas ce dossier"
    return True, p


# ---------- lecture des formats ----------

def _decouper(texte, prefixe):
    """Passages de ~PASSAGE caractères, avec une référence « prefixe » ou « prefixe, lignes a à b »."""
    sortie, lignes, debut, taille = [], [], 1, 0
    for i, ligne in enumerate(texte.splitlines(), 1):
        ligne = ligne.strip()
        if not ligne:
            continue
        if not lignes:
            debut = i
        lignes.append(ligne)
        taille += len(ligne)
        if taille >= PASSAGE:
            sortie.append((f"{prefixe}lignes {debut} à {i}", " ".join(lignes)))
            lignes, taille = [], 0
    if lignes:
        sortie.append((f"{prefixe}lignes {debut} à {debut + len(lignes) - 1 if len(lignes) > 1 else debut}", " ".join(lignes)))
    return sortie


def _texte_fichier(p):
    for codage in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            with open(p, "r", encoding=codage) as f:
                return f.read(CARACTERES_MAX)
        except UnicodeDecodeError:
            continue
    return ""


def _lire_texte(p):
    return _decouper(_texte_fichier(p), ""), None


def _paragraphes(racine):
    for para in racine.iter("{%s}p" % _NS["w"]):
        yield para


def _lire_docx(p):
    with zipfile.ZipFile(p) as z:
        racine = ET.fromstring(z.read("word/document.xml"))
    page, courant, sortie, taille, num = 1, [], [], 0, 0
    debut_page = 1
    for para in _paragraphes(racine):
        num += 1
        texte = "".join(t.text or "" for t in para.iter("{%s}t" % _NS["w"])).strip()
        saut = any(b.get("{%s}type" % _NS["w"]) == "page" for b in para.iter("{%s}br" % _NS["w"])) \
            or para.find(".//{%s}lastRenderedPageBreak" % _NS["w"]) is not None
        if saut and courant:
            sortie.append((f"page {debut_page}", " ".join(courant)))
            courant, taille = [], 0
            page += 1
            debut_page = page
        if saut and not courant:
            page += 1 if debut_page != page else 0
            debut_page = page
        if texte:
            courant.append(texte)
            taille += len(texte)
            if taille >= PASSAGE * 2:
                sortie.append((f"page {debut_page}", " ".join(courant)))
                courant, taille = [], 0
    if courant:
        sortie.append((f"page {debut_page}", " ".join(courant)))
    return sortie, None


def _lire_pptx(p):
    with zipfile.ZipFile(p) as z:
        noms = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        noms.sort(key=lambda n: int(re.search(r"(\d+)\.xml", n).group(1)))
        sortie = []
        for n in noms:
            racine = ET.fromstring(z.read(n))
            texte = " ".join((t.text or "").strip() for t in racine.iter("{%s}t" % _NS["a"]) if (t.text or "").strip())
            if texte:
                sortie.append((f"diapositive {int(re.search(r'(\d+)\.xml', n).group(1))}", texte))
    return sortie, None


def _lire_xlsx(p):
    with zipfile.ZipFile(p) as z:
        partages = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter("{%s}si" % _NS["s"]):
                partages.append("".join(t.text or "" for t in si.iter("{%s}t" % _NS["s"])))
        noms_feuilles = {}
        try:
            classeur = ET.fromstring(z.read("xl/workbook.xml"))
            for i, s in enumerate(classeur.iter("{%s}sheet" % _NS["s"]), 1):
                noms_feuilles[i] = s.get("name") or f"feuille {i}"
        except Exception:
            pass
        feuilles = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                          key=lambda n: int(re.search(r"(\d+)\.xml", n).group(1)))
        sortie = []
        for n in feuilles:
            num = int(re.search(r"(\d+)\.xml", n).group(1))
            nom = noms_feuilles.get(num, f"feuille {num}")
            lignes = []
            for row in ET.fromstring(z.read(n)).iter("{%s}row" % _NS["s"]):
                cellules = []
                for c in row.findall("{%s}c" % _NS["s"]):
                    v = c.find("{%s}v" % _NS["s"])
                    if c.get("t") == "inlineStr":
                        valeur = "".join(t.text or "" for t in c.iter("{%s}t" % _NS["s"]))
                    elif v is None or v.text is None:
                        continue
                    elif c.get("t") == "s":
                        try:
                            valeur = partages[int(v.text)]
                        except Exception:
                            continue
                    else:
                        valeur = v.text
                    if str(valeur).strip():
                        cellules.append(str(valeur).strip())
                if cellules:
                    lignes.append((int(row.get("r") or len(lignes) + 1), " | ".join(cellules)))
            groupe, taille = [], 0
            for numero, texte in lignes:
                groupe.append((numero, texte))
                taille += len(texte)
                if taille >= PASSAGE:
                    sortie.append((f"feuille {nom}, lignes {groupe[0][0]} à {groupe[-1][0]}", " ".join(t for _, t in groupe)))
                    groupe, taille = [], 0
            if groupe:
                sortie.append((f"feuille {nom}, lignes {groupe[0][0]} à {groupe[-1][0]}", " ".join(t for _, t in groupe)))
    return sortie, None


def _lire_pdf(p):
    try:
        import pypdf
    except Exception:
        return [], "manque"
    lecteur = pypdf.PdfReader(p)
    if getattr(lecteur, "is_encrypted", False):
        try:
            if not lecteur.decrypt(""):
                return [], "protege"
        except Exception:
            return [], "protege"
    sortie, total = [], 0
    for i, page in enumerate(lecteur.pages, 1):
        try:
            texte = (page.extract_text() or "").strip()
        except Exception:
            texte = ""
        texte = re.sub(r"\s+", " ", texte)
        if texte:
            sortie.append((f"page {i}", texte))
            total += len(texte)
            if total >= CARACTERES_MAX:
                break
    return sortie, (None if sortie else "scanne")


_LECTEURS = {"texte": _lire_texte, "docx": _lire_docx, "xlsx": _lire_xlsx, "pptx": _lire_pptx, "pdf": _lire_pdf}


def lire(p):
    """([(référence, texte)], problème ou None) pour un fichier."""
    genre = EXTENSIONS.get(os.path.splitext(p)[1].lower())
    if not genre:
        return [], "format"
    try:
        passages, probleme = _LECTEURS[genre](p)
    except Exception as erreur:
        return [], "illisible"
    sortie, total = [], 0
    for ref, texte in passages:
        while len(texte) > PASSAGE * 3:                           # un passage énorme est coupé
            sortie.append((ref, texte[:PASSAGE * 3]))
            texte = texte[PASSAGE * 3:]
        sortie.append((ref, texte))
        total += len(texte)
        if total >= CARACTERES_MAX:
            break
    return sortie, probleme


# ---------- l'indexation ----------

def _parcourir(dossier):
    vus = 0
    for racine, sous, fichiers in os.walk(dossier):
        sous[:] = [d for d in sous if d.lower() not in _IGNORES and not d.startswith(".")]
        for nom in fichiers:
            if nom.startswith(("~$", ".")):
                continue
            if os.path.splitext(nom)[1].lower() in EXTENSIONS:
                yield os.path.join(racine, nom)
                vus += 1
                if vus >= FICHIERS_MAX:
                    return


def indexer(dossier):
    """Indexe (ou met à jour) un dossier. Renvoie un dict de comptes, ou {'refus': raison}."""
    bon, p = dossier_permis(dossier)
    if not bon:
        return {"refus": p}
    bilan = {"nouveaux": 0, "maj": 0, "retires": 0, "scannes": 0, "manque_pdf": 0, "ignores": 0, "dossier": p}
    with _verrou:
        c = _connexion()
        try:
            with c:
                c.execute("INSERT OR REPLACE INTO dossiers (chemin, quand) VALUES (?,?)", (p, time.time()))
            presents = set()
            for fichier in _parcourir(p):
                try:
                    st = os.stat(fichier)
                except OSError:
                    continue
                if st.st_size > TAILLE_MAX:
                    bilan["ignores"] += 1
                    continue
                presents.add(fichier)
                ligne = c.execute("SELECT id, mtime, taille FROM fichiers WHERE chemin=?", (fichier,)).fetchone()
                if ligne and abs(ligne[1] - st.st_mtime) < 1 and ligne[2] == st.st_size:
                    continue
                passages, probleme = lire(fichier)
                with c:
                    if ligne:
                        c.execute("DELETE FROM passages WHERE fichier_id=?", (ligne[0],))
                        c.execute("DELETE FROM fichiers WHERE id=?", (ligne[0],))
                    cur = c.execute("INSERT INTO fichiers (chemin, mtime, taille, type, passages, note) VALUES (?,?,?,?,?,?)",
                                    (fichier, st.st_mtime, st.st_size, os.path.splitext(fichier)[1].lower(), len(passages), probleme))
                    fid = cur.lastrowid
                    c.executemany("INSERT INTO passages (texte, fichier_id, ref) VALUES (?,?,?)",
                                  [(t, fid, r) for r, t in passages])
                if ligne:
                    bilan["maj"] += 1
                else:
                    bilan["nouveaux"] += 1
                if probleme == "scanne":
                    bilan["scannes"] += 1
                elif probleme == "manque":
                    bilan["manque_pdf"] += 1
            prefixe = p.rstrip("\\/") + os.sep
            with c:
                for fid, chemin_f in c.execute("SELECT id, chemin FROM fichiers").fetchall():
                    if chemin_f.startswith(prefixe) and chemin_f not in presents and not os.path.exists(chemin_f):
                        c.execute("DELETE FROM passages WHERE fichier_id=?", (fid,))
                        c.execute("DELETE FROM fichiers WHERE id=?", (fid,))
                        bilan["retires"] += 1
        finally:
            c.close()
    return bilan


def _phrase_bilan(b):
    if b.get("refus"):
        return f"Je n'indexe pas ce dossier : {b['refus']}."
    f, d = compter()
    morceaux = []
    if b["nouveaux"]:
        morceaux.append(f"{b['nouveaux']} nouveau{'x' if b['nouveaux'] > 1 else ''}")
    if b["maj"]:
        morceaux.append(f"{b['maj']} mis à jour")
    if b["retires"]:
        morceaux.append(f"{b['retires']} retiré{'s' if b['retires'] > 1 else ''}")
    detail = (" (" + ", ".join(morceaux) + ")") if morceaux else " (rien de nouveau)"
    phrase = f"C'est fait : {f} document{'s' if f > 1 else ''} lisible{'s' if f > 1 else ''} dans l'index{detail}."
    if b["scannes"]:
        phrase += f" {b['scannes']} PDF scanné{'s' if b['scannes'] > 1 else ''} sans texte : je ne sais pas les lire."
    if b["manque_pdf"]:
        phrase += " Pour lire les PDF, relance l'installateur et choisis « 1, mettre à jour ou réparer »."
    if b["ignores"]:
        phrase += f" {b['ignores']} fichier{'s' if b['ignores'] > 1 else ''} trop gros ignoré{'s' if b['ignores'] > 1 else ''}."
    return phrase


# ---------- la recherche ----------

_VIDES = set("""le la les l un une des de du d et ou que qu qui quoi je j tu t il elle on nous vous mon ma mes ton ta tes son sa ses
est es suis sont ce cet cette ces c se s ne n pas plus y sur sous dans pour par avec sans chez vers entre propos sujet concernant
parle parles parlent dit dis disent dire cherche chercher trouve trouver retrouve retrouver mes mon document documents fichier
fichiers dossier dossiers quand moi toi lui me te m si ca cela ici bien tout tous comment pourquoi combien quel quelle quels quelles
deja encore alors donc mais aussi tres peu avoir etre faire fait en au aux a ai as""".split())


def _mots(texte):
    vus, sortie = set(), []
    for m in re.sub(r"[^a-z0-9]+", " ", _n(texte)).split():
        if m in _VIDES or m in vus or not (len(m) >= 3 or m.isdigit()):
            continue
        vus.add(m)
        sortie.append(m)
    return sortie


def _terme(m):
    return f'"{m[:5]}"*' if len(m) > 5 else (f'"{m}"*' if len(m) >= 4 else f'"{m}"')


def _plat(texte):
    """Minuscules sans accents, même longueur que le texte (pour retrouver la position d'un mot)."""
    sortie = []
    for ch in str(texte):
        d = "".join(c for c in unicodedata.normalize("NFD", ch.lower()) if unicodedata.category(c) != "Mn")
        sortie.append(d[0] if d else " ")
    return "".join(sortie)


def _extrait(texte, mots, taille=150):
    bas = _plat(texte)
    pos = -1
    for m in mots:
        i = bas.find(m[:5] if len(m) > 5 else m)
        if i >= 0 and (pos < 0 or i < pos):
            pos = i
    debut = max(0, pos - 40) if pos >= 0 else 0
    morceau = texte[debut:debut + taille].strip()
    return ("…" if debut > 0 else "") + morceau + ("…" if debut + taille < len(texte) else "")

def chercher(requete, n=3):
    """Liste de dicts {nom, chemin, ref, extrait}, du plus pertinent au moins pertinent (un seul passage par fichier)."""
    mots = _mots(requete)
    if not mots:
        return []
    termes = " AND ".join(_terme(m) for m in mots)
    try:
        with _verrou:
            c = _connexion()
            try:
                lignes = c.execute("SELECT texte, fichier_id, ref FROM passages WHERE passages MATCH ? ORDER BY bm25(passages) LIMIT 40",
                                   (termes,)).fetchall()
                if not lignes and len(mots) > 1:                       # aucun passage ne les contient tous : l'un ou l'autre
                    lignes = c.execute("SELECT texte, fichier_id, ref FROM passages WHERE passages MATCH ? ORDER BY bm25(passages) LIMIT 40",
                                       (" OR ".join(_terme(m) for m in mots),)).fetchall()
                sortie, vus = [], set()
                for texte, fid, ref in lignes:
                    if fid in vus:
                        continue
                    f = c.execute("SELECT chemin FROM fichiers WHERE id=?", (fid,)).fetchone()
                    if not f or not os.path.exists(f[0]):
                        continue
                    vus.add(fid)
                    sortie.append({"nom": os.path.basename(f[0]), "chemin": f[0], "ref": ref, "extrait": _extrait(texte, mots)})
                    if len(sortie) >= n:
                        break
            finally:
                c.close()
        return sortie
    except Exception as erreur:
        print("Documents (recherche) :", erreur)
        return []


def _dire(texte):
    try:
        if annonceur:
            annonceur(texte)
            return
        import jarvis_annonces
        jarvis_annonces.signaler_local(f"documents-{int(time.time())}", texte)
    except Exception as erreur:
        print("Documents (annonce) :", erreur)


# ---------- les phrases ----------

_DOSSIERS = [(r"\b(?:mes )?documents\b(?! (?:importants|perso))", "{Documents}", "tes documents"),
             (r"\b(?:mon )?bureau\b", "{Bureau}", "ton bureau"),
             (r"\b(?:mes )?telechargements\b", "{Téléchargements}", "tes téléchargements")]
_INDEXER = re.compile(r"\b(?:indexe|indexer|indexes|scanne|scanner|apprends|lis|analyse)\b")
_CHERCHER = re.compile(r"\b(?:cherche|chercher|trouve|trouver|retrouve|retrouver|recherche|que disent|qu'est ce que disent|"
                       r"qu'est ce que dit|que dit|que racontent|qu'est ce que racontent|ou est ecrit|ou ai je ecrit|"
                       r"parle|parlent|parlait)\b")
_DANS_DOCS = re.compile(r"\b(?:dans|parmi|de) (?:mes|les|tous mes|toutes mes) (?:documents|fichiers|papiers|docs)\b|"
                        r"\b(?:mes|les) (?:documents|fichiers|papiers|docs) (?:disent|dit|parlent|parle|racontent|contiennent|mentionnent)\b|"
                        r"\bque disent mes (?:documents|fichiers|papiers)\b")


def _dossier_cible(t, brut_dossier=None):
    from jarvis_verif_mission import resoudre
    for motif, cle, _ in _DOSSIERS:
        if re.search(motif, t):
            return resoudre(cle)
    m = re.search(r"\b(?:le )?dossier ([a-z0-9' _.-]{2,40}?)(?: (?:dans|sur|de|du)\b|$)", t)
    if m:
        nom = m.group(1).strip()
        for base in ("{Documents}", "{Bureau}", "{Téléchargements}"):
            racine = resoudre(base)
            try:
                for e in os.listdir(racine):
                    if os.path.isdir(os.path.join(racine, e)) and _n(e) == nom:
                        return os.path.join(racine, e)
            except OSError:
                continue
    return None


def _lancer_indexation(dossier, verbe="indexé"):
    def travail():
        bilan = indexer(dossier)
        _dire(_phrase_bilan(bilan))
        return bilan

    bon, p = dossier_permis(dossier)
    if not bon:
        return f"Je n'indexe pas ce dossier : {p}."
    if asynchrone:
        threading.Thread(target=travail, daemon=True, name="documents-index").start()
        return "Je m'en occupe en arrière-plan, je te préviens quand c'est fini."
    return _phrase_bilan(indexer(dossier))


def _reponse_recherche(requete):
    f, d = compter()
    if not f:
        return "Je n'ai encore lu aucun document. Dis « indexe mes documents » et je les parcours."
    res = chercher(requete)
    if not res:
        return "Je ne trouve rien là-dessus dans les documents que j'ai lus."
    premiers = res[0]
    phrase = f"Dans {premiers['nom']}, {premiers['ref']} : {premiers['extrait']}"
    if len(res) > 1:
        autres = ", ".join(f"{r['nom']} ({r['ref']})" for r in res[1:])
        phrase += f" J'ai aussi trouvé : {autres}."
    return phrase


_dernier = {"chemin": "", "quand": 0.0}
_QUESTION_DOC = re.compile(r"(?:ou est|ou se trouve|retrouve|trouve|montre moi|quel est|quelle est|dis moi|c'est combien|combien (?:coute|fait|est)) .*\b(?:facture|contrat|bail|loyer|devis|quittance|attestation|"
                           r"bulletin|fiche de paie|ordonnance|garantie|courrier|releve|abonnement|assurance|cv|document|papier)s?\b.*|(?:retrouve|trouve|cherche) (?:le |un |les )?(?:document|fichier|papier)s? (?:qui parle(?:nt)?|sur|avec) .+")


def question(t, enfant=False, invite=False):
    """2.23 (n° 199) : « quel est le montant de ma facture d'électricité » : seulement dans ce que la personne a demandé de lire.
    None si rien n'a été lu ou si rien ne correspond."""
    if enfant or invite:
        return None
    s = " ".join(re.sub(r"[-?!.]+", " ", _n(t)).split())
    if re.fullmatch(r"ouvre (?:le|la|ce document|ce fichier)", s) and _dernier["chemin"] and time.time() - _dernier["quand"] < 120:
        chemin, _dernier["chemin"] = _dernier["chemin"], ""
        if os.path.exists(chemin):
            os.startfile(chemin)
            return f"J'ouvre {os.path.basename(chemin)}."
        return None
    if not _QUESTION_DOC.fullmatch(s) or not compter()[0]:
        return None
    vides = r"\b(?:ou est|ou se trouve|retrouve|trouve|cherche|montre moi|quel est|quelle est|dis moi|c'est|combien|coute|fait|qui parlent?|document|fichier|papier|montant|total|prix|date|numero|mon|ma|mes|le|la|les|un|une|de|du|des|sur|avec|est)\b|\b[dl]'"
    mots = _mots(re.sub(vides, " ", s))
    if not mots:
        return None
    for r in chercher(" ".join(mots), 3):
        texte = _plat(r["extrait"] + " " + r["nom"])
        if sum(m[:5] in texte for m in mots) < (len(mots) if len(mots) <= 3 else round(0.7 * len(mots))):
            continue
        _dernier.update(chemin=r["chemin"], quand=time.time())
        if re.search(r"\b(?:montant|combien|prix|total|coute)\b", s):
            somme = re.search(r"\d+(?:[ .]\d{3})*(?:,\d+)? ?(?:€|euros?)", r["extrait"])
            if somme:
                return f"Dans {r['nom']}, je lis {somme[0]}. Pour vérifier, dis : ouvre-le."
        return f"C'est dans {r['nom']}, {r['ref']} : {r['extrait']} Pour l'ouvrir, dis : ouvre-le."
    return None


def commande(t, demander_confirmation=None, enfant=False, invite=False):
    """Une phrase à dire, ou None si la demande ne concerne pas les documents locaux."""
    if enfant or invite:
        return None
    t = _n(t)
    if not t or len(t) > 240:
        return None
    if re.search(r"\b(?:oublie|efface|supprime|vide|reinitialise)\b.*\bindex\b.*\b(?:documents|fichiers)\b|"
                 r"\b(?:oublie|efface|supprime|vide)\b.*\b(?:documents|fichiers) (?:indexes|lus)\b", t):
        def faire():
            vider()
            return "C'est fait, j'ai oublié tout ce que j'avais lu dans tes documents. Les fichiers eux-mêmes n'ont pas bougé."
        if demander_confirmation is None:
            return faire()
        demander_confirmation(faire)
        return "Je vide mon index des documents (tes fichiers ne sont pas touchés). Tu confirmes ?"
    if re.search(r"\bcombien de (?:documents|fichiers)\b.*\b(?:indexes|lus|connais|dans l'index)\b|"
                 r"\b(?:quels|qu'est ce que) .*\b(?:dossiers?|documents)\b.*\bindexes?\b|\bou en est l'index des documents\b", t):
        f, d = compter()
        if not f:
            return "Je n'ai encore lu aucun document."
        return f"J'ai lu {f} document{'s' if f > 1 else ''}, dans {d} dossier{'s' if d > 1 else ''} suivi{'s' if d > 1 else ''}."
    if re.search(r"\b(?:mets|met|remets|actualise|rafraichis|refais|mettre)\b.*\b(?:a jour|jour)?\b.*\bindex\b.*\b(?:documents|fichiers)\b|"
                 r"\b(?:mets|met|actualise|rafraichis|refais)\b.*\bindex\b", t) and re.search(r"\b(?:documents|fichiers|index)\b", t):
        try:
            with _verrou:
                c = _connexion()
                try:
                    suivis = [l[0] for l in c.execute("SELECT chemin FROM dossiers").fetchall()]
                finally:
                    c.close()
        except Exception:
            suivis = []
        if not suivis:
            return "Je ne suis encore aucun dossier. Dis « indexe mes documents » pour commencer."
        def toutes():
            return " ".join(_phrase_bilan(indexer(d)) for d in suivis)
        if asynchrone:
            def fond():
                _dire(toutes())
            threading.Thread(target=fond, daemon=True, name="documents-maj").start()
            return "Je mets l'index à jour en arrière-plan, je te préviens."
        return toutes()
    if _INDEXER.search(t) and re.search(r"\b(?:documents|bureau|telechargements|dossier)\b", t) \
            and not re.search(r"\b(?:cherche|trouve)\b", t) and not re.search(r"\b(?:lis|lire)\b.*\b(?:document|fichier)s? (?:a voix|moi)\b", t):
        if re.search(r"\b(?:lis|analyse|apprends)\b", t) and not re.search(r"\b(?:tous|toutes|mes|dossier)\b", t):
            return None
        dossier = _dossier_cible(t)
        if not dossier:
            return "Dis-moi quel dossier : « indexe mes documents », « indexe mon bureau » ou « indexe mes téléchargements »."
        return _lancer_indexation(dossier)
    if _CHERCHER.search(t) and _DANS_DOCS.search(t):
        requete = re.sub(_DANS_DOCS, " ", t)
        if not _mots(requete):
            return "Dis-moi ce que je dois chercher, par exemple « cherche dans mes documents le contrat de la voiture »."
        return _reponse_recherche(requete)
    return None
