# -*- coding: utf-8 -*-
"""2.23 (n° 11) : entendre « Jarvis » pendant que Jarvis parle dans des haut-parleurs.

Le micro reprend la voix de Jarvis, mélangée à celle de la personne. Jusqu'ici, on retirait du son du micro une copie
simple de ce que Jarvis dit, à un seul moment. Dans une pièce, le son rebondit : il en restait beaucoup. Ici, un filtre
apprend en continu comment la pièce déforme la voix de Jarvis (une réponse d'environ 0,2 seconde), puis la retire.

Garde-fous : le filtre ne sert qu'à DÉTECTER « Jarvis » ou « stop » (jamais au son de la demande) ; s'il ne fait pas
mieux que l'ancienne méthode sur un morceau, c'est l'ancienne qui est gardée ; au casque, rien ne change ; aucune
erreur ne remonte. Tout reste en mémoire, rien n'est enregistré.
"""
import numpy as np

N = 1600                 # 0,1 s à 16 000 Hz : la taille d'un bloc du micro
PARTIES = 2              # réponse de la pièce apprise : 0,2 s
AVANCE = 160             # le filtre peut regarder 10 ms plus tôt (le décalage trouvé n'est jamais parfait)


def ameliorer(Base):
    class Echo(Base):
        """La même interface que ReferenceParole : ajouter(bloc joué), filtrer(son du micro)."""

        def __init__(self):
            super().__init__()
            self._w = np.zeros((PARTIES, N + 1), complex)
            self._p = None
            self._morceau()

        def _morceau(self):
            """Une nouvelle phrase commence : le décalage est à retrouver, ce qui est appris de la pièce est gardé."""
            self._joue, self._debut = np.zeros(0), 0        # ce que Jarvis a joué (24 000 Hz) et le rang de son premier point
            self._place = None                               # où en est le micro dans ce qui a été joué (16 000 Hz)
            self._essai = None
            self._x = np.zeros((PARTIES, N + 1), complex)

        def ajouter(self, bloc):
            if len(bloc):
                if not self.blocs:
                    self._morceau()
                self._joue = np.concatenate((self._joue, np.asarray(bloc, float)))
                trop = len(self._joue) - 96000
                if trop > 24000:
                    self._joue, self._debut = self._joue[trop:], self._debut + trop
            super().ajouter(bloc)

        def _reference(self, place, longueur):
            rangs = (place + np.arange(longueur)) * 1.5 - self._debut
            return np.interp(rangs, np.arange(len(self._joue)), self._joue, left=0.0, right=0.0)

        def _chercher(self, x):
            """Le décalage entre ce qui est joué et ce que le micro entend, confirmé par deux blocs de suite."""
            fin = int((self._debut + len(self._joue)) / 1.5)
            debut = max(int(self._debut / 1.5), fin - 16000)
            if fin - debut < N + 200:
                return
            r = self._reference(debut, fin - debut)
            taille = 1 << (len(r) + N).bit_length()
            R, X = np.fft.rfft(r, taille), np.fft.rfft(x, taille)
            corr = np.fft.irfft(R * X.conj(), taille)[:len(r) - N + 1]
            cumul = np.r_[0.0, np.cumsum(r * r)]
            scores = np.abs(corr) / np.sqrt(np.maximum(cumul[N:] - cumul[:-N], 1e4 * N / 100) * max(x @ x, 1.0))
            i = int(scores.argmax())
            if scores[i] < 0.30:
                self._essai = None
                return
            place = debut + i
            if self._essai is not None and abs(place - self._essai - N) <= 16:
                self._place = place
            self._essai = place

        def filtrer(self, data):
            ancien = super().filtrer(data)
            try:
                return self._filtrer(data, ancien)
            except Exception:
                self._morceau()
                return ancien

        def _filtrer(self, data, ancien):
            x = np.frombuffer(data, np.int16).astype(float)
            if len(x) != N or not self.blocs or not len(self._joue):
                self._place = None
                return ancien
            if self._place is None:
                self._chercher(x)
                if self._place is None:
                    return ancien
            place, self._place = self._place, self._place + N
            r = self._reference(place + AVANCE - N, 2 * N)
            if r[N:] @ r[N:] < 100 * N:                      # Jarvis se tait à cet instant : rien à retirer
                self._x = np.roll(self._x, 1, 0)
                self._x[0] = np.fft.rfft(r)
                return ancien
            self._x = np.roll(self._x, 1, 0)
            self._x[0] = np.fft.rfft(r)
            y = np.fft.irfft((self._w * self._x).sum(0))[N:]
            e = x - y
            force = (np.abs(self._x) ** 2).sum(0)
            self._p = force if self._p is None else 0.8 * self._p + 0.2 * force
            ex, ee = x @ x, e @ e
            if ee > 4 * ex:                                  # le filtre s'est trompé de pièce : il réapprend
                self._w[:] = 0
                e, ee = x, ex
            # quand quelqu'un parle par-dessus, on apprend moins vite : le filtre ne doit pas apprendre SA voix
            pas = 0.35 if ee < 0.5 * ex or not self._w.any() else 0.2
            for passage in (0, 1):                           # un second passage sur le même morceau : il apprend la pièce plus vite
                reste = e if not passage else x - np.fft.irfft((self._w * self._x).sum(0))[N:]
                g = np.fft.irfft(np.conj(self._x) * np.fft.rfft(np.r_[np.zeros(N), reste]) / (self._p + 1e4), axis=1)
                g[:, N:] = 0
                self._w += pas * np.fft.rfft(g, axis=1)
            a = np.frombuffer(ancien, np.int16).astype(float)
            if ee >= a @ a:
                return ancien
            return np.clip(e, -32768, 32767).astype(np.int16).tobytes()
    return Echo
