# -*- coding: utf-8 -*-
"""JARVIS 2 - la voix jouée PENDANT qu'elle arrive d'Internet.

Avant, Jarvis attendait toute la phrase (edge-tts) avant de jouer le premier son : ~0,9 s pour une phrase courte,
dont 0,6 s avant le premier morceau. Ici, le son est décodé au fil de l'eau et la lecture démarre dès qu'il y en a
assez d'avance (DEBUT_S), soit environ 0,3 s plus tôt.

Prudence : si quoi que ce soit échoue AVANT le premier son, une exception remonte et jarvis_voix reprend son ancienne
méthode (rien n'est perdu). Une fois le son lancé, une coupure réseau termine simplement la phrase plus tôt.
Utilisé seulement pour le premier morceau d'une réponse : les suivants sont préparés pendant que le premier est dit."""
import asyncio
import collections
import io
import queue
import threading
import time

import numpy as np

DELAI_SORTIE_FIGEE = 12.0  # aucun échantillon lu, y compris si le pilote omet le signal de fin
DEBUT_S = 0.35            # secondes de son d'avance avant de commencer à jouer (le réseau ne doit pas trouer la phrase)
ATTENTE_MAX_S = 8.0       # sans premier son au bout de ce temps : on abandonne (l'ancienne méthode prend le relais)
ESSAIS = 3                # le service n'a renvoyé aucun son : nouvel essai (voir recevoir)
MAX_SON_S = 300           # 16/12/2026 (audit 2.13) : au-delà, le son en attente n'est plus décodé (mémoire bornée)

# 16/12/2026 (audit 2.13) : la dernière phrase jouée est-elle allée au bout ? (réseau coupé après le début du son,
# ou limite MAX_SON_S atteinte). Avant, une phrase coupée se terminait sans que rien ne le signale.
derniere = {"incomplete": False, "cause": ""}


class _FluxMP3(io.RawIOBase):
    """Fichier en lecture seule qui attend les morceaux de MP3 au fur et à mesure (pour av.open)."""

    def __init__(self):
        self._file = queue.Queue()
        self._reste = b""
        self._fini = False
        self._arrete = False
        self.erreur = None

    def ajouter(self, octets):
        if not self._arrete:
            self._file.put(octets)

    def finir(self, erreur=None):
        if erreur is not None or self.erreur is None:
            self.erreur = erreur
        self._file.put(None)

    def arreter(self):
        """16/12/2026 : plus rien n'est lu (interruption, fin de phrase) ; débloque une lecture en attente."""
        self._arrete = True
        self._file.put(None)

    def readable(self):
        return True

    def readinto(self, b):
        while not self._reste and not self._fini:
            if self._arrete:
                self._fini = True
                break
            try:
                morceau = self._file.get(timeout=ATTENTE_MAX_S)
            except queue.Empty:
                # 04/12/2026 (rapports 1f5079, 6400e2, ef2a20) : le réseau ne renvoie plus rien -> fin du son, sans plantage
                self._fini = True
                if self.erreur is None:
                    self.erreur = TimeoutError("voix : plus de son reçu")
                break
            if morceau is None:
                self._fini = True
            else:
                self._reste = morceau
        if self._arrete:
            return 0
        n = min(len(b), len(self._reste))
        b[:n] = self._reste[:n]
        self._reste = self._reste[n:]
        return n


def jouer(texte, voix, vitesse, freq, choisir_sortie, sortie_niveau, interruption=None, hauteur="+0Hz"):
    """Dit « texte » en le jouant pendant qu'il arrive. Renvoie True si la lecture a été coupée (interruption()).
    choisir_sortie() : l'index du haut-parleur choisi (ou None) ; sortie_niveau(niveau, bloc) : pour le réacteur.
    Lève une exception si rien n'a pu être joué (l'appelant reprend alors l'ancienne méthode).
    16/12/2026 (audit 2.13) : quelle que soit la sortie (interruption, fin, erreur), la réception et le décodage
    s'arrêtent aussi ; derniere["incomplete"] dit si la phrase a été coupée par le réseau ou par la limite."""
    import av
    import edge_tts
    import sounddevice as sd

    derniere.update(incomplete=False, cause="")
    flux = _FluxMP3()
    arret = threading.Event()

    recu = {"octets": 0}

    def recevoir():
        async def boucle():
            async for morceau in edge_tts.Communicate(texte, voix, rate=vitesse, pitch=hauteur).stream():
                if arret.is_set():
                    break
                if morceau["type"] == "audio":
                    recu["octets"] += len(morceau["data"])
                    flux.ajouter(morceau["data"])
        # 02/12/2026 (PC d'essai (Celeron)) : certaines voix (Denise, Eloise...) ne renvoient parfois AUCUN son (environ 4 fois
        # sur 10, au hasard) ; un nouvel essai réussit presque toujours. Jamais une fois le son commencé.
        for essai in range(ESSAIS):
            if arret.is_set():
                flux.finir()
                return
            try:
                asyncio.run(boucle())
                flux.finir()
                return
            except Exception as erreur:
                if recu["octets"] or essai == ESSAIS - 1:
                    flux.finir(erreur)
                    return

    blocs, verrou = collections.deque(), threading.Lock()
    etat = {"decode": 0, "fini": False, "erreur": None, "limite": False}
    limite_son = int(MAX_SON_S * freq)

    def decoder():
        try:
            reech = av.AudioResampler(format="s16", layout="mono", rate=freq)
            with av.open(flux, format="mp3", mode="r") as conteneur:
                for trame in conteneur.decode(audio=0):
                    if arret.is_set():
                        break
                    for sortie in reech.resample(trame):
                        ech = sortie.to_ndarray().flatten().astype(np.int16)
                        with verrou:
                            blocs.append(ech)
                            etat["decode"] += len(ech)
                    if etat["decode"] >= limite_son:
                        etat["limite"] = True
                        arret.set()
                        flux.arreter()
                        break
            if flux.erreur is not None and not etat["decode"]:
                etat["erreur"] = flux.erreur
        except Exception as erreur:
            # rien reçu d'Internet : la vraie cause est celle du service, pas « données invalides » du décodeur
            etat["erreur"] = flux.erreur if (flux.erreur is not None and not etat["decode"]) else erreur
        finally:
            etat["fini"] = True

    threading.Thread(target=recevoir, daemon=True, name="voix-recevoir").start()
    threading.Thread(target=decoder, daemon=True, name="voix-decoder").start()
    try:
        limite = time.time() + ATTENTE_MAX_S
        while etat["decode"] < DEBUT_S * freq and not etat["fini"]:
            if time.time() > limite:
                raise TimeoutError("voix en ligne trop lente")
            if interruption is not None and interruption():
                return True
            time.sleep(0.01)
        if not etat["decode"]:
            raise etat["erreur"] or RuntimeError("aucun son reçu")

        lecture = {"pos": 0, "termine": threading.Event()}
        tampon = {"courant": np.zeros(0, np.int16)}

        def rappel(sortie, nb, _temps, _statut):
            rempli = 0
            while rempli < nb:
                if not len(tampon["courant"]):
                    with verrou:
                        if blocs:
                            tampon["courant"] = blocs.popleft()
                    if not len(tampon["courant"]):
                        break
                n = min(nb - rempli, len(tampon["courant"]))
                sortie[rempli:rempli + n, 0] = tampon["courant"][:n]
                tampon["courant"] = tampon["courant"][n:]
                rempli += n
            if rempli < nb:
                sortie[rempli:, 0] = 0
                if etat["fini"] and not blocs and not len(tampon["courant"]):
                    lecture["pos"] += rempli
                    raise sd.CallbackStop()
            lecture["pos"] += rempli
            sortie_niveau(float(np.abs(sortie[:, 0]).max()) / 32768.0 if nb else 0.0, sortie[:, 0])

        peripherique = None
        try:
            peripherique = choisir_sortie()
        except Exception:
            peripherique = None
        try:
            lecteur = sd.OutputStream(samplerate=freq, channels=1, dtype="int16", device=peripherique,
                                      callback=rappel, finished_callback=lecture["termine"].set)
        except Exception:
            lecteur = sd.OutputStream(samplerate=freq, channels=1, dtype="int16",
                                      callback=rappel, finished_callback=lecture["termine"].set)
        with lecteur:
            progression = 0
            dernier_son = time.monotonic()
            while not lecture["termine"].wait(0.03):
                if lecture["pos"] != progression:
                    progression, dernier_son = lecture["pos"], time.monotonic()
                elif time.monotonic() - dernier_son >= DELAI_SORTIE_FIGEE:
                    derniere.update(incomplete=True, cause="sortie audio sans progression")
                    print("Voix en direct :", derniere["cause"])
                    lecteur.abort()
                    return False
                if interruption is not None and interruption():
                    lecteur.abort()
                    return True
        if etat["limite"]:
            derniere.update(incomplete=True, cause=f"limite de {MAX_SON_S} s de son atteinte")
        elif flux.erreur is not None:
            derniere.update(incomplete=True, cause=f"son coupé ({type(flux.erreur).__name__} : {flux.erreur})")
        if derniere["incomplete"]:
            print("Voix en direct : phrase incomplète,", derniere["cause"])
        return False
    finally:
        arret.set()            # réception et décodage s'arrêtent aussi (interruption, fin ou erreur)
        flux.arreter()
