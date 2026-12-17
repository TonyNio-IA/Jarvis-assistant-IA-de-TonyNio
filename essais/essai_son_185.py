# -*- coding: utf-8 -*-
"""1.85 : choisir son micro et son haut-parleur par leur nom.
Partie 1 : la logique (liste sans doublons, appareil absent, volume de CE haut-parleur, niveau du micro, lecture sur la
sortie choisie avec repli sur Windows). Partie 2 : la page « Voix et son » des Réglages (cachée en Essentiel, visible en
Avancé, test du micro et des sorties). Rien n'est joué ni enregistré pour de vrai ; les vrais réglages ne sont pas touchés."""
import os, sys, tempfile, threading, time, traceback
sys.stdout.reconfigure(encoding="utf-8")
DOSSIER = tempfile.mkdtemp(prefix="essai_son_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(DOSSIER, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import jarvis_audio_choix as A
A._fichier = lambda: os.path.join(DOSSIER, "audio_choix.json")
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if not cond else "", flush=True)


def appareil(i, hote, nom, entrees=0, sorties=0):
    return {"index": i, "hostapi": hote, "name": nom, "max_input_channels": entrees, "max_output_channels": sorties}


# ---------------- partie 1 : la logique ----------------
A._source_appareils = lambda: [
    appareil(0, 0, "Mappeur de sons Microsoft - Input", 2), appareil(1, 0, "Microphone (2- KLIM Voice)", 1),
    appareil(2, 0, "Mappeur de sons Microsoft - Output", 0, 2), appareil(3, 0, "2 - U28E570 (AMD High Definitio", 0, 2),
    appareil(4, 0, "Casque (Bluetooth Jabra Evolve2 65 A", 0, 2), appareil(5, 0, "Casque (Bluetooth Jabra Evolve2 65 A", 1),
    appareil(6, 1, "Pilote de capture audio principal", 2), appareil(7, 1, "Microphone (2- KLIM Voice)", 1),
    appareil(8, 1, "Périphérique audio principal", 0, 2), appareil(9, 1, "2 - U28E570 (AMD High Definition Audio Device)", 0, 2),
    appareil(10, 1, "Casque (Bluetooth Jabra Evolve2 65 AAA)", 0, 2), appareil(11, 1, "Casque (Bluetooth Jabra Evolve2 65 AAA)", 1)]
A._hostapis = lambda: None
micros = A.lister_micros()
parleurs = A.lister_haut_parleurs()
verifier("micros : sans doublon, sans pilote renvoi", micros == ["Microphone (2- KLIM Voice)", "Casque (Bluetooth Jabra Evolve2 65 AAA)"], micros)
verifier("haut-parleurs : nom complet, sans doublon", parleurs == ["2 - U28E570 (AMD High Definition Audio Device)", "Casque (Bluetooth Jabra Evolve2 65 AAA)"], parleurs)
verifier("rien de choisi : Windows décide (micro)", A.index_micro() is None)
verifier("rien de choisi : Windows décide (voix et bips)", A.index_voix() is None and A.index_sons() is None)
A.regler("micro", "Microphone (2- KLIM Voice)")
verifier("micro choisi : son numéro", A.index_micro() == 1, A.index_micro())
A.regler("voix", "2 - U28E570 (AMD High Definition Audio Device)")
verifier("haut-parleur choisi (nom complet, liste coupée à 31 signes) : son numéro", A.index_voix() == 3, A.index_voix())
verifier("bips : même sortie que la voix par défaut", A.index_sons() == 3)
A.regler("sons", "Casque (Bluetooth Jabra Evolve2 65 AAA)")
verifier("bips : un autre haut-parleur", A.index_sons() == 4, A.index_sons())
A.regler("sons", A.WINDOWS)
verifier("bips : « celui de Windows »", A.index_sons() is None and A.texte_etat("sons") == "celui de Windows")
A.regler("sons", A.MEME)
verifier("le choix est gardé dans un fichier (relu)", A.lire().get("voix", "").startswith("2 - U28E570"))
A.regler("micro", "Micro disparu (USB)")
verifier("micro débranché : Windows décide", A.index_micro() is None and not A.disponible("micro"))
verifier("micro débranché : la page le dit", "non branché" in A.texte_etat("micro") and "Windows" in A.texte_etat("micro"), A.texte_etat("micro"))
A.regler("micro", "")
verifier("« celui de Windows » remis", A.texte_etat("micro") == "celui de Windows")
# fichier abîmé : on repart de zéro, sans erreur
open(A._fichier(), "w").write("{pas du json")
verifier("fichier abîmé : pas d'erreur, Windows décide", A.choix("voix") == "" and A.index_voix() is None)

# le niveau du micro
verifier("niveau : silence = 0", A.niveau_micro(lecteur=lambda d: np.zeros(8000, dtype="int16")) == 0)
fort = (np.sin(np.arange(16000) / 5) * 12000).astype("int16")
verifier("niveau : voix = bon niveau", 40 <= A.niveau_micro(lecteur=lambda d: fort) <= 100, A.niveau_micro(lecteur=lambda d: fort))
verifier("niveau : micro muet = None", A.niveau_micro(lecteur=lambda d: np.array([], dtype="int16")) is None)
verifier("niveau : erreur du micro = None", A.niveau_micro(lecteur=lambda d: 1 / 0) is None)


# le volume de CE haut-parleur
class Volume:
    def __init__(self, v):
        self.v, self.mis = v, []
    def GetMasterVolumeLevelScalar(self):
        return self.v
    def SetMasterVolumeLevelScalar(self, x, ctx):
        self.v = x
        self.mis.append(x)


class Peripherique:
    def __init__(self, nom, v):
        self.FriendlyName, self.EndpointVolume = nom, Volume(v)


tv, casque = Peripherique("2 - U28E570 (AMD High Definition Audio Device)", 0.30), Peripherique("Casque (Bluetooth Jabra Evolve2 65 AAA)", 0.80)
A._source_volumes = lambda: [tv, casque]
A.regler("voix", "Casque (Bluetooth Jabra Evolve2 65 AAA)")
verifier("volume : celui du casque, pas du téléviseur", A.volume_actuel() == 80, A.volume_actuel())
verifier("volume : réglé sur le casque seulement", A.regler_volume(55) == 55 and casque.EndpointVolume.mis == [0.55] and not tv.EndpointVolume.mis)
A.regler("voix", "2 - U28E570 (AMD High Definition Audio Device)")
verifier("volume : le curseur suit le haut-parleur choisi", A.volume_actuel() == 30, A.volume_actuel())
verifier("volume : borné entre 0 et 100", A.regler_volume(250) == 100 and tv.EndpointVolume.v == 1.0 and A.regler_volume(-4) == 0)
import jarvis_commandes
verifier("les commandes de volume parlent au haut-parleur choisi", jarvis_commandes._volume() is tv.EndpointVolume)
A.regler("voix", "")

# lire sur la sortie choisie, avec repli sur Windows
import jarvis_voix
appels = []


def faux_play(donnees, freq, **options):
    appels.append(options.get("device", "defaut"))
    if options.get("device") == 99:
        raise RuntimeError("appareil refusé")
jarvis_voix.sd = type("SD", (), {"play": staticmethod(faux_play), "PortAudioError": Exception, "stop": staticmethod(lambda: None),
                                 "wait": staticmethod(lambda: None)})
son = np.zeros(100, dtype=np.float32)
A.index_voix = lambda: 3
A.index_sons = lambda: 4
jarvis_voix._jouer_sd(son, 22050, "voix")
jarvis_voix._jouer_sd(son, 22050, "sons")
verifier("la voix part sur le haut-parleur choisi", appels[0] == 3, appels)
verifier("les bips partent sur leur sortie", appels[1] == 4, appels)
del appels[:]
A.index_voix = lambda: 99
jarvis_voix._jouer_sd(son, 22050, "voix")
verifier("sortie qui refuse : Windows prend le relais", appels == [99, "defaut"], appels)
del appels[:]
A.index_voix = lambda: None
jarvis_voix._jouer_sd(son, 22050, "voix")
verifier("rien de choisi : comme avant", appels == ["defaut"], appels)

# le micro s'ouvre sur l'appareil choisi
import jarvis_claude as jc
A.index_micro = lambda: 1
ouverts = []


class FauxFlux:
    def __init__(self, **options):
        ouverts.append(options.get("device", "defaut"))
        if options.get("device") == 77:
            raise RuntimeError("micro refusé")
jc.sd = type("SD", (), {"RawInputStream": FauxFlux})
jc._ouvrir_micro()
verifier("le micro s'ouvre sur l'appareil choisi", ouverts[-1] == 1, ouverts)
A.index_micro = lambda: None
jc._ouvrir_micro()
verifier("micro non choisi : celui de Windows", ouverts[-1] is None, ouverts)
verifier("un changement de micro dans les Réglages est vu par Jarvis", "jarvis_audio_choix" in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_claude.py"), encoding="utf-8").read())

# ---------------- partie 2 : les Réglages ----------------
import importlib
importlib.reload(A)
A._fichier = lambda: os.path.join(DOSSIER, "audio_choix2.json")
A._source_appareils = lambda: [appareil(1, 0, "Microphone (Essai)", 1), appareil(2, 0, "Haut-parleurs (Essai)", 0, 2),
                               appareil(3, 0, "Casque de l'essai avec un nom vraiment très long (USB)", 0, 2)]
A._hostapis = lambda: None
A.niveau_micro = lambda duree=1.0, lecteur=None: 42
A.tester_sortie = lambda cle="voix", jouer=None: "Tu as dû entendre un petit son."
sys.modules["jarvis_audio_choix"] = A
import jarvis_assistants as ja
ja.FICHIER = os.path.join(DOSSIER, "assistants.json")
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(DOSSIER, "reglages.json")
import tkinter
_init = tkinter.Tk.__init__
ERREURS, res = [], {}


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
    self.report_callback_exception = lambda typ, val, tb: ERREURS.append("".join(traceback.format_exception(typ, val, tb))[-600:])
tkinter.Tk.__init__ = init
ui._fenetre["page"] = None
ui.ouvrir()
for _ in range(80):
    time.sleep(0.1)
    if "racine" in res and ui._fenetre.get("ouverte"):
        break
time.sleep(2.0)
# 17/12/2026 : sous charge (8 essais à la fois) la fenêtre peut mettre plus de 10 s à tourner : on attend qu'elle
# tourne vraiment (une planification dans sa boucle réussit) avant de s'en servir. Les vérifications ne changent pas.
for _ in range(900):
    try:
        if "racine" in res and ui._fenetre.get("ouverte"):
            res["racine"].after(0, lambda: None)
            break
    except RuntimeError:
        pass
    time.sleep(0.1)
r = res.get("racine")


def tous(w=None):
    sortie = []

    def parcourir(x):
        for c in x.winfo_children():
            sortie.append(c)
            parcourir(c)
    parcourir(w or r)
    return sortie


def textes():
    return [str(w.cget("text")) for w in tous() if isinstance(w, tkinter.Label)]


def entree_menu(nom):
    for w in tous():
        if isinstance(w, tkinter.Canvas) and str(w.cget("takefocus")) == "1":
            for c in w.winfo_children():
                if isinstance(c, tkinter.Label) and str(c.cget("text")).replace("\n", " ") == nom:
                    return c
    return None


def cliquer(w):
    w.event_generate("<Button-1>", x=3, y=3)
    r.update()
    time.sleep(0.3)
    r.update()


def essai():
    try:
        r.update()
        cliquer(entree_menu("Voix et son"))
        verifier("Voix et son s'ouvre sans erreur", not ERREURS, ERREURS[:1])
        verifier("Essentiel : le choix des appareils est caché", not any(t.startswith("Haut-parleur de la voix") for t in textes()))
        mode = next(w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith("Mode : "))
        cliquer(mode)
        cliquer(entree_menu("Voix et son"))
        verifier("Avancé : le choix du micro apparaît", any(t == "Micro" for t in textes()), [t for t in textes()][:40])
        verifier("Avancé : le haut-parleur de la voix", any(t.startswith("Haut-parleur de la voix") for t in textes()))
        verifier("Avancé : les bips et alertes", any(t.startswith("Bips et alertes") for t in textes()))
        verifier("Avancé : le volume de ce haut-parleur", any(t.startswith("Volume de ce haut-parleur") for t in textes()))
        verifier("Avancé : aucun nom ne déborde (noms longs raccourcis)", not any(len(t) > 60 and "(USB)" in t and t.startswith("Casque") for t in textes()))
        verifier("Avancé : sans erreur", not ERREURS, ERREURS[:1])
        # le bouton Tester du micro : mesure et affiche le niveau
        boutons = [w for w in tous() if str(w.winfo_class()) in ("Label", "Button", "Canvas") and "text" in w.keys() and str(w.cget("text")) == "Tester"]
        verifier("trois boutons Tester (micro, voix, bips)", len(boutons) == 3, len(boutons))
        if boutons:
            cliquer(boutons[0])
            time.sleep(0.8)
            r.update()
            verifier("test du micro : le niveau s'affiche", any(t.startswith("Niveau du micro : 42") for t in textes()), [t for t in textes() if "icro" in t])
            A._source_crete = lambda cle: (lambda: 0.5)
            cliquer(boutons[1])
            time.sleep(0.6)
            r.update()
            verifier("test du haut-parleur : la phrase et la barre de niveau s'affichent", any(t.startswith("Tu as dû entendre") and "Niveau du son sorti : 50 %" in t for t in textes()), [t for t in textes() if "Tu as" in t])
        verifier("tout est sans erreur à la fin", not ERREURS, ERREURS[:1])
    except Exception:
        RATES.append("plantage de l'essai")
        traceback.print_exc()
    finally:
        fait.set()


fait = threading.Event()
r.after(0, essai)
fait.wait(300)
try:
    r.after(0, r.destroy)
    time.sleep(0.5)
except Exception:
    pass
print(f"\n{len(BONS)} bons, {len(RATES)} ratés", RATES)
sys.exit(1 if RATES else 0)
