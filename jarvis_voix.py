"""
JARVIS - voix naturelle.

Utilise la voix « Henri » de Microsoft (edge-tts, gratuite, nécessite Internet).
Le son est joué directement par Python. Les phrases fréquentes sont préparées à
l'avance. Les longues réponses sont préparées phrase par phrase : Jarvis commence
à parler dès que le premier morceau est prêt, sans attendre tout le texte.
Si la voix en ligne ne répond pas, Jarvis reprend automatiquement l'ancienne
voix de Windows (jarvis_tts.speak), pour ne jamais rester muet.
"""

import asyncio
import hashlib
import random
import json
import os
import queue
import re
import tempfile
import threading
import time

import numpy as np

# 16/12/2026 (audit 2.13, démarrage) : edge_tts (et aiohttp derrière lui) coûtait ~0,45 s au chargement de Jarvis.
# Il est maintenant chargé en arrière-plan, et au plus tard à la première phrase (_edge_tts()).
_EDGE_TTS = []


def _edge_tts():
    if not _EDGE_TTS:
        import edge_tts as module
        _EDGE_TTS.append(module)
    return _EDGE_TTS[0]


def _prechauffer_edge_tts():
    try:
        _edge_tts()
    except Exception as erreur:
        print("Voix en ligne (préchargement) :", erreur)


threading.Thread(target=_prechauffer_edge_tts, daemon=True, name="voix-prechargement").start()

from jarvis_tts import speak as voix_windows

try:
    import av
    import sounddevice as sd
except Exception:
    av = sd = None

import jarvis_donnees

VOIXS = {"henri": "fr-FR-HenriNeural", "denise": "fr-FR-DeniseNeural"}   # voix d'homme, voix de femme
VITESSE_NORMALE = 12   # en pour cent : 0 = vitesse d'origine du service, 10 = un peu plus rapide
# 2.17 (objectif 15) : Denise a son propre débit, plus posé que celui d'Henri. Seulement tant qu'AUCUNE vitesse n'est
# enregistrée : toute vitesse déjà dans reglages_voix.json (même +12 %, la valeur d'origine) ou réglée depuis (à la voix,
# dans les réglages) est celle de la personne et ne change plus jamais avec la voix.
VITESSES_PAR_VOIX = {"henri": VITESSE_NORMALE, "denise": 6}
_vitesse_enregistree = False       # True : une vitesse a été enregistrée ou réglée ; elle est gardée telle quelle
VOIX = VOIXS["henri"]
MOTEUR = "edge"          # toujours la voix en ligne (Henri, Denise) ; la voix locale Piper a été retirée le 28/11/2026 (licence GPL)
VITESSE = f"+{VITESSE_NORMALE}%"
FICHIER_REGLAGES = __import__("jarvis_compte").chemin("reglages_voix.json")   # reste sur ce PC
try:
    _r = jarvis_donnees.lire_json(FICHIER_REGLAGES, {})
    VOIX = VOIXS.get(_r.get("voix"), VOIX)
    # fichier d'avant la 2.17 (pas de « vitesse_choisie ») : sa vitesse compte comme enregistrée par la personne
    _vitesse_enregistree = bool(_r.get("vitesse_choisie", "vitesse" in _r))
    _defaut_voix = VITESSES_PAR_VOIX.get(_r.get("voix") if _r.get("voix") in VOIXS else "henri", VITESSE_NORMALE)
    VITESSE = f"{int(_r.get('vitesse', _defaut_voix) if _vitesse_enregistree else _defaut_voix):+d}%"
    _nuit_lue = _r.get("nuit")
except (OSError, ValueError, TypeError, AttributeError):
    _nuit_lue = None


def _enregistrer_reglages():
    """Garde la voix, la vitesse et le mode nuit pour la prochaine fois (fichier qui reste sur ce PC)."""
    try:
        nom = next(n for n, v in VOIXS.items() if v == VOIX)
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER_REGLAGES, {
            "voix": nom, "vitesse": int(VITESSE.rstrip("%")), "nuit": _nuit_forcee, "vitesse_choisie": _vitesse_enregistree})
    except OSError as erreur:
        print("Réglages de la voix non enregistrés :", erreur)


_verrou_cache = threading.Lock()


def regler_voix(voix=None, vitesse=None, moteur=None):   # moteur : ignoré (ancienne voix Piper)
    """Change la voix (« henri » ou « denise ») et/ou la vitesse (en pour cent), et les garde pour la prochaine fois."""
    with _verrou_cache:
        global VOIX, VITESSE, _vitesse_enregistree
        if voix == "piper_f":                 # ancien réglage de la voix Piper, retirée : sa voix de secours
            voix = "denise"
        if voix:
            VOIX = VOIXS[voix]
            if vitesse is None and not _vitesse_enregistree:      # aucune vitesse enregistrée : le débit propre à cette voix
                VITESSE = f"{VITESSES_PAR_VOIX.get(voix, VITESSE_NORMALE):+d}%"
        if vitesse is not None:
            _vitesse_enregistree = True
            VITESSE = f"{max(-30, min(50, int(vitesse))):+d}%"
        _cache.clear()                      # les phrases déjà prêtes avaient l'ancienne voix
    _enregistrer_reglages()


# ----- Mode nuit : Jarvis répond par écrit au-dessus du réacteur, sans parler ni biper (sauf rappels) -----
# Par défaut, il ne s'active QUE quand on le demande (« active le mode nuit ») et reste actif, même après
# un redémarrage, jusqu'à « désactive le mode nuit ». Des horaires automatiques restent possibles
# si on les met dans config.json ("mode_nuit": {"debut": 22, "fin": 7}).
import jarvis_config
afficher = None          # fonction qui écrit un texte dans la fenêtre de discussion (donnée par jarvis_claude)
_garde_affichage = 0.0   # jusqu'à ce moment, ce que Jarvis dit ne remplace pas le texte affiché


def montrer(texte, garder=20):
    """Affiche un texte sans le dire (un code du Wi-Fi invité, par exemple) et le garde à l'écran « garder »
    secondes : la phrase que Jarvis dit ensuite ne le remplace pas. Renvoie True si le texte est affiché."""
    global _garde_affichage
    if not afficher:
        return False
    afficher(texte)
    _garde_affichage = time.time() + garder
    return True


_nuit_forcee = _nuit_lue if isinstance(_nuit_lue, bool) else None   # choix dit à la voix (gardé dans reglages_voix.json)


def _nuit_horaire():
    heures = jarvis_config.HEURES_NUIT
    if not heures:
        return False
    debut, fin = heures
    h = time.localtime().tm_hour
    return (debut <= h or h < fin) if debut > fin else (debut <= h < fin)


def mode_nuit():
    """Vrai si Jarvis doit rester silencieux en ce moment."""
    global _nuit_forcee
    if not jarvis_config.HEURES_NUIT:
        return bool(_nuit_forcee)       # sans horaires : seulement sur demande
    horaire = _nuit_horaire()
    if _nuit_forcee is not None and _nuit_forcee == horaire:
        _nuit_forcee = None             # l'horaire a rejoint le choix dit à la voix : on revient à l'horaire
        _enregistrer_reglages()
    return horaire if _nuit_forcee is None else _nuit_forcee


def forcer_nuit(actif):
    global _nuit_forcee
    if not jarvis_config.HEURES_NUIT:
        _nuit_forcee = bool(actif)
    else:
        _nuit_forcee = None if actif == _nuit_horaire() else bool(actif)
    _enregistrer_reglages()


FREQ = 24000        # fréquence du son fourni par edge-tts
DOSSIER_CACHE = __import__("jarvis_compte").chemin("cache_voix")
TAILLE_MORCEAU = 220   # longueur (en caractères) des morceaux d'une longue réponse

niveau = 0.0        # volume de la voix à cet instant (0 à 1), lu par le réacteur
historique_niveau = __import__("collections").deque(maxlen=400)   # (instant, niveau joué) : pour reconnaître l'écho de Jarvis
spectre = None      # spectre de la voix à cet instant (16 bandes de 0 à 1, graves d'abord), lu par le réacteur
NB_BANDES = 16


def bandes_spectre(blocs, freq, nb=NB_BANDES):
    """Spectre de chaque bloc de son (une ligne par bloc), réparti en « nb » bandes du grave à l'aigu."""
    taille = blocs.shape[1]
    amplitudes = np.abs(np.fft.rfft(blocs * np.hanning(taille), axis=1))
    limites = np.geomspace(90.0, min(7000.0, freq / 2 - 1), nb + 1) * taille / freq
    limites = np.maximum(np.arange(1, nb + 2), limites.astype(int))     # au moins une case par bande
    limites = np.minimum(limites, amplitudes.shape[1] - 1)
    return np.stack([amplitudes[:, limites[i]:max(limites[i] + 1, limites[i + 1])].max(axis=1)
                     for i in range(nb)], axis=1)

_cache = {}         # phrase -> son déjà prêt
# Le morceau en train d'être dit : l'écoute de « Jarvis » pendant la parole ignore le mot seulement quand Jarvis
# le prononce lui-même (écho du haut-parleur), pas pendant toute une longue réponse.
morceau_en_cours = ""
numero_morceau = 0
debut_morceau = 0.0


VARIATION_VOIX = True    # chaque phrase prend un ton et un rythme très légèrement différents : plus naturel


# En mode enfant, Jarvis parle avec une voix d'enfant : Eloise, une petite fille (hauteur mesurée vers 314 Hz,
# contre 205 Hz pour Denise et 130 Hz pour Henri). Il n'y a pas de voix de petit garçon en français.
VOIX_ENFANT = "fr-FR-EloiseNeural"
VOIX_ENFANT_ACTIVE = True       # False : le mode enfant garde la voix habituelle


def voix_enfant_active():
    """Le filtre de contenu seul ne donne jamais accès à la voix enfant."""
    if not VOIX_ENFANT_ACTIVE:
        return False
    try:
        import jarvis_enfant
        import jarvis_extras
        return jarvis_enfant.profil_enfant() and not jarvis_extras.invite()
    except Exception:
        return False


def voix_du_moment():
    return VOIX_ENFANT if voix_enfant_active() else VOIX


async def _generer(texte, fichier, varier=False, voix=None):
    vitesse, hauteur = VITESSE, "+0Hz"
    if varier and VARIATION_VOIX:
        vitesse = f"{int(VITESSE.rstrip('%')) + random.choice((-3, 0, 0, 3)):+d}%"
        hauteur = random.choice(("-2Hz", "+0Hz", "+0Hz", "+2Hz"))
    # 02/12/2026 (PC d'essai (Celeron)) : certaines voix (Denise...) ne renvoient parfois aucun son, au hasard : nouvel essai
    edge_tts = _edge_tts()
    for essai in range(3):
        try:
            await edge_tts.Communicate(texte, voix or voix_du_moment(), rate=vitesse, pitch=hauteur).save(fichier)
            return
        except edge_tts.exceptions.NoAudioReceived:
            if essai == 2:
                raise


# ----- Histoires à deux voix : les répliques écrites entre ⟨ et ⟩ sont dites avec l'autre voix -----
OUVRE_AUTRE_VOIX, FERME_AUTRE_VOIX = "⟨", "⟩"


def autre_voix(enfant=None):
    """La voix de l'autre personnage : Denise si Jarvis parle avec Henri, Henri sinon (et Henri face à la voix d'enfant)."""
    if voix_enfant_active() if enfant is None else enfant:
        return VOIXS["henri"]
    return VOIXS["denise"] if VOIX == VOIXS["henri"] else VOIXS["henri"]


def sans_balises_voix(texte):
    return texte.replace(OUVRE_AUTRE_VOIX, "").replace(FERME_AUTRE_VOIX, "")


def _morceaux_et_voix(texte):
    """[(morceau, voix)] : le texte découpé en phrases, avec la voix de chaque passage."""
    if OUVRE_AUTRE_VOIX not in texte:
        return [(m, None) for m in (_decouper(texte) or [texte])]
    resultat = []
    for i, passage in enumerate(re.split(r"[⟨⟩]", texte)):
        if passage.strip():
            voix = autre_voix() if i % 2 == 1 else None
            resultat += [(m, voix) for m in (_decouper(passage) or [passage.strip()])]
    return resultat


def _decoder(fichier):
    """Transforme le MP3 en échantillons prêts à jouer."""
    reechant = av.AudioResampler(format="s16", layout="mono", rate=FREQ)
    morceaux = []
    with av.open(fichier) as conteneur:
        for trame in conteneur.decode(audio=0):
            for sortie in reechant.resample(trame):
                morceaux.append(sortie.to_ndarray().flatten())
    return np.concatenate(morceaux).astype(np.int16)


# Si le micro est géré par Jarvis, seul son propriétaire peut relancer PortAudio.
signaler_sortie_invalide = None


def _jouer_sd(echantillons, freq, quoi="voix"):
    """sd.play sur la sortie choisie dans les Reglages (1.85) : "voix" ou "sons" (bips, carillons, alertes).
    Rien de choisi, appareil debranche ou refus : la sortie de Windows, comme avant."""
    peripherique = None
    try:
        import jarvis_audio_choix
        peripherique = jarvis_audio_choix.index_sons() if quoi == "sons" else jarvis_audio_choix.index_voix()
    except Exception:
        peripherique = None
    if peripherique is not None:
        try:
            sd.play(echantillons, freq, device=peripherique)
            return
        except Exception as erreur:
            print("Sortie choisie indisponible (", erreur, ") : sortie de Windows.")
    sd.play(echantillons, freq)


class ReferenceParole:
    """Référence du haut-parleur en RAM, sans enregistrement du microphone."""
    def __init__(self):
        from collections import deque
        self.blocs = deque(maxlen=256)
        self.confirme = False
        self.indice = None
        self.total = 0

    def ajouter(self, bloc):
        if len(bloc):
            self.total += len(bloc)
            self.blocs.append((time.monotonic(), bloc.copy(), self.total))

    def filtrer(self, data):
        # Hors du rappel audio. Chercher le décalage sur les dernières sorties.
        if not self.blocs or len(data) < 800:
            return data
        limite = time.monotonic() - 1.6
        capture = self.blocs.copy()
        blocs = [b for t,b,_ in capture if t >= limite]
        if not blocs:
            return data
        ref = np.concatenate(blocs)[-36000:].astype(float)
        x = np.frombuffer(data, np.int16).astype(float)
        n = len(x)
        if len(ref) < 1.5*n:
            return data
        # 24 kHz vers 16 kHz, en conservant la phase entre les blocs.
        r = np.interp(np.arange(0,len(ref)-1,1.5), np.arange(len(ref)), ref)
        if len(r) < n:
            return data
        taille = 1 << (len(r)-1).bit_length()
        corr = np.fft.irfft(np.fft.rfft(r,taille)*np.fft.rfft(x,taille).conj(),taille)[:len(r)-n+1]
        cumul = np.r_[0.,np.cumsum(r*r)]
        puissance = cumul[n:] - cumul[:-n]
        scores = np.abs(corr)/np.sqrt(np.maximum(puissance,1)*max(x@x,1))
        i = int(scores.argmax())
        if scores[i] < .32 or puissance[i] < 100*n:
            return data
        if scores[i] > .72:
            position = (capture[-1][2]-len(ref))/1.5 + i
            if self.indice is not None and abs(position-self.indice-n) < 12:
                self.confirme = True
            self.indice = position
        if not self.confirme:
            return data
        gain = corr[i]/puissance[i]
        if abs(gain) > 4:
            return data
        return np.clip(x-gain*r[i:i+n],-32768,32767).astype(np.int16).tobytes()


try:                                   # 2.23 (n° 11) : « Jarvis » mieux entendu pendant qu'il parle dans des haut-parleurs
    import jarvis_echo
    _reference = jarvis_echo.ameliorer(ReferenceParole)()
except Exception as _erreur_echo:
    print("Écho :", type(_erreur_echo).__name__)
    _reference = ReferenceParole()

def _jouer_echantillons(echantillons, freq=FREQ, interruption=None):
    """Joue le son. Si « interruption() » devient vraie, coupe et renvoie True."""
    global niveau, spectre
    pas = max(1, int(freq * 0.03))
    flottant = echantillons.astype(np.float32) / 32768.0
    absolu = np.abs(flottant)
    n = len(absolu) // pas
    enveloppe = absolu[:n * pas].reshape(n, pas).max(axis=1) if n else np.zeros(1)
    try:                                   # spectre de chaque instant, pour la couronne du réacteur
        spectres = bandes_spectre(flottant[:n * pas].reshape(n, pas), freq) if n else None
        if spectres is not None:
            spectres = np.sqrt(spectres / max(1e-9, float(np.percentile(spectres, 99))))
            spectres = np.clip(spectres, 0, 1)
    except Exception:
        spectres = None
    duree = len(echantillons) / freq
    try:
        _jouer_sd(echantillons, freq, "voix")
    except sd.PortAudioError as erreur:
        # la sortie son a changé depuis le lancement (casque débranché, enceinte Bluetooth...) : la liste des
        # appareils est relue, puis un second essai (vu le 30/11 : « Invalid device », Jarvis muet)
        if signaler_sortie_invalide is not None:
            signaler_sortie_invalide(erreur)
            raise   # le lecteur bascule sur la voix Windows pour cette phrase
        print("Sortie son introuvable (", erreur, ") : nouvel essai avec la sortie actuelle de Windows.")
        try:
            sd._terminate()
            sd._initialize()
            _jouer_sd(echantillons, freq, "voix")
        except Exception:
            raise erreur
    debut = time.time()
    lu = 0
    _reference.blocs.clear()
    _reference.confirme = False
    _reference.indice = None
    try:
        while True:
            ecoule = time.time() - debut
            if interruption is not None and freq == FREQ:
                fin = min(len(echantillons), int((ecoule + .04)*freq))
                if fin > lu:
                    _reference.ajouter(echantillons[lu:fin])
                    lu = fin
            if ecoule >= duree:
                break
            instant = int(ecoule / 0.03)
            niveau = float(enveloppe[min(len(enveloppe) - 1, instant)])
            historique_niveau.append((time.time(), niveau))
            if spectres is not None:
                spectre = spectres[min(len(spectres) - 1, instant)]
            if interruption is not None and interruption():
                sd.stop()
                return True
            time.sleep(0.03)
        sd.wait()
        return False
    except sd.PortAudioError as erreur:
        # Le casque peut disparaître après le début de la lecture.
        if signaler_sortie_invalide is not None:
            signaler_sortie_invalide(erreur)
        raise
    finally:
        niveau = 0.0
        spectre = None
        historique_niveau.append((time.time(), 0.0))


def _son_pour(texte, varier=False, voix=None):
    """Prépare le son d'un texte (génération en ligne + décodage)."""
    try:                                   # liens, émojis, %, °C, numéros... dits comme on les prononce (affichage inchangé)
        import jarvis_parole
        texte = jarvis_parole.pour_la_voix(texte)
    except Exception as erreur:
        print("Préparation de la parole :", erreur)
    nom = hashlib.md5(texte.encode("utf-8")).hexdigest()[:12]
    fichier = os.path.join(tempfile.gettempdir(), f"jarvis_{nom}_{threading.get_ident()}.mp3")
    try:
        asyncio.run(asyncio.wait_for(_generer(texte, fichier, varier, voix), DELAI_VOIX_S))   # 2.14 : service trop lent -> voix Windows
        return _decoder(fichier)
    finally:
        try:
            os.remove(fichier)
        except OSError:
            pass


_SON_POUR_ORIGINAL = _son_pour
MARGE_VOIX_S = 5
DELAI_VOIX_S = 25      # 2.14 (point 7.4) : au-delà, la voix en ligne est jugée trop lente et la voix Windows prend le relais
VOIX_EN_DIRECT = True     # Jarvis 2 : le premier morceau est joué pendant qu'il arrive (environ 0,3 s plus tôt)


def _dire_en_direct(texte, voix=None, interruption=None):
    """Le premier morceau d'une réponse, joué au fil de l'eau (voir jarvis_voix_flux). Lève une exception si rien
    n'a pu être joué : speak reprend alors l'ancienne méthode."""
    global niveau, spectre
    import jarvis_voix_flux
    try:
        import jarvis_parole
        texte = jarvis_parole.pour_la_voix(texte)
    except Exception as erreur:
        print("Préparation de la parole :", erreur)
    vitesse, hauteur = VITESSE, "+0Hz"
    if VARIATION_VOIX:
        vitesse = f"{int(VITESSE.rstrip('%')) + random.choice((-3, 0, 0, 3)):+d}%"
        hauteur = random.choice(("-2Hz", "+0Hz", "+0Hz", "+2Hz"))

    def sortie():
        import jarvis_audio_choix
        return jarvis_audio_choix.index_voix()

    _reference.blocs.clear()
    _reference.confirme = False
    _reference.indice = None

    def noter_niveau(valeur, bloc):
        if interruption is not None:
            _reference.ajouter(bloc)
        global niveau, spectre
        niveau = valeur
        historique_niveau.append((time.time(), valeur))
        try:
            if len(bloc) >= 64:
                s = bandes_spectre(bloc.reshape(1, -1).astype(np.float32) / 32768.0, FREQ)[0]
                spectre = np.clip(np.sqrt(s / max(1e-9, float(s.max()))), 0, 1)
        except Exception:
            spectre = None
    try:
        return jarvis_voix_flux.jouer(texte, voix or voix_du_moment(), vitesse, FREQ, sortie, noter_niveau,
                                      interruption, hauteur)
    finally:
        niveau, spectre = 0.0, None
        historique_niveau.append((time.time(), 0.0))


def _fichier_phrase(texte, voix, vitesse):
    # Les anciens fichiers pouvaient contenir la voix enfant sous une clé adulte.
    cle = hashlib.md5(f"{voix}|{vitesse}|{texte}".encode("utf-8")).hexdigest()[:16]
    return os.path.join(DOSSIER_CACHE, "adulte-" + cle + ".npy")


def _stocker_phrase(fichier, son):
    with tempfile.NamedTemporaryFile(dir=DOSSIER_CACHE, delete=False) as sortie:
        provisoire = sortie.name
    try:
        with open(provisoire, "wb") as sortie:
            np.save(sortie, son, allow_pickle=False)
        os.replace(provisoire, fichier)
    finally:
        if os.path.exists(provisoire):
            os.remove(provisoire)


def preparee_sur_disque(texte):
    return os.path.isfile(_fichier_phrase(texte, VOIX, VITESSE))


def preparer(phrases, *, lecture_seule=False):
    """Le cache réutilisable reste attaché à la voix habituelle, même pendant un changement de profil."""
    if av is None or MOTEUR != "edge":
        return
    if not lecture_seule:
        os.makedirs(DOSSIER_CACHE, exist_ok=True)
    manquantes = []
    for texte in phrases:
        with _verrou_cache:
            voix, vitesse = VOIX, VITESSE
        fichier = _fichier_phrase(texte, voix, vitesse)
        try:
            son = None
            if os.path.isfile(fichier):
                try:
                    son = np.load(fichier, allow_pickle=False)
                except (OSError, ValueError, EOFError):
                    pass
            fabriquer = son is None or not isinstance(son, np.ndarray) or not son.size or son.dtype.kind not in "fi"
            if fabriquer and lecture_seule:
                manquantes.append(texte)
                continue
            if fabriquer:
                son = _son_pour(texte, voix=voix)
            with _verrou_cache:
                if (voix, vitesse) != (VOIX, VITESSE):
                    continue
                _cache[texte] = son
            if fabriquer:
                _stocker_phrase(fichier, son)
        except Exception as erreur:
            if lecture_seule:
                manquantes.append(texte)
            print("Phrase non préparée :", texte, erreur)
    if lecture_seule:
        return manquantes


NOTES_BIP = ((880, 0.09), (1320, 0.13))    # les deux notes du bip : (fréquence, durée)


VOLUME_BIP = 0.4     # 0 à 1 (0,25 avant le 17/11/2026 : trop faible ; 0,6 encore un peu faible)


def bip(attendre=True, toujours=False):
    """Petit son de réveil (deux notes montantes), presque instantané.
    attendre=False : le son est lancé et l'on rend la main aussitôt (l'écoute démarre pendant le bip).
    En mode nuit, pas de bip, sauf pour un rappel (toujours=True)."""
    if sd is None or (mode_nuit() and not toujours):
        return
    try:
        freq = 44100
        notes = []
        for hz, duree in NOTES_BIP:
            t = np.linspace(0, duree, int(freq * duree), endpoint=False)
            enveloppe = np.minimum(1, np.minimum(t / 0.008, (duree - t) / 0.03))
            notes.append(VOLUME_BIP * np.sin(2 * np.pi * hz * t) * enveloppe)
        _jouer_sd(np.concatenate(notes).astype(np.float32), freq, "sons")
        if attendre:
            sd.wait()
    except Exception as erreur:
        print("Bip impossible :", erreur)


NOTES_FIN_ECOUTE = ((988, 0.05), (659, 0.09))   # « j'ai entendu » : deux notes douces qui descendent
VOLUME_FIN_ECOUTE = 0.56                          # en proportion de VOLUME_BIP : bien plus discret que le bip


def bip_fin_ecoute():
    """Petit son léger quand Jarvis arrête d'écouter (ta demande est entendue), différent du bip de réveil.
    Sans attendre : la retranscription commence pendant qu'il sonne. Pas en mode nuit."""
    if sd is None or mode_nuit() or not VOLUME_FIN_ECOUTE:
        return
    try:
        freq = 44100
        notes = []
        for hz, duree in NOTES_FIN_ECOUTE:
            t = np.linspace(0, duree, int(freq * duree), endpoint=False)
            enveloppe = np.minimum(1, t / 0.005) * np.exp(-t * 22)        # attaque douce, s'éteint vite
            notes.append(VOLUME_FIN_ECOUTE * VOLUME_BIP * np.sin(2 * np.pi * hz * t) * enveloppe)
        _jouer_sd(np.concatenate(notes).astype(np.float32), freq, "sons")
    except Exception as erreur:
        print("Son de fin d'écoute impossible :", erreur)


NOTES_FIN = ((1568, 0.07), (1319, 0.07), (1047, 0.16))   # petit carillon descendant : « c'est prêt »


def son_fini():
    """Petit carillon joué quand une longue tâche est terminée, juste avant la réponse (pas en mode nuit)."""
    if sd is None or mode_nuit():
        return
    try:
        freq = 44100
        notes = []
        for hz, duree in NOTES_FIN:
            t = np.linspace(0, duree, int(freq * duree), endpoint=False)
            enveloppe = np.minimum(1, t / 0.006) * np.exp(-t * 9)
            notes.append(0.25 * np.sin(2 * np.pi * hz * t) * enveloppe)
        _jouer_sd(np.concatenate(notes).astype(np.float32), freq, "sons")
        sd.wait()
    except Exception as erreur:
        print("Son de fin impossible :", erreur)


def _decouper(texte):
    """Découpe un long texte en morceaux d'une ou plusieurs phrases."""
    phrases = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", texte) if p.strip()]
    morceaux, courant = [], ""
    for phrase in phrases:
        if courant and len(courant) + len(phrase) > TAILLE_MORCEAU:
            morceaux.append(courant)
            courant = phrase
        else:
            courant = (courant + " " + phrase).strip()
    if courant:
        morceaux.append(courant)
    return morceaux


def _morceau(texte):
    global morceau_en_cours, numero_morceau, debut_morceau
    morceau_en_cours, debut_morceau = sans_balises_voix(texte or ""), time.time()
    numero_morceau += 1


PAUSE_VOIX_EN_LIGNE_S = 300
_voix_en_ligne = {"bloquee": 0.0}


def _voix_en_ligne_en_panne():
    """2.23 (n° 237) : Internet coupé : Jarvis ne réessaie pas la voix en ligne à chaque phrase (jusqu'à 25 s perdues)."""
    _voix_en_ligne["bloquee"] = time.monotonic() + PAUSE_VOIX_EN_LIGNE_S


def speak(texte, interruption=None, toujours=False):
    """Fait parler Jarvis avec la voix naturelle (ou la voix Windows en secours).
    Si « interruption » est donnée, la lecture peut être coupée : renvoie alors True.
    En mode nuit, le texte est seulement écrit dans la fenêtre de discussion, sauf pour un rappel (toujours=True)."""
    if not texte:
        return False
    try:                                           # 2.05 : demande venue de Telegram : la réponse part là-bas
        import jarvis_telegram
        if jarvis_telegram.capturer(texte, toujours):
            return False
    except Exception:
        pass
    a_deux_voix = OUVRE_AUTRE_VOIX in texte
    if a_deux_voix and (mode_nuit() and not toujours or av is None or sd is None):
        texte = sans_balises_voix(texte)
    # Ce que Jarvis dit s'écrit aussi dans la fenêtre de discussion (sauf si un texte à garder y est affiché)
    if afficher and time.time() >= _garde_affichage:
        try:
            afficher(sans_balises_voix(texte))
        except Exception:
            pass
    if mode_nuit() and not toujours:
        print("JARVIS (mode nuit, sans voix) :", texte)
        time.sleep(min(5.0, 1.0 + len(texte) / 40))       # le temps de lire le début
        return False
    print("JARVIS :", sans_balises_voix(texte))
    ecoute = {} if interruption is None else {"interruption": interruption}      # 2.24 (B15) : la voix de Windows se coupe aussi
    if av is None or sd is None:
        _morceau(texte)
        return bool(voix_windows(texte, **ecoute))
    son_pret = _cache.get(texte)
    if son_pret is not None and not voix_enfant_active() and MOTEUR == "edge":   # les phrases préparées sont dans la voix habituelle
        try:
            _morceau(texte)
            return _jouer_echantillons(son_pret, interruption=interruption)
        except sd.PortAudioError:
            # Refaire la synthèse ne réparera pas une sortie débranchée.
            return bool(voix_windows(texte, **ecoute))
        except Exception as erreur:
            print("Lecture directe impossible :", erreur)

    avec_voix = _morceaux_et_voix(texte)
    morceaux = [m for m, _ in avec_voix]
    if _son_pour is _SON_POUR_ORIGINAL and time.monotonic() < _voix_en_ligne["bloquee"]:
        _morceau(texte)
        return bool(voix_windows(" ".join(morceaux), **ecoute))
    sons = queue.Queue()
    arret = threading.Event()
    # Jarvis 2 : le premier morceau est joué PENDANT qu'il arrive d'Internet (jarvis_voix_flux) ; les suivants sont
    # préparés pendant ce temps, comme avant. Pas quand un essai a remplacé la fabrication du son (_son_pour).
    premier_en_flux = bool(VOIX_EN_DIRECT and morceaux and _son_pour is _SON_POUR_ORIGINAL)

    def fabriquer():
        for morceau, voix in avec_voix[1 if premier_en_flux else 0:]:
            if arret.is_set():
                return
            try:
                sons.put(_son_pour(morceau, varier=True, voix=voix))
            except Exception as erreur:
                sons.put(erreur)
                return
        sons.put(None)

    threading.Thread(target=fabriquer, daemon=True).start()
    deja_dit = 0
    if premier_en_flux:
        _morceau(morceaux[0])
        try:
            if _dire_en_direct(morceaux[0], avec_voix[0][1], interruption):
                arret.set()
                return True
        except Exception as erreur:
            print("Voix en direct indisponible (", type(erreur).__name__, erreur, ") : méthode habituelle.")
            try:
                if _jouer_echantillons(_son_pour(morceaux[0], varier=True, voix=avec_voix[0][1]), interruption=interruption):
                    arret.set()
                    return True
            except Exception as erreur2:
                print("Voix naturelle indisponible (", erreur2, ") : voix Windows utilisée.")
                if not isinstance(erreur2, sd.PortAudioError):
                    _voix_en_ligne_en_panne()
                arret.set()
                _morceau(texte)
                return bool(voix_windows(" ".join(morceaux), **ecoute))
        deja_dit = 1
    try:
        while True:
            # 2.24 (B15) : entre deux morceaux, on n'écoutait plus. Si la voix tardait, « stop » et « Jarvis » attendaient
            # la suite, et au-delà de 2 s de parole les premiers mots étaient jetés.
            limite = time.monotonic() + DELAI_VOIX_S + MARGE_VOIX_S      # 2.14 : jamais d'attente sans fin
            while True:
                reste = max(0.0, limite - time.monotonic())
                try:
                    son = sons.get(timeout=reste if interruption is None else min(0.05, reste))
                    break
                except queue.Empty:
                    if interruption is not None and interruption():
                        return True
                    if time.monotonic() >= limite:
                        son = TimeoutError("voix en ligne trop lente")
                        break
            if son is None:
                return False
            if isinstance(son, Exception):
                print("Voix naturelle indisponible (", son, ") : voix Windows utilisée.")
                _voix_en_ligne_en_panne()
                _morceau(" ".join(morceaux[deja_dit:]))
                return bool(voix_windows(" ".join(morceaux[deja_dit:]), **ecoute))
            _morceau(morceaux[deja_dit] if deja_dit < len(morceaux) else "")
            try:
                if _jouer_echantillons(son, interruption=interruption):
                    return True
            except sd.PortAudioError:
                _morceau(" ".join(morceaux[deja_dit:]))
                return bool(voix_windows(" ".join(morceaux[deja_dit:]), **ecoute))
            deja_dit += 1
    finally:
        arret.set()


if __name__ == "__main__":
    bip()
    speak("Bonjour. Je parle maintenant avec ma nouvelle voix. "
          "Les longues réponses sont préparées morceau par morceau, pour commencer plus vite.")
