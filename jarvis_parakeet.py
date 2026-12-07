# -*- coding: utf-8 -*-
"""JARVIS - retranscription de la voix avec Parakeet (NVIDIA, gratuit, sur le PC, sans carte graphique) - 07/12/2026.

Pourquoi : Whisper « base » se trompait sur un mot sur trois (mesuré sur les vrais enregistrements). Sur un PC modeste
(Ryzen 5 3500U, sans carte graphique), mesuré le 07/12/2026 sur les mêmes vraies demandes :
  Whisper base : 24 % de mots faux, 2,9 s par phrase ; Parakeet : 5 % de mots faux, 0,75 s par phrase (pire : 1,9 s).
Le modèle (640 Mo) est téléchargé une seule fois, en arrière-plan ; tant qu'il n'est pas prêt, ou s'il ne peut pas
tourner sur ce PC, Jarvis garde Whisper : rien ne change pour la personne.
config.json : "parakeet": false pour revenir à Whisper."""
import os
import re
import threading
import time

import numpy as np

import jarvis_config

DEPOT = "istupakov/parakeet-tdt-0.6b-v3-onnx"
NOM = "nemo-parakeet-tdt-0.6b-v3"
FICHIERS = ("encoder-model.int8.onnx", "decoder_joint-model.int8.onnx", "vocab.txt", "config.json")
DOSSIER = jarvis_config.chemin("parakeet")
FILS = max(1, min(4, os.cpu_count() or 4))     # mesuré : 4 fils plus rapide que 8 (0,75 s contre 0,94 s)
TAUX = 16000

modele = None
etat = {"message": "pas encore chargé", "duree_chargement": None}
_verrou = threading.Lock()


def actif():
    return jarvis_config._lu.get("parakeet", True) is not False


def pret():
    return modele is not None


def present():
    return all(os.path.isfile(os.path.join(DOSSIER, f)) for f in FICHIERS)


def _telecharger():
    from huggingface_hub import hf_hub_download
    os.makedirs(DOSSIER, exist_ok=True)
    for f in FICHIERS:
        if not os.path.isfile(os.path.join(DOSSIER, f)):
            print(f"Parakeet : téléchargement de {f}…")
            hf_hub_download(repo_id=DEPOT, filename=f, local_dir=DOSSIER)


def charger():
    """À lancer dans un fil à part : télécharge si besoin (une fois), puis charge. Ne lève jamais d'erreur."""
    global modele
    if not actif():
        etat["message"] = "désactivé dans config.json"
        return
    debut = time.time()
    try:
        if not present():
            etat["message"] = "téléchargement"
            _telecharger()
        etat["message"] = "chargement"
        import onnxruntime as ort
        import onnx_asr
        options = ort.SessionOptions()
        options.intra_op_num_threads = FILS
        m = onnx_asr.load_model(NOM, DOSSIER, quantization="int8", sess_options=options)
        m.recognize(np.zeros(TAUX, dtype=np.float32), sample_rate=TAUX)      # mise en route (le 1er passage est lent)
        modele = m
        etat["duree_chargement"] = round(time.time() - debut, 1)
        etat["message"] = "prêt"
        print(f"Reconnaissance précise (Parakeet) prête en {time.time() - debut:.0f} s ({FILS} fils).")
    except Exception as erreur:
        modele = None
        etat["message"] = f"indisponible : {type(erreur).__name__}: {str(erreur)[:150]}"
        print("Parakeet indisponible, Whisper reste utilisé :", erreur)


def sans_silence(audio):
    """Retire les silences du début et de la fin (Parakeet travaille sur toute la durée : moins de son = plus rapide).
    Marges larges autour de la parole, pour ne pas couper le début ou la fin d'un mot."""
    trame = int(TAUX * 0.03)
    n = len(audio) // trame
    if n < 3:
        return audio
    energie = np.sqrt((audio[:n * trame].reshape(n, trame) ** 2).mean(axis=1))
    # 07/12/2026 : seuil bas et marges larges (0,6 s avant, 0,75 s après) : avec un seuil plus haut, le début d'une
    # phrase dite doucement était coupé (« Combien j'ai d'étoiles » -> « Bien, j'ai des toiles »)
    seuil = max(0.005, float(energie.max()) * 0.04)
    actives = np.where(energie > seuil)[0]
    if not len(actives):
        return audio
    debut = max(0, actives[0] - 20) * trame
    fin = min(n, actives[-1] + 25) * trame
    return audio[debut:fin]


# Parakeet ne connaît pas « Jarvis » : il l'écrit comme il l'entend (« J'avis », « Jervis », « J'arvisse »...)
_JARVIS = re.compile(r"\b(?:j'?avis|j'?arvis+e?|jervis+e?|jarvisse|djarvis|jarviss|jarvice|jarbis|javis|jarvi|janvis)\b", re.I)


# Le nom seul, mal entendu (mesuré sur les vrais enregistrements de « Jarvis » dit seul) : « Já vis », « J'en vis »,
# « Jean Vice », « Jan Vice », « Janvis ? », « J'ai un vis », « J'invise »... Seulement quand c'est TOUTE la phrase.
_JARVIS_SEUL = re.compile(r"^\W*(?:j[aá]n?\W*v[ií][sc]e?|j'?en\W*vis|j'?envis+e?|jean\W*vice|jan\W*vice|janvis|j'?ai\W*(?:un\W*)?(?:vis|bis|fils)|"
                          r"j'?invise|j'?vis|tu as vis|service)\W*$", re.I)


# « Jarvis, … » en tête de phrase, mal entendu : « Jan Vie, tu m'entends ? », « J'ai un bis, … »
_JARVIS_DEBUT = re.compile(r"^\W*(?:j[aá]n?\W*vi[se]?e?|j'?en\W*vis|jean\W*vi(?:ce|e)|j'?ai\W*un\W*(?:vis|bis|fils))\s*,\s*", re.I)

# Mots propres à Jarvis que Parakeet ne connaît pas, et confusions de sons fréquentes (vues sur les vrais
# enregistrements). Chacune ne touche que la forme fautive.
_VOCABULAIRE = (
    (re.compile(r"\b(?:v[ -]?city|visity|vicity|vice cit[ée]|vie cit[ée])\b", re.I), "Vice City"),
    (re.compile(r"\bmais (notes|musiques?|photos|documents|rappels|mails|messages|fichiers|images|vidéos)\b", re.I), r"mes \1"),
    (re.compile(r"\b[ée]teig?ne\b(?= (?:le|la|les|l'|mon|ma|tout))", re.I), "éteins"),
    (re.compile(r"\blis[- ]?mo[i]?\b(?= (?:ma|mon|mes|le|la|les|l'))", re.I), "lis-moi"),
    (re.compile(r"^\W*l'[ie]ns\b(?= )", re.I), "Lance"),
    (re.compile(r"^\W*retiennent\b", re.I), "Retiens"),
    (re.compile(r"^\W*brunch\b(?= (?:gemini|groq|claude|mistral|une ia|l'ia|chat ?gpt))", re.I), "Branche"),
)


def corriger(texte):
    texte = " ".join((texte or "").split())
    if _JARVIS_SEUL.match(texte):
        return "Jarvis"
    texte = _JARVIS_DEBUT.sub("Jarvis, ", texte)
    for motif, mot in _VOCABULAIRE:
        texte = motif.sub(mot, texte)
    try:                                         # les nombres en lettres -> chiffres (« trente » -> « 30 »)
        import jarvis_nombres_ecrits
        texte = jarvis_nombres_ecrits.convertir(texte)
    except Exception as erreur:
        print("Nombres écrits :", erreur)
    return _JARVIS.sub("Jarvis", texte)


# Quand Parakeet n'est pas sûr, Whisper (qui connaît « Jarvis » et le vocabulaire de la maison) réécoute :
#  - rien entendu ;
#  - de l'anglais (Parakeet devine la langue tout seul et part parfois en anglais sur une phrase courte : « See you. ») ;
#  - un ou deux mots qui ne sont pas une petite réponse connue (« Charlie. », « Fil. », « Celui. » pour « C'est Léo »).
_ANGLAIS = re.compile(r"\b(?:you|the|that|this|what|see|mean|is|are|it's|i'm|okay|yes|why|five|hello|thanks?|please|"
                      r"how|my|your|and|with|of|to|be|was|have|so|just|right|yeah|well|it)\b", re.I)
_FRANCAIS = re.compile(r"\b(?:je|tu|il|elle|on|nous|vous|le|la|les|un|une|des|du|de|est|et|à|que|qui|pas|mets|ouvre|ferme|"
                       r"lance|dis|moi|mon|ma|mes|ton|ta|sur|dans|pour|avec|c'est|quel|quelle|combien)\b", re.I)
_PETITES_REPONSES = re.compile(r"^\W*(?:jarvis|oui|non|ok|okay|d'accord|merci(?: beaucoup)?|stop|pause|lecture|suivant|"
                               r"précédent|arrête|arrête-toi|tais-toi|chut|bonjour|bonsoir|salut|coucou|annule|vas-y|"
                               r"c'est bon|parfait|super|génial|bravo|exactement|voilà|plus fort|moins fort|"
                               r"oui merci|non merci|bonne nuit|au revoir|ouais|nan)\W*$", re.I)


def _son(mot):
    """Clé de prononciation grossière : « Paul » et « pôle » donnent la même (pol)."""
    import unicodedata
    m = unicodedata.normalize("NFD", mot.lower())
    m = "".join(c for c in m if unicodedata.category(c) != "Mn")
    for a, b in (("eau", "o"), ("au", "o"), ("ph", "f"), ("qu", "k"), ("ck", "k"), ("y", "i"), ("ei", "e"), ("ai", "e"),
                 ("h", "")):
        m = m.replace(a, b)
    m = re.sub(r"c(?=[aou])", "k", m)
    m = re.sub(r"(es|e|s|x|t|d)$", "", m) or m
    return re.sub(r"(.)\1+", r"\1", m)


def prenoms(texte, connus):
    """Parakeet ne connaît pas les prénoms de la maison : un mot qui se prononce comme l'un d'eux devient ce prénom
    (« le profil de pôle » -> « le profil de Paul »). Seulement des prénoms d'au moins 3 lettres."""
    cles = {_son(p): p for p in connus if p and len(p) >= 3}
    if not cles:
        return texte

    def remplacer(m):
        mot = m.group(0)
        p = cles.get(_son(mot))
        return p if p and mot.lower() != p.lower() and len(mot) >= 3 else mot
    return re.sub(r"[A-Za-zÀ-ÿ]+", remplacer, texte)


def _pareil(a, b):
    """Ressemblance (0 à 1) de deux retranscriptions, sans accents ni ponctuation."""
    import difflib
    import unicodedata

    def n(x):
        x = unicodedata.normalize("NFD", (x or "").lower())
        x = "".join(c for c in x if unicodedata.category(c) != "Mn")
        return " ".join(re.sub(r"[^a-z0-9 ]", " ", x).split())
    return difflib.SequenceMatcher(a=n(a), b=n(b), autojunk=False).ratio()


def douteux(texte, vosk=None):
    """Vrai si la retranscription de Parakeet mérite une deuxième écoute par Whisper.
    vosk : ce qu'a entendu la première écoute ; si elle a entendu la même chose, deux mots suffisent
    (« Appelle-moi chef. », « Ferme Chrome. »)."""
    t = (texte or "").strip()
    if not re.search(r"\w", t):
        return True
    if _ANGLAIS.search(t) and not _FRANCAIS.search(t):
        return True
    mots = re.findall(r"[\w'-]+", t)
    # Pas de raccourci avec Vosk : mesuré sur les 489 enregistrements, quand les deux se trompent ils se trompent
    # souvent pareil (« Brunch Gemini », « Charlie », « Ferme crawl ») ; Whisper, qui connaît le vocabulaire, corrige.
    return len(mots) <= 2 and not _PETITES_REPONSES.match(t)


def transcrire(audio):
    """audio : float32 à 16 kHz (déjà amplifié si la voix était faible). Renvoie le texte, ou lève une erreur."""
    # 07/12/2026 : un peu de silence avant et après le son coupé : mesuré sur les ratés, le premier et le dernier mot
    # sont mieux entendus (« On a voulu » -> « Apprends ma voix », « Bien j'ai des toiles » -> « Combien j'ai… »)
    # (0,25 s avant et 0,5 s après : mesuré sur les 489 enregistrements, 0,5 s / 1 s ne faisait pas mieux et coûtait
    # 0,3 s de plus par phrase)
    son = np.concatenate((np.zeros(TAUX // 4, np.float32), sans_silence(audio).astype(np.float32),
                          np.zeros(TAUX // 2, np.float32)))
    with _verrou:
        texte = modele.recognize(son, sample_rate=TAUX)
    return corriger(texte)
