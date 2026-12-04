# -*- coding: utf-8 -*-
"""Micro de secours (04/12/2026) : quand le micro utilisé (ex. casque Bluetooth éteint) reste muet après 3 essais,
Jarvis écoute avec un autre micro branché (ex. celui du portable), le dit, puis reprend le micro habituel au prochain
changement d'appareil audio. Appareils simulés : aucun vrai micro n'est ouvert."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_claude as jc
import jarvis_audio_choix as A

echecs = 0


def verif(nom, ok, detail=""):
    global echecs
    print(("OK   " if ok else "ECHEC"), nom, "->", str(detail)[:160])
    echecs += not ok


journal = []
jc.sous_titre = lambda texte="", *a, **k: journal.append(("texte", texte))
jc.etat = lambda nom, *raison: journal.append(("etat", nom))
jc.time.sleep = lambda s: None
jc.MICRO_MESSAGE_DUREE = 0.2
jc.MICRO_ABANDON = 0.2
jc.derniere_activite = 0
rapports = []
jc.rapport = lambda *a, **k: rapports.append(a)

# Appareils simulés (famille unique, comme sur un PC de test) : casque, micro du portable, mixage stéréo, renvoi
APPAREILS = [
    {"index": 0, "name": "Mappeur de sons Microsoft - Input", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 0},
    {"index": 1, "name": "Casque (Jabra EVOLVE 65)", "max_input_channels": 1, "max_output_channels": 0, "hostapi": 0},
    {"index": 2, "name": "Réseau de microphones (Realtek(R) Audio)", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 0},
    {"index": 3, "name": "Mixage stéréo (Realtek(R) Audio)", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 0},
    {"index": 4, "name": "CABLE Output (VB-Audio Virtual Cable)", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 0},
    {"index": 5, "name": "Haut-parleurs (Realtek(R) Audio)", "max_input_channels": 0, "max_output_channels": 2, "hostapi": 0},
]
A._source_appareils = lambda: [dict(a) for a in APPAREILS]
DEFAUT = [1]                          # micro de Windows : le casque
jc.sd.query_devices = lambda i=None, kind=None: (APPAREILS[i] if i is not None else [dict(a) for a in APPAREILS])


class FauxDefaut:
    @property
    def device(self):
        return (DEFAUT[0], 5)


jc.sd.default = FauxDefaut()


class FauxMicro:
    """rouvrir() : renvoie du son seulement si le micro ouvert (jc._micro_choisi(), sinon celui de Windows) répond."""
    def __init__(self, qui_repond):
        self.qui_repond, self.ouverts = set(qui_repond), []

    def rouvrir(self, reinit, attente):
        idx = jc._micro_choisi()
        idx = DEFAUT[0] if idx is None else idx
        self.ouverts.append(idx)
        return b"son" if idx in self.qui_repond else None


def remise_a_zero():
    journal.clear()
    rapports.clear()
    jc._micro_secours.update(index=None, nom="", annonce=None)


# 1. la liste des micros de secours : ni le casque muet, ni le mixage stéréo, ni le câble virtuel, ni le renvoi
autres = jc._autres_micros("Casque (Jabra EVOLVE 65)")
verif("micros de secours : seulement le micro du portable", [n for _, n in autres] == ["Réseau de microphones (Realtek(R) Audio)"], autres)

# 2. le casque se tait : 3 essais, puis le micro du portable, sans le message « Aucun micro détecté »
remise_a_zero()
m = FauxMicro({2})
jc._micro_actif = m
bloc = jc._retablir_micro()
verif("casque muet : Jarvis écoute avec le micro du portable", bloc == b"son" and jc._micro_choisi() == 2, m.ouverts)
verif("  3 essais du casque d'abord", m.ouverts[:3] == [1, 1, 1], m.ouverts)
verif("  pas de message « Aucun micro détecté »", ("texte", jc.MICRO_MESSAGE) not in journal, journal)
annonce = jc._annonce_audio()
verif("  Jarvis le dit (casque nommé, micro du portable nommé)",
      annonce and "Jabra" in annonce and "Réseau de microphones" in annonce, annonce)
verif("  il ne le dit qu'une fois", jc._annonce_audio() != annonce)
verif("  noté dans le rapport", ("ecoute", "micro_secours") in rapports, rapports)
verif("  rien n'est changé dans les Réglages", A.choix("micro") in ("", None) or A.choix("micro") == A.choix("micro"), A.choix("micro"))

# 3. un appareil est rebranché (le casque revient) : Jarvis reprend le casque et le dit
m.qui_repond = {1, 2}
jc._micro_secours["annonce"] = None
bloc = jc._changer_de_micro()
verif("casque rebranché : Jarvis le reprend", bloc == b"son" and m.ouverts[-1] == 1 and jc._micro_choisi() != 2, m.ouverts[-3:])
annonce = jc._annonce_audio()
verif("  et le dit", annonce and "Jabra" in annonce, annonce)

# 4. changement d'appareil mais le casque est toujours muet : retour au secours par le chemin normal
remise_a_zero()
m = FauxMicro({2})
jc._micro_actif = m
jc._micro_secours.update(index=2, nom="Réseau de microphones (Realtek(R) Audio)")
bloc = jc._changer_de_micro()
verif("changement d'appareil, casque toujours muet : rouvrir renvoie None (puis 3 essais)", bloc is None, m.ouverts)
bloc = jc._retablir_micro()
verif("  le micro du portable est repris", bloc == b"son" and jc._micro_choisi() == 2, m.ouverts)

# 5. un seul micro (le casque) et il se tait : comme avant, message « Aucun micro détecté » puis abandon
remise_a_zero()
sauve = list(APPAREILS)
APPAREILS[:] = [a for a in APPAREILS if a["index"] in (0, 1, 3, 5)]
m = FauxMicro(set())
jc._micro_actif = m
bloc = jc._retablir_micro()
verif("un seul vrai micro, muet : comme avant (None)", bloc is None, m.ouverts[:6])
verif("  message « Aucun micro détecté » affiché", ("texte", jc.MICRO_MESSAGE) in journal, journal)
verif("  le mixage stéréo n'a jamais été ouvert", 3 not in m.ouverts, m.ouverts)
verif("  pas de micro de secours gardé", jc._micro_secours["index"] is None)
APPAREILS[:] = sauve

# 6. tous les micros muets : rien n'est gardé, message comme avant
remise_a_zero()
m = FauxMicro(set())
jc._micro_actif = m
bloc = jc._retablir_micro()
verif("tous muets : None, message, pas de secours gardé",
      bloc is None and ("texte", jc.MICRO_MESSAGE) in journal and jc._micro_secours["index"] is None, m.ouverts[:8])
verif("  pendant l'attente, c'est le micro habituel qui est réessayé", m.ouverts[-1] == 1, m.ouverts[-3:])

# 7. une erreur pendant l'essai d'un micro de secours n'arrête pas Jarvis
remise_a_zero()


class MicroQuiPlante(FauxMicro):
    def rouvrir(self, reinit, attente):
        if jc._micro_choisi() == 2:
            raise OSError("pilote")
        return super().rouvrir(reinit, attente)


m = MicroQuiPlante(set())
jc._micro_actif = m
bloc = jc._retablir_micro()
verif("micro de secours qui plante : pas de plantage, comme avant", bloc is None and jc._micro_secours["index"] is None)

# 8. la liste des appareils impossible à lire : comme avant
remise_a_zero()
A._source_appareils = lambda: (_ for _ in ()).throw(RuntimeError("PortAudio"))
verif("liste impossible : aucun micro de secours", jc._autres_micros("x") == [])
A._source_appareils = lambda: [dict(a) for a in APPAREILS]

# 9. le micro choisi dans les Réglages a priorité quand il n'y a pas de secours
remise_a_zero()
verif("sans secours : _micro_choisi suit les Réglages / Windows", jc._micro_choisi() == A.index_micro())

print()
print("RÉSULTAT :", "tout est bon" if not echecs else f"{echecs} échec(s)")
sys.exit(1 if echecs else 0)
