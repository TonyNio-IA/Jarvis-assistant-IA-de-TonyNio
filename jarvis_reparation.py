"""
JARVIS - réparer les mots que la retranscription précise (Whisper) invente.

Mesuré le 05/12/2026 sur 94 vraies demandes : le petit modèle de Whisper écrit parfois des mots qui n'existent pas
(« crateur », « vérifiter », « nord-canciel »), là où la première écoute (Vosk), qui ne connaît que de vrais mots,
avait bien entendu (« créateur », « vérifie tes », « arc-en-ciel »). Choisir une phrase entière entre les deux ne
marche pas (Vosk se trompe plus souvent sur le reste) ; réparer mot par mot, si : 18,3 % de mots faux au lieu de
23,5 %, 17 phrases améliorées, aucune abîmée, et pas une milliseconde de plus (ce n'est que du texte).

La règle : on garde le texte de Whisper. Là où il contient un mot inconnu du français ET du vocabulaire de Jarvis,
on prend à cet endroit les mots de Vosk, seulement s'il en est sûr (confiance moyenne d'au moins CONFIANCE).
On ne touche jamais : aux sigles (API, GTA), aux nombres, aux noms propres au milieu d'une phrase.

La liste des mots français (140 000 formes) est dans jarvis_mots_francais.py ; elle vient du projet libre
pyspellchecker (licence MIT, recopiée dans ce fichier). Sans elle, rien n'est réparé : Jarvis marche comme avant.
"""
import difflib
import re
import threading
import unicodedata

ACTIF = True            # False : aucune réparation
CONFIANCE = 0.8         # confiance moyenne de Vosk (0 à 1) à partir de laquelle on prend ses mots
_ELISIONS = {"c", "d", "j", "l", "m", "n", "s", "t", "qu", "jusqu", "lorsqu", "puisqu", "quelqu", "ç"}
_JETON = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")
_MOT = re.compile(r"[^\W\d_]+")
_dico = None            # None : pas encore chargé ; False : fichier absent ou illisible
_verrou = threading.Lock()
_chargement = [False]


def _charger():
    global _dico
    with _verrou:
        if _dico is not None:
            return
        try:
            import jarvis_mots_francais          # la liste est dans un programme : l'installateur ne copie que ceux-là
            _dico = jarvis_mots_francais.mots()
            if len(_dico) < 50000:
                raise ValueError("liste trop courte (%d mots)" % len(_dico))
        except Exception as erreur:
            print("Liste des mots français illisible (aucune réparation de mots) :", erreur)
            _dico = False


def prechauffer():
    """Charge la liste des mots sans faire attendre l'écoute (une seule fois)."""
    if _chargement[0] or _dico is not None:
        return
    _chargement[0] = True
    threading.Thread(target=_charger, daemon=True).start()


def pret():
    return bool(_dico)


def _norme(mot):
    mot = unicodedata.normalize("NFD", mot.lower().replace("’", "'"))
    return "".join(c for c in mot if unicodedata.category(c) != "Mn")


def _connu(mot, plus):
    """Vrai si le mot (en minuscules) existe : en français, dans le vocabulaire de Jarvis, ou en morceaux connus
    (« explique-moi », « l'arc-en-ciel », « qu'est-ce »)."""
    if mot in _dico or mot in plus or len(mot) == 1:
        return True
    return all(p in _dico or p in plus or p in _ELISIONS or len(p) == 1 for p in re.split(r"['-]", mot) if p)


def reparer(texte_whisper, mots_vosk, vocabulaire=""):
    """Renvoie (texte, changements). « mots_vosk » : les mots de la première écoute avec leur confiance, tels que
    Vosk les donne ([{"word": …, "conf": …}, …]). « vocabulaire » : les mots que Jarvis connaît (noms d'applications,
    de jeux, prénoms…), à ne jamais prendre pour des mots inventés. « changements » : [(avant, après), …]."""
    if not ACTIF or not texte_whisper or not mots_vosk or not _dico:
        return texte_whisper, []
    jetons = [(m.group(0), m.start(), m.end()) for m in _JETON.finditer(texte_whisper)]
    vosk = [(str(m.get("word", "")), float(m.get("conf", 0.0))) for m in mots_vosk if m.get("word")]
    if not jetons or not vosk:
        return texte_whisper, []
    plus = {m.lower() for m in _MOT.findall(vocabulaire or "")}

    def invente(k):
        mot = jetons[k][0].replace("’", "'")
        if any(c.isdigit() for c in mot) or _connu(mot.lower(), plus):
            return False
        if mot.isupper() and len(mot) > 1:
            return False                    # un sigle : API, GTA, PS5
        if k > 0 and mot[:1].isupper():
            return False                    # un nom propre au milieu de la phrase
        return True

    comparaison = difflib.SequenceMatcher(a=[_norme(j[0]) for j in jetons], b=[_norme(v[0]) for v in vosk], autojunk=False)
    remplacements = []
    for operation, i1, i2, j1, j2 in comparaison.get_opcodes():
        if operation != "replace" or not any(invente(k) for k in range(i1, i2)):
            continue
        if (j2 - j1) > 2 * (i2 - i1) + 2:
            continue                        # beaucoup plus de mots chez Vosk : ce n'est plus le même passage
        if sum(c for _, c in vosk[j1:j2]) / (j2 - j1) < CONFIANCE:
            continue
        remplacements.append((jetons[i1][1], jetons[i2 - 1][2], " ".join(m for m, _ in vosk[j1:j2]), i1 == 0))
    if not remplacements:
        return texte_whisper, []
    texte, changements = texte_whisper, []
    for debut, fin, nouveau, en_tete in reversed(remplacements):
        if en_tete and texte_whisper[debut:debut + 1].isupper():
            nouveau = nouveau[:1].upper() + nouveau[1:]
        changements.append((texte_whisper[debut:fin], nouveau))
        texte = texte[:debut] + nouveau + texte[fin:]
    changements.reverse()
    return texte, changements
