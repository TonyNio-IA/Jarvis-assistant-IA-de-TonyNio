# -*- coding: utf-8 -*-
"""2.17 (objectif 6) : UNE mesure de temps par phrase, même quand Parakeet puis Whisper ont travaillé (avant : deux,
donc le retour au mode normal après 3 phrases au lieu de 5) ; 3,49 s n'est plus arrondi à 3,5 avant la décision ;
repli sur Whisper quand Parakeet échoue ; Parakeet seul quand Whisper est absent. Moteurs et horloge simulés.
Constat et correctif proposés par Codex (contre-essai isolé), essai ajouté au flux."""
import contextlib, io, os, sys, tempfile, types
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

verifier(os.path.abspath(j.MODE_LEGER_FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mode_leger.json de la copie (dossier provisoire)", j.MODE_LEGER_FICHIER)

# --- horloge et moteurs simulés
horloge = [1000.0]
vrai_time = j.time
j.time = types.SimpleNamespace(**{n: getattr(vrai_time, n) for n in dir(vrai_time) if not n.startswith("_")})
j.time.time = lambda: horloge[0]
j.time.sleep = lambda s: None
mesures = []
vrai_noter = j.noter_duree_whisper
j.noter_duree_whisper = lambda calcul: mesures.append(round(calcul, 3))
j._enregistrer_diagnostic = lambda *a: None
j.garder_enregistrement = lambda *a: None
j.jarvis_locuteur.analyser = lambda *a: None
j.verrou_whisper = contextlib.nullcontext()

class FauxWhisper:
    def __init__(self, duree, texte="allume la lumière du salon"):
        self.duree, self.texte, self.appels = duree, texte, 0
    def transcribe(self, audio, **options):
        self.appels += 1
        horloge[0] += self.duree
        return [types.SimpleNamespace(text=self.texte)], None

def parakeet(pret, duree=0.0, douteux=False, erreur=False, texte="allume la lumière du salon"):
    def transcrire(audio):
        horloge[0] += duree
        if erreur:
            raise RuntimeError("moteur en panne (simulé)")
        return texte
    j.jarvis_parakeet.pret = lambda: pret
    j.jarvis_parakeet.transcrire = transcrire
    j.jarvis_parakeet.douteux = lambda *a: douteux
    j.jarvis_parakeet.prenoms = lambda t, connus: t
    j.jarvis_parakeet.compter = lambda *a: None

SON = (b"\x10\x20" * 8000)
def une_phrase():
    mesures.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        return j.transcrire(SON, "allume la lumière du salon")

# 1. Parakeet sûr de lui : une mesure, celle de Parakeet ; Whisper n'est pas appelé
parakeet(True, 1.2); j.whisper = FauxWhisper(3.0)
t = une_phrase()
verifier(mesures == [1.2] and j.whisper.appels == 0 and t, "Parakeet seul : une mesure (1,2 s), Whisper pas appelé", (mesures, t))
# 2. Parakeet douteux puis Whisper : UNE mesure, la somme
parakeet(True, 1.0, douteux=True); j.whisper = FauxWhisper(2.0)
t = une_phrase()
verifier(mesures == [3.0] and j.whisper.appels == 1, "Parakeet puis Whisper : une seule mesure, 1 + 2 = 3 s", mesures)
# 3. Parakeet en panne : Whisper prend le relais, une mesure
parakeet(True, 0.5, erreur=True); j.whisper = FauxWhisper(2.5)
t = une_phrase()
verifier(len(mesures) == 1 and j.whisper.appels == 1 and t == "allume la lumière du salon",
         "Parakeet en panne : repli sur Whisper, une mesure", (mesures, t))
# 4. Whisper absent, Parakeet seul
parakeet(True, 0.8); j.whisper = None
t = une_phrase()
verifier(mesures == [0.8] and t, "Whisper absent : Parakeet seul, une mesure", (mesures, t))
# 5. Whisper absent et Parakeet en panne : le texte de la première écoute, aucune mesure, pas d'exception
parakeet(True, 0.5, erreur=True); j.whisper = None
t = une_phrase()
verifier(t == "allume la lumière du salon" and mesures == [], "Whisper absent et Parakeet en panne : texte de Vosk gardé", (mesures, t))
# 6. ni l'un ni l'autre
parakeet(False); j.whisper = None
verifier(une_phrase() == "allume la lumière du salon" and mesures == [], "aucun moteur : texte de Vosk, aucune mesure")
# 7. Whisper seul (Parakeet pas prêt), et Whisper qui échoue
parakeet(False); j.whisper = FauxWhisper(4.0)
une_phrase()
verifier(mesures == [4.0], "Whisper seul : une mesure (4 s)", mesures)
class WhisperEnPanne:
    def transcribe(self, *a, **k):
        raise RuntimeError("panne simulée")
j.whisper = WhisperEnPanne()
verifier(une_phrase() == "allume la lumière du salon" and mesures == [], "Whisper en panne : texte de Vosk gardé, aucune mesure")

# --- la décision, avec la vraie fonction de mesure
j.noter_duree_whisper = vrai_noter
def depart(**etat):
    j.MODE_LEGER_ACTIF = False
    j.jarvis_commandes.MODE_LEGER = False
    j._durees_whisper.clear()
    with open(j.MODE_LEGER_FICHIER, "w", encoding="utf-8") as f:
        f.write("{}")
    j._ecrire_mode_leger(**etat)
def phrases(n):
    with contextlib.redirect_stdout(io.StringIO()):
        for _ in range(n):
            j.transcrire(SON, "allume la lumière du salon")
def en_mode_leger():
    depart(choix="auto", actif=False, mesures=[])
    with contextlib.redirect_stdout(io.StringIO()):
        j.noter_duree_whisper(12.0); j.noter_duree_whisper(13.0)
    return j.MODE_LEGER_ACTIF

# 8. deux moteurs rapides : il faut bien 5 PHRASES (et non 3) pour revenir au mode normal
verifier(en_mode_leger(), "départ : mode léger décidé pour lenteur")
parakeet(True, 1.0, douteux=True); j.whisper = FauxWhisper(1.0)
phrases(4)
verifier(j.MODE_LEGER_ACTIF, "4 phrases rapides à deux moteurs : encore en mode léger (avant : sorti dès la 3e)")
phrases(1)
verifier(not j.MODE_LEGER_ACTIF, "5e phrase : retour au mode normal")
# 9. deux moteurs à 2 s chacun : 4 s par phrase, donc PAS de retour (avant : chaque moitié passait sous 3,5 s)
en_mode_leger()
parakeet(True, 2.0, douteux=True); j.whisper = FauxWhisper(2.0)
phrases(8)
verifier(j.MODE_LEGER_ACTIF, "2 s + 2 s par phrase : on reste en mode léger")
# 10. 3,49 s : sous le seuil de 3,5 s, le retour a lieu à la 5e phrase
en_mode_leger()
parakeet(False); j.whisper = FauxWhisper(3.49)
phrases(4)
verifier(j.MODE_LEGER_ACTIF, "4 phrases à 3,49 s : encore en mode léger")
phrases(1)
verifier(not j.MODE_LEGER_ACTIF, "5e phrase à 3,49 s : retour au mode normal (avant : arrondi à 3,5, jamais)")
# 11. 3,5 s pile : pas de retour
en_mode_leger()
j.whisper = FauxWhisper(3.5)
phrases(8)
verifier(j.MODE_LEGER_ACTIF, "3,5 s pile : on reste en mode léger")
# 12. entrée en mode léger : deux moteurs à 6 s chacun font des phrases de 12 s
depart(choix="auto", actif=False, mesures=[])
parakeet(True, 6.0, douteux=True); j.whisper = FauxWhisper(6.0)
phrases(3)
verifier(j.MODE_LEGER_ACTIF, "6 s + 6 s par phrase : le mode léger s'active (12 s par phrase)")
j.time = vrai_time
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
