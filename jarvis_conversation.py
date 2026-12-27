"""
JARVIS - mode conversation vocale (publié en 1.70, réservé à l'abonnement Claude Pro ou supérieur).

Un interrupteur dans les Réglages (« Voix et son », partie « Conversation vocale »), éteint par défaut, qui ne s'allume
que si un abonnement Claude Pro est détecté (claude auth status). Éteint, Jarvis se comporte exactement comme avant :
rien de ce fichier n'est utilisé. Allumé, trois choses changent :

1. Les réponses de Claude sont dites AU FUR ET À MESURE qu'il les écrit : la première phrase part dès
   qu'elle est complète, le son de la suivante se prépare pendant que la première se dit (« Flux »).
2. On peut couper la parole à Jarvis simplement en parlant, sans dire « stop » ni « Jarvis » (détection de
   voix Silero, déjà présente avec faster-whisper). Avec des haut-parleurs, ce que Jarvis dit lui-même
   n'est jamais pris pour une coupure (niveau du micro comparé à ce que Jarvis joue, et mots comparés au
   texte qu'il est en train de dire).
3. La conversation reste ouverte plus longtemps après chaque réponse (SESSION secondes), et, si on le
   demande (SANS_NOM), Jarvis répond aussi sans qu'on dise « Jarvis ».

Les réglages ci-dessous sont modifiables dans Réglages > Voix et son > Conversation vocale.
"""

import collections
import json
import os
import queue
import re
import threading
import time

import numpy as np

ACTIF = False          # l'interrupteur
AUTORISE = False       # vrai seulement si Claude est relié à un abonnement Claude Pro (ou supérieur) : voir abonnement_pro()
VERIFIER = True        # les essais mettent False pour fixer AUTORISE à la main
SANS_NOM = False       # répondre aussi sans « Jarvis » (en plus de la conversation ouverte)
CASQUE = False         # False : haut-parleurs (anti-écho renforcé) ; True : casque (coupure immédiate)
SESSION = 30           # secondes pendant lesquelles Jarvis attend la suite, sans « Jarvis »

SEUIL_VOIX = 0.6       # probabilité de parole (Silero) à partir de laquelle on entend une voix
BLOCS_VOIX = 3         # sur les 5 derniers blocs de 0,1 s, combien doivent contenir de la voix avant de couper Jarvis
DELAI_PATIENCE = 6.0   # secondes sans la moindre parole de Claude avant « Je m'en occupe »
TAILLE_MORCEAU = 220   # un morceau de réponse dépasse rarement cette longueur
MOTS_SANS_NOM = 3      # sans « Jarvis », une phrase plus courte est ignorée

_FIN_DE_PHRASE = re.compile(r"(?<=[.!?…])\s+")
_BALISE = re.compile(r"(?m)^\s*(?:[A-ZÉÈ_]{4,}|RETENIR|OUBLIER)\s*:")     # lignes internes (RETENIR : …) : jamais dites


# ----- Détection de voix -----

_vad = None
_verrou_vad = threading.Lock()
# 2.20 : au démarrage, Whisper et la détection de voix importaient faster_whisper en même temps, chacun dans son fil :
# Python arrêtait l'un des deux (« deadlock detected by _ModuleLock('faster_whisper.vad') ») et Whisper restait coupé
# toute la session (vu chez 7 PC sur 10 en 2.19, et déjà en 2.17 et 2.18). Les deux imports passent par ce verrou.
VERROU_IMPORT_WHISPER = threading.RLock()


# 2.22 : entre deux calculs, les fils de Whisper tournaient dans le vide 200 ms avant de dormir ; 20 ms suffisent. Mesuré sur
# 40 vraies demandes : mêmes textes, aussi rapide, 11 % de processeur en moins (à 0 ms : 0,1 s plus lent, donc pas retenu).
# À régler avant le premier import de Whisper ; un réglage déjà choisi sur le PC est respecté.
os.environ.setdefault("KMP_BLOCKTIME", "20")


def importer_whisper():
    """La classe WhisperModel, importée sous le verrou commun (jamais en même temps que la détection de voix)."""
    with VERROU_IMPORT_WHISPER:
        from faster_whisper import WhisperModel
    return WhisperModel


def _modele():
    global _vad
    with _verrou_vad:
        if _vad is None:
            with VERROU_IMPORT_WHISPER:
                from faster_whisper.vad import get_vad_model        # Silero VAD, livré avec faster-whisper
            _vad = get_vad_model()
        return _vad


def probabilite_voix(audio):
    """Probabilité de parole (0 à 1) de chaque fenêtre de 32 ms de l'audio (réel 16 kHz, de -1 à 1)."""
    audio = np.asarray(audio, dtype=np.float32)
    taille = (len(audio) // 512) * 512
    if taille == 0:
        return np.zeros(0, dtype=np.float32)
    modele = _modele()
    with _verrou_vad:
        return np.asarray(modele(audio[:taille].copy()), dtype=np.float32).reshape(-1)


derniere_voix_faible = None


def parole_faible(audio, *, detection_seule=False):
    """16 kHz. Mesure sur copie, gain progressif uniquement pendant la parole confirmée.
    Le reste du signal reste au gain unité. Aucun réglage du périphérique ne change.
    """
    if len(audio) < 512 * 8 or len(audio) > 16000 * 31:
        return audio, False
    pic = float(np.max(np.abs(audio)))
    if not 0.001 <= pic < 0.5:
        return audio, False
    trames = audio[:len(audio) // 512 * 512].reshape(-1, 512)
    rms = np.sqrt(np.mean(trames * trames, axis=1))
    fond, fort = np.percentile(rms, (15, 95))
    if fort < max(0.00015, 4 * fond):
        return audio, False
    try:
        # Cette copie ne sert qu'à détecter la parole, jamais à la transcription.
        voix = probabilite_voix(audio * min(64., 0.35 / pic))
        if voix.shape != rms.shape:
            return audio, False
    except Exception:
        return audio, False
    actif = (voix >= 0.70) & (rms >= max(0.00012, 3 * fond))
    if not np.any(actif[2:] & actif[1:-1] & actif[:-2]):
        return audio, False
    if detection_seule:
        return audio, True
    # Début et fin de syllabe : prolonger uniquement si le détecteur voit encore
    # de la voix et que la trame se détache du bruit de fond.
    voisins = np.convolve(actif.astype(np.int8), np.ones(5, dtype=np.int8), mode="same")
    actif |= (voisins > 0) & (voix >= 0.5) & (rms >= max(0.00012, 3 * fond))
    # Les bords de chaque groupe de trames sont fondus sur 8 ms.
    poids = np.repeat(actif.astype(np.float32), 512)
    rampe = np.linspace(0, 1, 128, dtype=np.float32)
    for i in np.flatnonzero(actif & ~np.r_[False, actif[:-1]]) * 512:
        poids[i:i+128] *= rampe
    for i in (np.flatnonzero(actif & ~np.r_[actif[1:], False]) + 1) * 512:
        poids[i-128:i] *= rampe[::-1]
    resultat = audio.copy()
    resultat[:len(poids)] *= 1 + poids * (min(12. if pic <= 0.04 else 6., 0.7 / pic) - 1)
    return resultat, True


def _mots(texte):
    return re.findall(r"\w+", (texte or "").lower())


_recents = collections.deque(maxlen=8)    # les derniers morceaux dits par Jarvis (son propre écho vient de là)
_dernier_dit = 0.0                         # quand Jarvis a parlé pour la dernière fois
FENETRE_ECHO = 12.0                        # secondes pendant lesquelles ce qu'il a dit peut encore revenir par le micro
MOTS_PROPRES_MINIMUM = 1                   # haut-parleurs : mots qui ne sont pas les siens avant de le couper
# Écho mesuré au son : le micro doit entendre nettement plus fort que l'écho attendu de ce que Jarvis joue
RAPPORT_VOIX_ECHO = 2.0                    # ta voix : au moins 2 fois le niveau de l'écho attendu
QUANTILE_ECHO = 0.7                        # l'écho attendu est pris parmi ses valeurs hautes (prudence)
SEUIL_BRUIT = 0.02                         # en dessous (crête du micro), ce n'est pas une voix qui parle à Jarvis
DECALAGES_ECHO = np.arange(0.0, 0.61, 0.05)   # retard possible entre le son joué et son retour dans le micro
_POINTS_ECHO = np.linspace(0.0, 0.4, 9)    # le son joué pendant les 0,4 s qui précèdent (avec la résonance de la pièce)
_echo = {"gain": None, "decalage": 0.1}    # l'écho mesuré, gardé d'une réponse à l'autre (même pièce, même volume)
source_niveau = None                       # essais : fonction qui renvoie [(instant, niveau joué)]
SILENCE_FIN_CONVERSATION = 0.7             # fin de ta phrase plus vite repérée (1,8 s gardées après « de », « sur »…)
FAISCEAU_CONVERSATION = 5                  # inchangé : mesuré le 27/11, 1 hypothèse au lieu de 5 ne fait rien gagner sur ce PC
PREMIER_MORCEAU_MIN = 40                   # la première phrase longue est dite dès sa première virgule
_VIRGULE = re.compile(r"[,;:]\s")


HESITATION = True                          # « Alors… » dit pendant que Claude commence sa réponse
DELAI_HESITATION = 2.0                     # secondes après la fin de ta phrase sans aucun mot de Claude : le petit mot
fin_de_parole = [0.0]                      # quand tu as fini de parler (donné par jarvis_claude.transcrire)
HESITATIONS = ("Alors…", "Voyons…", "Euh, alors…", "Voyons voir…")
_sons_hesitation = {}                      # (moteur, voix) -> {texte: son}
_preparation_hesitation = set()
_derniere_hesitation = [""]


_SALUTATION = re.compile(r"^\W*(?:(?:jarvis|oh|eh|hé|ah)\W+)*(?:bonjour|bonsoir|salut|coucou|hello|bon matin|re ?bonjour)\b", re.I)


def est_salutation(texte):
    """« Bonjour Jarvis, comment vas-tu ? » : la réponse commence par « Bonjour », pas par « Alors… »."""
    return bool(_SALUTATION.search(texte or ""))


def preparer_hesitations(voix):
    """Fabrique d'avance le son des petits mots, dans la voix du moment (rien n'est joué)."""
    cle = (getattr(voix, "MOTEUR", "edge"), getattr(voix, "VOIX", ""))
    if cle in _preparation_hesitation:
        return
    _preparation_hesitation.add(cle)
    sons = _sons_hesitation.setdefault(cle, {})
    for texte in HESITATIONS:
        try:
            sons[texte] = voix._son_pour(texte)
        except Exception as erreur:
            print("Petit mot d'attente non préparé :", texte, erreur)
            _preparation_hesitation.discard(cle)
            return


def hesitation_prete(voix):
    """(texte, son) d'un petit mot déjà prêt dans la voix du moment, ou None (il est alors préparé pour la suite)."""
    if voix.voix_enfant_active():
        return None
    cle = (getattr(voix, "MOTEUR", "edge"), getattr(voix, "VOIX", ""))
    sons = _sons_hesitation.get(cle) or {}
    choix = [t for t in sons if t != _derniere_hesitation[0]] or list(sons)
    if not choix:
        threading.Thread(target=preparer_hesitations, args=(voix,), daemon=True).start()
        return None
    import random
    texte = random.choice(choix)
    _derniere_hesitation[0] = texte
    return texte, sons[texte]


def _historique_joue():
    if source_niveau is not None:
        return list(source_niveau())
    try:
        import jarvis_voix
        return list(jarvis_voix.historique_niveau)
    except Exception:
        return []


def silence_fin(valeur):
    return min(valeur, SILENCE_FIN_CONVERSATION) if actif() else valeur


def faisceau(valeur):
    return min(valeur, FAISCEAU_CONVERSATION) if actif() else valeur


_ABONNEMENTS = ("pro", "max", "ultra", "team", "enterprise")      # « Pro ou supérieur »
_derniere_verif = 0.0
_verif_demarree = False


def abonnement_pro(force=False):
    """Vrai si Claude est installé, connecté à un compte claude.ai avec un abonnement Pro (ou supérieur).
    Le mode conversation ne marche bien qu'avec lui (réponses en continu, coupure) : avec un autre assistant ou
    sans abonnement, il reste éteint. Résultat gardé 10 minutes ; une erreur ne retire pas une autorisation acquise."""
    global AUTORISE, _derniere_verif
    if not force and _derniere_verif and time.time() - _derniere_verif < 600:
        return AUTORISE
    ok = None
    try:
        import subprocess
        import jarvis_claude_reglages as cr
        if not cr.installe():
            ok = False
        else:
            r = subprocess.run([cr.CLAUDE_EXE, "auth", "status"], capture_output=True, text=True, timeout=25,
                               creationflags=cr._SANS_FENETRE, encoding="utf-8", errors="replace")
            d = json.loads(r.stdout or "{}")
            ok = (bool(d.get("loggedIn")) and d.get("authMethod") == "claude.ai"
                  and str(d.get("subscriptionType") or "").lower() in _ABONNEMENTS)
    except Exception as erreur:
        print("Abonnement Claude (vérification) :", erreur)
    if ok is not None and VERIFIER:
        AUTORISE = ok
        _derniere_verif = time.time()
    return AUTORISE


def actif():
    """Le mode conversation est vraiment en marche : interrupteur allumé ET abonnement Claude Pro."""
    return bool(ACTIF and AUTORISE)


def demarrer_verification():
    """Vérifie l'abonnement au démarrage, puis toutes les 10 minutes (en arrière-plan)."""
    global _verif_demarree
    if _verif_demarree:
        return
    _verif_demarree = True

    def boucle():
        dernier = None
        while True:
            try:
                if VERIFIER:
                    ok = abonnement_pro(force=True)
                    if ok != dernier:
                        if ACTIF and not ok:
                            print("(Mode conversation vocale : réservé à Claude Pro, il reste éteint sur ce PC.)")
                        dernier = ok
            except Exception:
                pass
            time.sleep(600)
    threading.Thread(target=boucle, daemon=True, name="abonnement-conversation").start()

    def chauffer():
        time.sleep(12)                  # les réglages sont appliqués entre-temps
        try:
            if ACTIF and HESITATION:
                import jarvis_voix
                preparer_hesitations(jarvis_voix)
        except Exception as erreur:
            print("Petits mots d'attente :", erreur)
    threading.Thread(target=chauffer, daemon=True, name="petits-mots-prechauffage").start()


def noter_dit(texte):
    """Garde ce que Jarvis est en train de dire : le micro risque de le réentendre."""
    global _dernier_dit
    maintenant = time.time()
    # Une reprise après une longue pause ne doit pas réactiver les anciens mots.
    if not 0 <= maintenant - _dernier_dit <= FENETRE_ECHO:
        _recents.clear()
    if texte and texte.strip():
        _recents.append(texte)
    _dernier_dit = maintenant


def _texte_recent(dit=""):
    return " ".join(list(_recents) + [dit or ""])


def mots_propres(entendu, dit=""):
    """Les mots entendus qui ne figurent nulle part dans ce que Jarvis vient de dire."""
    connus = set(_mots(_texte_recent(dit)))
    return [m for m in _mots(entendu) if m not in connus]


def est_echo(entendu, dit):
    """Vrai si ce que le micro a entendu ressemble à ce que Jarvis est en train de dire ou vient de dire
    (écho du haut-parleur) : le morceau en cours, mais aussi les précédents."""
    mots = _mots(entendu)
    if not mots:
        return True
    connus = set(_mots(_texte_recent(dit)))
    return sum(1 for m in mots if m in connus) / len(mots) >= 0.6


def est_copie_de_reponse(demande, reponse, minimum=6):
    """Vrai si la « demande » entendue commence par une suite de mots de la dernière réponse de Jarvis : le micro a
    réentendu Jarvis (rapport du PC 4c2f22, 04/12/2026 : sa réponse lui était renvoyée comme une demande, en boucle).
    Il faut au moins « minimum » mots qui se suivent (une vraie réponse courte, « oui », « non », ne ressemble à rien)."""
    import difflib
    d, r = _mots(demande), _mots(reponse)
    if len(d) < minimum or len(r) < minimum:
        return False
    tete = d[:12]
    n = len(tete)
    cible = " ".join(tete)
    for i in range(max(1, len(r) - n + 1)):
        fenetre = r[i:i + n]
        if fenetre == tete or difflib.SequenceMatcher(None, cible, " ".join(fenetre)).ratio() >= 0.88:
            return True
    return False


def est_residu_d_echo(versions):
    """Vrai si la « demande » entendue juste après une coupure n'est que l'écho de Jarvis (« surface », « On surface,
    là » après « …en surface, la Méditerranée… »). « versions » : les retranscriptions (Whisper, Vosk) de la phrase."""
    if not actif() or time.time() - _dernier_dit > FENETRE_ECHO:
        return False
    connus = set(_mots(_texte_recent()))
    if not connus:
        return False
    parts = []
    for version in versions or []:
        mots = _mots(version)
        if mots:
            parts.append((len(mots), sum(1 for m in mots if m in connus) / len(mots)))
    if not parts:
        return False
    if min(n for n, _ in parts) <= 4:                    # phrase courte : une des versions suffit
        return max(p for _, p in parts) >= 0.6
    return min(p for _, p in parts) >= 0.6                # phrase longue : toutes les versions



def _jouer_ou_windows(voix, son, morceau, hote):
    """Joue un morceau ; si la sortie son refuse (appareil introuvable), la voix Windows le dit à la place."""
    try:
        return voix._jouer_echantillons(son, interruption=hote.interruption)
    except Exception as erreur:
        print("Lecture impossible (", erreur, ") : voix Windows utilisée.")
        try:
            return voix.voix_windows(morceau, interruption=hote.interruption) is True
        except Exception as erreur2:
            print("Voix Windows impossible aussi :", erreur2)
        return False

class CoupureParole:
    """Entend ta voix par-dessus celle de Jarvis. À appeler avec chaque bloc de son du micro."""

    FENETRE = 8192     # 0,5 s de son gardé (16 fenêtres de 512 échantillons)

    def __init__(self):
        self.tampon = np.zeros(0, dtype=np.float32)
        self.historique = collections.deque(maxlen=5)
        self.blocs = collections.deque(maxlen=BLOCS_VOIX + 4)   # les derniers blocs : le début de ta phrase
        self.mesures = collections.deque(maxlen=40)            # (instant, crête du micro) des 4 dernières secondes

    def remettre_a_zero(self):
        self.tampon = np.zeros(0, dtype=np.float32)
        self.historique.clear()
        self.blocs.clear()
        self.mesures.clear()

    def au_dessus_de_l_echo(self, bloc, instant=None):
        """Vrai si le micro entend nettement plus fort que l'écho de ce que Jarvis joue : quelqu'un parle.
        L'écho (son gain et son retard) est mesuré en continu en comparant le micro au son joué."""
        t = time.time() if instant is None else instant
        m = float(np.percentile(np.abs(bloc), 98)) if len(bloc) else 0.0
        self.mesures.append((t, m))
        hist = _historique_joue()
        if len(hist) < 2 or hist[-1][0] < t - 1.5:
            return m > SEUIL_BRUIT                  # Jarvis ne joue rien en ce moment : pas d'écho possible
        ht = np.array([h[0] for h in hist])
        hv = np.array([h[1] for h in hist])
        T = np.array([x[0] for x in self.mesures])
        M = np.array([x[1] for x in self.mesures])
        meilleur = None
        self.compte = getattr(self, "compte", 0) + 1
        mesurer = _echo["gain"] is None or self.compte % 5 == 0      # l'écho est remesuré toutes les 0,5 s
        for decalage in (DECALAGES_ECHO if mesurer else ()):
            joue = np.interp(T[:, None] - decalage - _POINTS_ECHO[None, :], ht, hv, left=0.0, right=0.0).max(axis=1)
            ok = joue > 0.05
            if ok.sum() < 8:
                continue
            gain = float(np.quantile(M[ok] / joue[ok], QUANTILE_ECHO))
            ecart = float(np.median(np.abs(M[ok] - gain * joue[ok]))) / (float(np.median(M[ok])) + 1e-6)
            if meilleur is None or ecart < meilleur[0]:
                meilleur = (ecart, float(decalage), gain)
        if meilleur is not None:
            _echo["decalage"] = meilleur[1]
            _echo["gain"] = meilleur[2] if _echo["gain"] is None else 0.7 * _echo["gain"] + 0.3 * meilleur[2]
        if _echo["gain"] is None:
            return False                            # écho pas encore mesuré : prudence, pas de coupure à la voix
        joue_la = float(np.interp(t - _echo["decalage"] - _POINTS_ECHO, ht, hv, left=0.0, right=0.0).max())
        return m > RAPPORT_VOIX_ECHO * _echo["gain"] * joue_la + SEUIL_BRUIT

    def voix_entendue(self, octets, anti_echo=False, instant=None):
        """Vrai quand de la voix est entendue depuis assez longtemps (BLOCS_VOIX blocs de suite).
        anti_echo (haut-parleurs) : un bloc ne compte que s'il dépasse nettement l'écho de Jarvis."""
        self.blocs.append(octets)
        bloc = np.frombuffer(octets, dtype=np.int16).astype(np.float32) / 32768.0
        au_dessus = self.au_dessus_de_l_echo(bloc, instant) if anti_echo else True
        self.tampon = np.concatenate([self.tampon, bloc])[-self.FENETRE:]
        if len(self.tampon) < self.FENETRE:
            return False
        try:
            probabilites = probabilite_voix(self.tampon)
        except Exception as erreur:
            print("Détection de voix indisponible :", erreur)
            return False
        # un bloc « avec voix » : une des 4 dernières fenêtres de 32 ms dépasse le seuil ; la voix est entendue quand
        # BLOCS_VOIX des 5 derniers blocs en ont (une petite pause entre deux mots ne remet pas tout à zéro)
        voix = bool(len(probabilites) and float(np.max(probabilites[-4:])) >= SEUIL_VOIX)
        self.historique.append(voix and au_dessus)
        return sum(self.historique) >= BLOCS_VOIX


_coupure = CoupureParole()


# ----- Fin de la phrase repérée à la voix -----

FIN_PAR_LA_VOIX = True      # False : la fin de la phrase est repérée comme avant (au texte de la première écoute)
SEUIL_FIN_VOIX = 0.5        # probabilité de parole (Silero) à partir de laquelle on parle encore
_chargement_vad = [False]


def _charger_vad_en_fond():
    """Prépare la détection de voix sans faire attendre l'écoute (une seule tentative)."""
    if _chargement_vad[0]:
        return
    _chargement_vad[0] = True

    def charger():
        try:
            _modele()
        except Exception as erreur:
            print("Détection de voix indisponible (fin de phrase repérée comme avant) :", erreur)

    threading.Thread(target=charger, daemon=True).start()


class FinDeParole:
    """Repère à la voix le moment où l'on a fini de parler. À appeler avec chaque bloc de son d'une demande.

    Mesuré le 05/12 sur 517 vraies demandes : Jarvis attendait 2,3 s de silence après le dernier mot au lieu
    de 1 s, parce que le texte provisoire de la première écoute (Vosk) comptait comme de la parole tant qu'il
    n'était pas validé. Tant que la détection de voix n'est pas prête (ou si elle est en panne), « repere »
    rend None et l'écoute se termine exactement comme avant."""

    FENETRE = 8192     # 0,5 s de son gardé

    def __init__(self):
        self.tampon = np.zeros(0, dtype=np.float32)
        self.derniere_voix = None
        self.pret = False

    def bloc(self, octets, instant):
        if not FIN_PAR_LA_VOIX:
            return
        try:
            bloc = np.frombuffer(octets, dtype=np.int16).astype(np.float32) / 32768.0
            self.tampon = np.concatenate([self.tampon, bloc])[-self.FENETRE:]
            if _vad is None:
                _charger_vad_en_fond()
                self.pret = False
                return
            if len(self.tampon) < self.FENETRE:
                return
            probabilites = probabilite_voix(self.tampon)
        except Exception as erreur:
            if self.pret:
                print("Détection de voix en panne (fin de phrase repérée comme avant) :", erreur)
            self.pret = False
            return
        voix = bool(len(probabilites) and float(np.max(probabilites[-4:])) >= SEUIL_FIN_VOIX)
        if voix or not self.pret:
            self.derniere_voix = instant          # premier avis : par prudence, on fait comme si l'on parlait
        self.pret = True

    def repere(self, dernier_changement):
        """Le dernier instant où l'on parlait encore : voix entendue, ou texte de la première écoute qui
        change (une voix très basse que la détection n'entendrait pas). None : pas d'avis."""
        if not self.pret or self.derniere_voix is None or dernier_changement is None:
            return None
        return max(self.derniere_voix, dernier_changement)


coupe_par_voix = False      # vrai quand Jarvis vient d'être coupé par la voix (et non par « stop » ou « Jarvis »)
audio_coupure = []          # le début de la phrase qui a coupé Jarvis, pour ne pas le perdre


def preparer_coupure():
    global coupe_par_voix, audio_coupure
    coupe_par_voix = False
    audio_coupure = []
    _recents.clear()
    _coupure.remettre_a_zero()


def rejouer_debut(file_audio):
    """Remet en tête de la file du micro le début de la phrase qui a coupé Jarvis : « Attends, pour dimanche »
    n'est pas amputé de son début."""
    global audio_coupure
    blocs, audio_coupure = audio_coupure, []
    with file_audio.mutex:
        for bloc in reversed(blocs):
            file_audio.queue.appendleft(bloc)
        file_audio.not_empty.notify()


def abandonner_generation(hote, fil, flux, demande):
    """Coupé en pleine réponse : Claude est arrêté s'il écrivait encore (la demande suivante repart d'une
    conversation neuve, avec la mémoire de Jarvis), et ce qui a été dit est gardé dans la mémoire."""
    flux.abandonner()
    if fil.is_alive():
        try:
            hote.claude.arreter()
        except Exception as erreur:
            print("Arrêt de Claude :", erreur)
    dit = flux.dit.strip()
    if dit:
        try:
            hote.jarvis_memoire.noter_echange(demande, dit + " (coupé)", "claude", demande)
        except Exception as erreur:
            print("Mémoire :", erreur)
        hote.derniere_reponse = dit


# 05/12/2026 (rapport du PC 80271e : « quand tu parles, ça coupe », cinq réponses coupées) : quand Jarvis s'est laissé
# couper par la voix et que personne ne lui a rien dit ensuite (rien d'entendu, ou seulement son propre écho), c'est
# sa voix dans le micro qui l'a coupé. Au bout de deux fois de suite, il ne se laisse plus couper par la voix pendant
# dix minutes : « Jarvis » et « stop » le coupent toujours.
FAUSSES_COUPURES_MAX = 2
FENETRE_FAUSSES_COUPURES = 180.0
PAUSE_COUPURE = 600.0
_fausses_coupures = collections.deque(maxlen=FAUSSES_COUPURES_MAX)
_coupure_en_pause = [0.0]


def noter_coupure(utile, instant=None):
    """À appeler après chaque coupure par la voix. « utile » : une vraie demande a suivi."""
    t = time.time() if instant is None else instant
    if utile:
        _fausses_coupures.clear()
        return
    _fausses_coupures.append(t)
    if len(_fausses_coupures) >= FAUSSES_COUPURES_MAX and t - _fausses_coupures[0] <= FENETRE_FAUSSES_COUPURES:
        _fausses_coupures.clear()
        _coupure_en_pause[0] = t + PAUSE_COUPURE
        print("(Jarvis s'est coupé deux fois sans qu'on lui parle : sa propre voix revient dans le micro. Pendant dix "
              "minutes, il ne se laisse plus couper par la voix ; « Jarvis » et « stop » le coupent toujours.)")


def coupure_en_pause(instant=None):
    return (time.time() if instant is None else instant) < _coupure_en_pause[0]


def coupure_par_la_voix(octets, entendu, dit, instant=None):
    """Vrai si l'on parle par-dessus Jarvis. « entendu » : ce que la reconnaissance entend en ce moment ;
    « dit » : le morceau que Jarvis est en train de dire. Avec un casque, la voix seule suffit ; avec des
    haut-parleurs, il faut en plus des mots qui ne sont pas ceux de Jarvis."""
    if not actif() or coupure_en_pause(instant):
        return False
    if dit and (not _recents or _recents[-1] != dit):
        noter_dit(dit)
    if not _coupure.voix_entendue(octets, anti_echo=not CASQUE, instant=instant):
        return False
    if not CASQUE and (len(mots_propres(entendu, dit)) < MOTS_PROPRES_MINIMUM or est_echo(entendu, dit)):
        return False
    global coupe_par_voix, audio_coupure
    coupe_par_voix = True
    audio_coupure = list(_coupure.blocs)
    return True


# ----- Conversation ouverte -----

def delai_suite(delai):
    """Combien de temps Jarvis attend la suite sans qu'on redise « Jarvis »."""
    return max(delai, SESSION) if actif() else delai


def sans_nom(phrase, son_du_pc, bavardage):
    """Vrai si une phrase entendue sans « Jarvis » doit quand même recevoir une réponse.
    « son_du_pc » et « bavardage » sont des fonctions (appelées seulement si le mode est allumé)."""
    if not (actif() and SANS_NOM) or len(_mots(phrase)) < MOTS_SANS_NOM:
        return False
    return not son_du_pc() and not bavardage(phrase)


# ----- Réponse dite au fur et à mesure -----

_TECHNIQUE = re.compile(r"PreToolUse|hook error|jarvis_garde_jeux\.py|tool_use_error|No such tool available", re.I)


def erreur_outil(texte):
    if not _TECHNIQUE.search(texte):
        return None
    if re.search(r"demande d.abord l.accord", texte, re.I):
        try:
            import jarvis_permissions as droits
            categorie = droits.refus_recent()
            nom = droits.CATEGORIES.get(categorie, {}).get("nom")
            if nom and nom in texte and not droits._restreint():
                return f"Faut-il autoriser {nom} ? Pour confirmer, dire « oui, j’autorise »."
        except Exception:
            pass
        return "Cette action est bloquée. Quelle opération précise faut-il autoriser ?"
    return "Claude n’a pas pu utiliser l’outil demandé. Je ne peux pas confirmer le résultat."


def bruit_probable(texte):
    """Fragments sans demande, après les commandes et les réponses locales."""
    if re.fullmatch(r"quoi|ah+|comment|et|voilà|voila|euh+|o+h+ quelle \w+", texte):
        return True
    # Débuts de phrase tronqués, sans interrogation ni verbe de demande.
    if re.match(r"^(?:quant (?:un|une)|forme seul)\b", texte) and len(texte.split()) >= 6:
        return not re.search(r"\b(?:peux|pourrais|pourquoi|comment|quel\w*|dis|explique|cherche)\b", texte)
    mots = texte.split()
    if len(mots) in (2, 3) and (mots[0] == "a" or "wurde" in mots):
        import jarvis_reparation
        if jarvis_reparation.pret():
            return all(not jarvis_reparation._connu(m, set()) for m in mots if len(m) > 3) and any(
                len(m) > 6 for m in mots)
        # Aucun chargement synchrone sur le chemin de la voix.
        return "wurde" in mots or bool(re.fullmatch(r"a [a-z]{3,}mata", texte))
    return False


def _lisible(tout, termine):
    """La partie de la réponse qu'on peut dire : sans les lignes internes (RETENIR : …), même à moitié écrites."""
    if _TECHNIQUE.search(tout):
        return ""
    balise = _BALISE.search(tout)
    if balise:
        return tout[:balise.start()]
    if not termine:
        i = tout.rfind("\n")
        if i >= 0 and re.fullmatch(r"\s*[A-ZÉÈ_]+\s*", tout[i + 1:]):
            return tout[:i + 1]
    return tout


class Flux:
    """Dit la réponse de Claude pendant qu'il l'écrit. « hote » est le module jarvis_claude.

    Claude appelle recevoir(texte) à chaque bout écrit, puis terminer(). La première phrase complète est
    dite aussitôt ; le son de chaque phrase suivante est préparé pendant que la précédente se dit."""

    def __init__(self, hote, prefixe="", patience=""):
        self.hote = hote
        self.voix = hote.jarvis_voix
        self.prefixe = prefixe
        self.patience = patience
        self.tout = ""
        self.verrou = threading.Lock()
        self.fini = threading.Event()
        self.arret = threading.Event()
        self.sons = queue.Queue()
        self.dit = ""              # ce qui a vraiment été dit (utile si on est coupé)
        self.a_parle = False
        self.interrompu = False
        self.coupe_par_jarvis = False
        self.erreur_voix = None
        self.debut = time.time()
        self.premier_son = None    # le moment où la première parole a démarré
        self.t_texte = None        # premier mot écrit par Claude
        self.t_phrase = None       # premier morceau prêt à dire
        self.t_son = None          # son du premier morceau prêt
        self.remplissages = set()  # petits mots d'attente : ni retenus, ni comptés comme la réponse
        fin = fin_de_parole[0]
        self.depart = fin if 0 < self.debut - fin < 15 else self.debut      # l'attente compte depuis ta phrase
        self._sans_hesitation = bool(prefixe)     # « Bonsoir TonyNio ! » ouvre déjà la réponse
        self._fabricant = threading.Thread(target=self._fabriquer, daemon=True)
        self._lecteur = threading.Thread(target=self._lire, daemon=True)
        self._fabricant.start()
        self._lecteur.start()

    # appelés par Claude
    def recevoir(self, texte):
        with self.verrou:
            if self.t_texte is None and texte.strip():
                self.t_texte = time.time() - self.debut
            self.tout += texte

    def detail(self):
        f = lambda x: "?" if x is None else f"{x:.1f} s"
        apres = None if self.premier_son is None else self.premier_son + (self.debut - self.depart)
        return (f"première parole {f(self.premier_son)} après la demande ; "
                f"Claude écrit à {f(self.t_texte)}, 1re phrase à {f(self.t_phrase)}, son prêt à {f(self.t_son)} ; "
                f"réponse {f(apres)} après la fin de ta phrase")

    def terminer(self):
        self.fini.set()

    def attendre(self):
        """Attend la fin de la parole. Renvoie True si l'on a coupé Jarvis."""
        self._lecteur.join()
        return self.interrompu

    def abandonner(self):
        self.arret.set()
        self.sons.put(None)  # libère aussi le lecteur si la première synthèse est encore en cours

    # --- fabrication des sons (une phrase à l'avance) ---
    def _fabriquer(self):
        lu = 0
        patience_dite = False
        hesitation_dite = False
        try:
            while not self.arret.is_set():
                termine = self.fini.is_set()
                with self.verrou:
                    tout = self.tout
                reste = _lisible(tout, termine)[lu:]
                bout = ""
                if termine:
                    bout = reste
                else:
                    fins = list(_FIN_DE_PHRASE.finditer(reste))
                    if fins:
                        premier = lu == 0
                        bout = reste[:fins[0].end()] if premier else reste[:fins[-1].end()]
                    elif lu == 0 and len(reste) > PREMIER_MORCEAU_MIN:
                        virgule = _VIRGULE.search(reste, PREMIER_MORCEAU_MIN)
                        if virgule:
                            bout = reste[:virgule.end()]
                if bout.strip():
                    if self.t_phrase is None:
                        self.t_phrase = time.time() - self.debut
                    lu += len(bout)
                    for morceau in self._morceaux(bout):
                        if self.arret.is_set():
                            return
                        self._preparer(morceau)
                    continue
                if termine:
                    return
                if (HESITATION and not hesitation_dite and not self._sans_hesitation and lu == 0
                        and not tout.strip() and time.time() - self.depart > DELAI_HESITATION):
                    hesitation_dite = True
                    pret = hesitation_prete(self.voix)
                    if pret is not None:
                        self.remplissages.add(pret[0])
                        self.sons.put(pret)
                if (not patience_dite and self.patience and lu == 0 and not tout.strip()
                        and time.time() - self.debut > DELAI_PATIENCE):
                    patience_dite = True
                    self._preparer(self.patience)
                time.sleep(0.05)
        finally:
            self.sons.put(None)

    def _morceaux(self, bout):
        if getattr(self, "_anglais_ignore", False):
            return []
        if getattr(self, "demande", None):
            import jarvis_langage
            verifie = jarvis_langage.reponse_francaise(self.demande, bout)
            if verifie != bout:
                bout, self._anglais_ignore = verifie, True
        propre = re.sub(r"[*_#`>]", "", bout).strip()
        if self.prefixe:
            propre, self.prefixe = (self.prefixe + propre).strip(), ""
        if not propre:
            return []
        phrases = [p.strip() for p in _FIN_DE_PHRASE.split(propre) if p.strip()]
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

    def _preparer(self, morceau):
        try:
            if morceau in self.voix._cache and not self.voix.voix_enfant_active() and self.voix.MOTEUR == "edge":
                son = self.voix._cache[morceau]
            else:
                son = self.voix._son_pour(morceau, varier=True)
            if self.t_son is None:
                self.t_son = time.time() - self.debut
            self.sons.put((morceau, son))
        except Exception as erreur:
            self.sons.put((morceau, erreur))

    # --- lecture ---
    def _lire(self):
        hote = self.hote
        voix = self.voix
        deja = False
        try:
            while not self.arret.is_set():
                # Entre deux phrases, la synthèse ou le modèle peut tarder.
                # Le lecteur reste le seul à surveiller le micro, à partir de
                # preparer_parole(), avec les protections anti-écho habituelles.
                try:
                    element = self.sons.get(timeout=0.05 if deja else None)
                except queue.Empty:
                    if self.arret.is_set():
                        return
                    try:
                        coupe = hote.interruption()
                    except Exception:
                        # Une panne d'écoute ne doit ni relancer la voix ni bloquer la file.
                        continue
                    if coupe:
                        self.interrompu = True
                        self.coupe_par_jarvis = bool(hote.coupe_par_jarvis)
                        return
                    continue
                if element is None:
                    return
                morceau, son = element
                if self.arret.is_set():
                    return
                if isinstance(son, Exception):
                    print("Voix naturelle indisponible (", son, ") : voix Windows utilisée.")
                    self.erreur_voix = son
                    self.arret.set()
                    # Une hésitation n'est jamais la réponse. Le chemin sans flux
                    # pourra encore lire la réponse complète si elle arrive.
                    if morceau in self.remplissages:
                        return
                    if not deja:
                        hote.preparer_parole()
                        hote.etat("reponse")
                    noter_dit(morceau)
                    hote._jarvis_dans_texte = "jarvis" in morceau.lower()
                    voix._morceau(morceau)
                    if voix.voix_windows(morceau, interruption=hote.interruption) is True:
                        self.interrompu = True
                        self.coupe_par_jarvis = bool(hote.coupe_par_jarvis)
                    self.a_parle = True
                    self.dit += " " + morceau
                    return
                remplissage = morceau in self.remplissages
                if not deja:
                    deja = True
                    hote.preparer_parole()
                    hote.etat("reponse")
                if not remplissage and self.premier_son is None:
                    self.premier_son = time.time() - self.debut
                noter_dit(morceau)
                hote._jarvis_dans_texte = "jarvis" in morceau.lower()
                if remplissage:
                    voix._morceau(morceau)
                    print("JARVIS (attente) :", morceau)
                    if _jouer_ou_windows(voix, son, morceau, hote):
                        self.interrompu = True
                        self.coupe_par_jarvis = bool(hote.coupe_par_jarvis)
                        self.arret.set()
                        return
                    continue
                if voix.afficher and time.time() >= voix._garde_affichage:
                    try:
                        voix.afficher(morceau)
                    except Exception:
                        pass
                voix._morceau(morceau)
                print("JARVIS :", morceau)
                self.a_parle = True
                if _jouer_ou_windows(voix, son, morceau, hote):
                    self.interrompu = True
                    self.dit += " " + morceau                  # entendu au moins en partie
                    self.coupe_par_jarvis = bool(hote.coupe_par_jarvis)
                    self.arret.set()
                    return
                self.dit += " " + morceau
        finally:
            if self.interrompu:
                self.arret.set()


def utilisable(hote, silencieux=False):
    """Le flux est possible : mode conversation allumé, voix naturelle disponible, pas de mode nuit."""
    if not actif():
        return False
    voix = hote.jarvis_voix
    return voix.av is not None and voix.sd is not None and not voix.mode_nuit()
