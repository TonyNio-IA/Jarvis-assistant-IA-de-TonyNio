# -*- coding: utf-8 -*-
"""2.24 (B15) : début et fin de phrase, « Jarvis » pendant une longue réponse. Horloge, micro et reconnaissances simulés.
Les fonctions sont extraites du source : Jarvis n'est ni importé ni lancé. Aucun micro, son, réseau, programme ni fichier vocal.
    essai_micro_b15_224.py [dossier du code]      (sur l'ancien code, des ratés sont attendus : ils montrent les défauts)"""
import ast, collections, json, os, queue, re, subprocess, sys, threading, types
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bons, rates = [], []


def ok(quoi, test):
    try:
        vrai, detail = test()
    except Exception as e:
        vrai, detail = False, f"{type(e).__name__} : {e}"
    (bons if vrai else rates).append(quoi)
    print("  ok   " if vrai else "  NON  ", quoi, "" if vrai else f"| {detail}")


def source(module):
    return ast.parse(open(os.path.join(RACINE, module + ".py"), encoding="utf-8-sig").read())


def noms(n):
    if isinstance(n, ast.Assign):
        return [c.id for c in n.targets if isinstance(c, ast.Name)]
    return [n.name] if isinstance(n, (ast.FunctionDef, ast.ClassDef)) else []


ARBRES = {m: source(m) for m in ("jarvis_claude", "jarvis_voix", "jarvis_tts", "jarvis_nom_appel")}


def extraire(module, voulus, espace):
    """Les définitions demandées ; celles que l'ancien code n'a pas sont simplement absentes."""
    corps = [n for n in ARBRES[module].body if set(noms(n)) & set(voulus.split())]
    exec(compile(ast.Module(corps, type_ignores=[]), module, "exec"), espace)
    return espace


VOIX = np.full(1600, 3000, dtype=np.int16).tobytes()
SILENCE = bytes(3200)


class Muet:
    def __getattr__(self, nom):
        return lambda *a, **k: None


# ---------------------------------------------------------------- 1. la fin de la phrase
class Horloge:
    t = 0.0
    time = monotonic = staticmethod(lambda: Horloge.t)


class Micro:
    """Le son arrive à son heure, que Jarvis soit prêt ou non : « arrivees » donne l'instant de chaque bloc."""
    def __init__(self, blocs, arrivees):
        self.blocs, self.arrivees, self.lus = blocs, arrivees, 0

    def qsize(self):
        return sum(1 for a in self.arrivees if a <= Horloge.t + 1e-9) - self.lus

    def get(self, timeout=0.2):
        if self.lus >= len(self.blocs) or self.arrivees[self.lus] > Horloge.t + timeout:
            Horloge.t += timeout
            raise queue.Empty
        Horloge.t = max(Horloge.t, self.arrivees[self.lus])
        self.lus += 1
        return self.blocs[self.lus - 1]


class Vosk:
    def __init__(self, textes, fige):
        self.textes, self.fige, self.i = textes, fige, 0

    def AcceptWaveform(self, data):
        self.i += 1
        Horloge.t += self.fige.get(self.i, 0.0)              # le PC se fige pendant ce bloc
        return False

    def _texte(self):
        return self.textes[min(self.i, len(self.textes)) - 1]

    PartialResult = lambda self: json.dumps({"partial": self._texte()})
    FinalResult = lambda self: json.dumps({"text": self._texte()})


class FinDeParole:
    """La détection de voix, réduite à : ce bloc contient-il du son ?"""
    derniere = None

    def bloc(self, data, instant):
        if max(np.frombuffer(data, np.int16)) > 300 or self.derniere is None:
            self.derniere = instant

    def repere(self, changement):
        return None if self.derniere is None or changement is None else max(self.derniere, changement)


def ecouter(blocs, textes, fige=None, trou=None, delai=8):
    """Renvoie (texte entendu, instant de la fin). « trou » : (numéro du bloc, secondes sans aucun son livré)."""
    conv = types.SimpleNamespace(silence_fin=lambda s: s, FinDeParole=FinDeParole)
    e = {"time": Horloge, "json": json, "queue": queue, "re": re, "np": np, "jarvis_conversation": conv, "sous_titre": lambda *a, **k: None,
         "jarvis_voix": Muet(), "jarvis_locuteur": Muet(), "jarvis_reparation": Muet(), "sans_whisper": lambda t: True, "derniers_textes": [],
         "jarvis_nom_appel": types.SimpleNamespace(motif=lambda: "jarvis"), "sons_perdus": 0, "duree_whisper": 0.0,
         "_extrait_explicite": lambda o: None, "_extrait_suite": lambda: None, "_extrait_simple": lambda *a: None,
         "transcrire": lambda *a, **k: "", "combiner": lambda a, b, *c: a or b}
    extraire("jarvis_claude", "SAMPLE_RATE BLOC_AUDIO SILENCE_FIN SILENCE_FIN_LIAISON DUREE_MAX_DEMANDE _MOT_DE_LIAISON _nom_seul _decalage_bip ecouter_demande", e)
    arrivees = [0.1 * (i + 1) + (trou[1] if trou and i >= trou[0] else 0.0) for i in range(len(blocs))]
    e["audio_queue"], Horloge.t = Micro(blocs, arrivees), 0.0
    return e["ecouter_demande"](Vosk(textes, fige or {}), delai), round(Horloge.t, 2)


DEBUT, TOUT = "allume la lumière", "allume la lumière du salon et ferme les volets"
blocs = [VOIX] * 30 + [SILENCE] * 60
textes = [DEBUT] * 20 + [TOUT] * 70
ok("PC à l'heure : phrase entière, fin 1 s après le dernier mot", lambda: (lambda r: (r[0] == TOUT and 3.9 <= r[1] <= 4.3, r))(ecouter(blocs, textes)))
ok("PC figé 1,5 s au milieu : la suite, déjà dans la file, est entendue", lambda: (lambda r: (r[0] == TOUT, r))(ecouter(blocs, textes, {12: 1.5})))
ok("PC figé 3 s : pareil, sans attente ajoutée à la fin", lambda: (lambda r: (r[0] == TOUT and r[1] <= 4.6, r))(ecouter(blocs, textes, {12: 3.0})))
ok("micro sans livraison pendant 1,5 s au milieu : la phrase continue", lambda: (lambda r: (r[0] == TOUT, r))(ecouter(blocs, textes, trou=(12, 1.5))))
ok("micro qui ne livre plus rien : l'écoute se termine quand même (2,5 s au plus)", lambda: (lambda r: (r[0] == DEBUT and r[1] <= 1.0 + 2.5, r))(ecouter([VOIX] * 10, [DEBUT] * 10)))
ok("personne ne parle : fin au délai prévu", lambda: (lambda r: (r[0] == "" and 3.0 <= r[1] <= 3.4, r))(ecouter([SILENCE] * 80, [""] * 80, delai=3)))
ok("jamais plus de 20 s, même avec du retard", lambda: (lambda r: (r[1] <= 21.6, r))(ecouter([VOIX] * 400, [f"mot{i}" for i in range(400)], {50: 1.5})))


# ---------------------------------------------------------------- 2. « Jarvis » pendant une réponse
class Reco:
    """Rend « texte » dès que le bloc attendu arrive."""
    def __init__(self, texte, bloc=None):
        self.texte, self.bloc, self.la, self.remises = texte, bloc, False, 0

    def AcceptWaveform(self, data):
        self.la = self.bloc is None or data == self.bloc
        return False

    PartialResult = lambda self: json.dumps({"partial": self.texte if self.la else ""})
    Result = lambda self: json.dumps({"text": ""})

    def Reset(self):
        self.remises += 1


def monde(texte="jarvis", bloc=None, autre=None):
    # On simule seulement le choix de l'utilisateur. La ponctuation et les accents doivent
    # passer par le même traitement que la voix de Jarvis quand il prononce son autre nom.
    import unicodedata
    adapter = extraire("jarvis_nom_appel", "normaliser adapter",
                       dict(re=re, unicodedata=unicodedata, formes=lambda: [autre] if autre else []))["adapter"]
    voix = types.SimpleNamespace(_reference=types.SimpleNamespace(filtrer=lambda d: d), morceau_en_cours="Voici la réponse.", numero_morceau=1,
                                 debut_morceau=0.0, niveau=0.0)
    Horloge.t = 1000.0
    horloge = types.SimpleNamespace(time=Horloge.time, monotonic=Horloge.time, perf_counter=Horloge.time, sleep=lambda s: setattr(Horloge, "t", Horloge.t + s))
    e = {"time": horloge, "json": json, "queue": queue, "re": re, "np": np, "collections": collections, "threading": threading, "jarvis_voix": voix,
         "jarvis_conversation": types.SimpleNamespace(actif=lambda: False, coupe_par_voix=False), "jarvis_nom_appel": types.SimpleNamespace(adapter=adapter),
         "demandes_ecrites": queue.Queue(), "audio_queue": queue.Queue(), "_en_attente": collections.deque(), "rec_stop": Reco(""),
         "rec_coupure": Reco(texte, bloc), "micro_coupe": False, "derniere_reponse": "", "_demande_ecrite": False, "print": lambda *a, **k: None}
    extraire("jarvis_claude", """coupe_par_jarvis _jarvis_dans_texte _MOT_STOP_LIBRE _stop_libre ECHO_NOM_S _suivi_morceau _avec_autre_nom _nom_dit_par_jarvis
        INTERRUPTION_RETARD_MAX INTERRUPTION_BLOCS_PAR_APPEL _interruption_corps SEUIL_SILENCE_BLOC INTERRUPTION_SILENCES_GARDES INTERRUPTION_PAROLE_MAX _apres_son
        _stats_interruption _bloc_silencieux _remplir_attente interruption _suite_du_nom _ecoute_ensuite _garder_suite_du_nom _remettre_suite _reprendre_apres_nom
        preparer_ecoute vider_audio _parole_en_attente MOTS_STOP _premiere_voix""", e)
    return e


def bloc(n):
    return np.full(1600, 1000 + n, dtype=np.int16).tobytes()


def contenu(e):
    return [np.frombuffer(b, np.int16)[0] - 1000 for b in e["audio_queue"].queue]


def nom_puis_demande(ecoute=True, micro_coupe=False):
    e = monde(bloc=bloc(1))
    e["micro_coupe"] = micro_coupe
    for i in (1, 2, 3):                                      # 1 : « Jarvis » ; 2 et 3 : « mets la »
        e["audio_queue"].put(bloc(i))
    coupe = e["interruption"]()
    e["audio_queue"].put(bloc(4))                            # « musique », arrivé après la coupure
    if "_ecoute_ensuite" in e:
        e["_ecoute_ensuite"][0] = ecoute
    e["preparer_ecoute"](Reco(""))
    return coupe, contenu(e)


ok("« Jarvis, mets la musique » pendant une réponse : la suite est gardée, dans l'ordre", lambda: (lambda r: (r == (True, [2, 3, 4]), r))(nom_puis_demande()))
ok("personne n'écoute ensuite : le son est oublié, comme avant", lambda: (lambda r: (r == (True, []), r))(nom_puis_demande(ecoute=False)))
ok("micro coupé dans Jarvis : le son est oublié", lambda: (lambda r: (r == (True, []), r))(nom_puis_demande(micro_coupe=True)))


def retard():
    e = monde(bloc=bloc(1))
    for i in range(1, 16):
        e["audio_queue"].put(bloc(i))
    e["interruption"]()
    e["_ecoute_ensuite"][0] = True
    e["preparer_ecoute"](Reco(""))
    return contenu(e) == list(range(2, 16)), contenu(e)


def une_seule_fois():
    e = monde(bloc=bloc(1))
    e["audio_queue"].put(bloc(1)); e["audio_queue"].put(bloc(2))
    e["interruption"](); e["_ecoute_ensuite"][0] = True
    e["preparer_ecoute"](Reco("")); un = contenu(e)
    e["preparer_ecoute"](Reco("")); return (un, contenu(e)) == ([2], []), (un, contenu(e))


ok("PC en retard de 1,5 s : toute la suite du nom est gardée", retard)
ok("gardé une seule fois : la préparation suivante oublie tout", une_seule_fois)


def nom_tardif():
    """Jarvis a dit son nom dans le morceau 1 ; la personne l'appelle 20 s après le début du morceau 2."""
    e = monde()
    v, e["_jarvis_dans_texte"] = e["jarvis_voix"], True
    v.morceau_en_cours, v.debut_morceau = "Dis simplement Jarvis.", Horloge.t
    echo = e["_nom_dit_par_jarvis"]()
    Horloge.t += 5; v.numero_morceau, v.morceau_en_cours, v.debut_morceau = 2, "La suite de la réponse.", Horloge.t
    Horloge.t += 20; e["audio_queue"].put(bloc(1))
    r = (echo, e["interruption"](), e["rec_coupure"].remises)
    return r == (True, True, 0), r


def echo_recent():
    e = monde()
    v, e["_jarvis_dans_texte"] = e["jarvis_voix"], True
    v.morceau_en_cours, v.debut_morceau = "Dis simplement Jarvis.", Horloge.t
    e["_nom_dit_par_jarvis"]()
    Horloge.t += 5; v.numero_morceau, v.morceau_en_cours, v.debut_morceau = 2, "La suite.", Horloge.t
    Horloge.t += 0.5; e["audio_queue"].put(bloc(1))
    return not e["interruption"](), "coupé par son écho"


def autre_nom(entendu, dit="Voici la réponse."):
    e = monde(entendu, autre="friday")
    e["jarvis_voix"].morceau_en_cours, e["jarvis_voix"].numero_morceau = dit, 7
    e["audio_queue"].put(bloc(1))
    return bool(e["interruption"]())


ok("le premier « Jarvis », longtemps après que Jarvis a dit son nom, le coupe", nom_tardif)
ok("l'écho qui traîne (0,5 s) ne le coupe toujours pas", echo_recent)
ok("l'autre nom d'appel coupe Jarvis", lambda: (autre_nom("friday"), "ignoré"))
ok("l'autre nom, dit par Jarvis lui-même, ne le coupe pas", lambda: (not autre_nom("friday", "Mon autre nom est Friday."), "coupé"))
ok("le nom avec une virgule ne coupe pas Jarvis", lambda: (not autre_nom("friday", "Friday, c'est un nom."), "coupé"))
ok("un nom seulement ressemblant laisse interrompre", lambda: (autre_nom("friday", "Tous les Fridays."), "ignoré"))
ok("une phrase ordinaire ne le coupe pas", lambda: (not autre_nom("bonjour paul"), "coupé"))


def reprise(coupe=True, micro_coupe=False, voix=False):
    e, vus = monde(), []
    e.update(coupe_par_jarvis=coupe, micro_coupe=micro_coupe, conversation=lambda d, r: vus.append(d))
    e["jarvis_conversation"].coupe_par_voix = voix
    e["_reprendre_apres_nom"](Reco(""))
    return vus


ok("point du jour ou rappel coupé par « Jarvis » : il écoute la demande", lambda: (reprise() == ["Jarvis"], reprise()))
ok("coupé par « stop », micro coupé, ou par la voix seule : il n'écoute pas", lambda: (not (reprise(False) or reprise(True, True) or reprise(True, False, True)), "écoute"))


# ---------------------------------------------------------------- 3. le son gardé au réveil, et le bip
def attente(blocs):
    e = monde()
    for b in blocs:
        e["audio_queue"].put(b)
    return e["_parole_en_attente"](), e["audio_queue"].qsize()


ok("au réveil : du silence en attente n'est pas de la parole", lambda: (attente([SILENCE] * 5) == (False, 5), attente([SILENCE] * 5)))
ok("au réveil : de la parole en attente est repérée, sans la retirer", lambda: (attente([SILENCE, VOIX]) == (True, 2), attente([SILENCE, VOIX])))


def bip():
    e = {"np": np, "jarvis_voix": types.SimpleNamespace(NOTES_BIP=[(880.0, 0.1)])}
    extraire("jarvis_claude", "SAMPLE_RATE _retirer_bip", e)
    t = np.arange(16000) / 16000
    son = np.zeros(32000, dtype=np.float32); son[16000:23200] = np.sin(2 * np.pi * 880 * t[:7200]) * .1
    avant = np.random.default_rng(1).normal(size=16000).astype("f") * .01; son[:16000] = avant
    propre = e["_retirer_bip"](son, debut=1.0)
    pareil = np.array_equal(e["_retirer_bip"](son[16000:]), e["_retirer_bip"](son[16000:], debut=0.0))
    return np.array_equal(propre[:16000], avant) and np.abs(propre[16000:23200]).max() < .02 and pareil, np.abs(propre[16000:23200]).max()


ok("le bip est retiré à sa place ; le son gardé avant lui est intact", bip)


# ---------------------------------------------------------------- 4. entre deux morceaux, et la voix de Windows
def speak(interruption, lent=0.6, panne=False):
    """Deux morceaux ; le second tarde « lent » secondes. Vraie attente, courte, sans aucun son."""
    import time as vrai
    joues, windows = [], []

    def son_pour(m, **k):
        if m == "deux":
            vrai.sleep(lent)
        if panne:
            raise RuntimeError("hors ligne simulé")
        return m

    def voix_windows(t, interruption=None):
        windows.append((t, interruption is not None))
        return bool(interruption and interruption())
    e = {"time": vrai, "queue": queue, "threading": threading, "av": object(), "sd": types.SimpleNamespace(PortAudioError=OSError), "OUVRE_AUTRE_VOIX": "{",
         "afficher": None, "_garde_affichage": 0, "mode_nuit": lambda: False, "sans_balises_voix": lambda t: t, "_cache": {}, "voix_enfant_active": lambda: False,
         "MOTEUR": "edge", "_morceaux_et_voix": lambda t: [("un", None), ("deux", None)], "_son_pour": son_pour, "_SON_POUR_ORIGINAL": None,
         "_voix_en_ligne": {"bloquee": 0.0}, "VOIX_EN_DIRECT": False, "_morceau": lambda t: None, "voix_windows": voix_windows, "DELAI_VOIX_S": 2,
         "MARGE_VOIX_S": 0, "_voix_en_ligne_en_panne": lambda: None, "print": lambda *a, **k: None,
         "_jouer_echantillons": lambda s, interruption=None: joues.append(s) or False}
    sys.modules["jarvis_telegram"] = types.SimpleNamespace(capturer=lambda *a: False)
    extraire("jarvis_voix", "speak", e)
    debut = vrai.monotonic()
    r = e["speak"]("un deux", interruption=interruption)
    return r, joues, windows, vrai.monotonic() - debut


ok("« Jarvis » dit pendant que la suite tarde : coupé tout de suite", lambda: (lambda r: (r[0] is True and r[1] == ["un"] and r[3] < .4, r))(speak(lambda: True)))
ok("personne ne parle : les deux morceaux sont dits", lambda: (lambda r: (r[0] is False and r[1] == ["un", "deux"], r))(speak(lambda: False)))
ok("sans écoute demandée : comme avant", lambda: (lambda r: (r[0] is False and r[1] == ["un", "deux"], r))(speak(None)))
ok("Internet coupé : la voix de Windows écoute aussi, et peut être coupée", lambda: (lambda r: (r[0] is True and r[2] == [("un deux", True)], r))(speak(lambda: True, panne=True)))


def tts(interruption, dure=3):
    class Programme:
        tue, tours = False, 0

        def __init__(self, *a, **k): Programme.dernier = self

        def wait(self, timeout=None):
            self.tours += 1
            if self.tours > dure:
                return 0
            raise subprocess.TimeoutExpired("fictif", timeout)

        poll = lambda self: 0 if self.tours > dure or self.tue else None

        def kill(self): self.tue = True
    appels = []
    faux = types.SimpleNamespace(Popen=Programme, run=lambda *a, **k: appels.append(1), TimeoutExpired=subprocess.TimeoutExpired)
    e = {"os": os, "subprocess": faux, "print": lambda *a, **k: None}
    extraire("jarvis_tts", "_SCRIPT _dire_en_ecoutant speak", e)
    r = e["speak"]("texte fictif", interruption=interruption) if interruption else e["speak"]("texte fictif")
    return r, getattr(getattr(Programme, "dernier", None), "tue", None), len(appels)


def casse():
    raise RuntimeError("écoute en panne simulée")


ok("voix de Windows coupée : le programme est arrêté", lambda: (tts(lambda: True) == (True, True, 0), tts(lambda: True)))
ok("voix de Windows jusqu'au bout : rien n'est arrêté", lambda: (tts(lambda: False) == (False, False, 0), tts(lambda: False)))
ok("écoute en panne : la voix ne continue pas seule", lambda: (tts(casse) == (False, True, 0), tts(casse)))
ok("sans écoute : l'ancien chemin", lambda: (tts(None)[2] == 1, tts(None)))

print(f"\n{len(bons)} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
