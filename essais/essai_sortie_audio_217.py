# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : la sortie audio demandée à la voix, avec les outils existants (jarvis_audio_choix). Appareils
FICTIFS, réglage écrit dans le dossier du bac à sable, aucun son joué, aucun réglage de Windows ni du vrai PC touché :
Jarvis ne déplace que SA voix, sur une cible unique, dit ce qu'il ne sait pas faire, et ne change rien dans le doute."""
import contextlib, io, json, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_audio_choix as A, jarvis_sortie_audio as S, jarvis_enfant, jarvis_extras
from unittest.mock import patch
ok = []
FICHIER = os.path.join(b.DOSSIER, "essai-audio", "audio_choix.json")
os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
A._fichier = lambda: FICHIER
ECRAN, CASQUE, ENCEINTES = "2 - Ecran fictif (Audio HDMI)", "Casque (Bluetooth Fictif 65)", "Haut-parleurs (Carte son fictive)"


def appareil(i, nom, entrees=0, sorties=0):
    return {"index": i, "hostapi": 0, "name": nom, "max_input_channels": entrees, "max_output_channels": sorties}


def brancher(*noms):
    liste = [appareil(0, "Mappeur de sons Microsoft - Output", 0, 2), appareil(1, "Microphone (fictif)", 1)]
    liste += [appareil(i + 2, n, 0, 2) for i, n in enumerate(noms)]
    A._source_appareils = lambda: liste


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def remise(voix="", sons=None):
    d = {"micro": "Microphone (fictif)"}
    if voix:
        d["voix"] = voix
    if sons:
        d["sons"] = sons
    with open(FICHIER, "w", encoding="utf-8") as f:
        json.dump(d, f)
    brancher(ECRAN, CASQUE, ENCEINTES)


def regle():
    with open(FICHIER, encoding="utf-8") as f:
        return json.load(f)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.essayer(q)


print("1. Dire et lister")
remise()
r = S.commande("quelle est ta sortie audio")
verifier(r == "Ma voix sort sur le haut-parleur de Windows : aucun autre n'est choisi.", "rien de choisi : celle de Windows", r)
remise(CASQUE)
for q in ["quelle est la sortie audio", "sur quoi tu parles", "où sort ta voix", "sur quelle sortie parles-tu"]:
    verifier(S.commande(q) == f"Ma voix sort sur {CASQUE}.", f"« {q} » : la sortie choisie est dite", S.commande(q))
brancher(ECRAN, ENCEINTES)
r = S.commande("quelle est ta sortie audio")
verifier(r and "n'est pas branché" in r and "Windows" in r, "sortie choisie débranchée : dit", r)
remise()
for q in ["quelles sont les sorties audio disponibles", "liste les sorties audio", "quels haut-parleurs tu as", "sur quoi tu peux parler"]:
    r = S.commande(q)
    verifier(r and r.startswith("Je vois 3 sorties : ") and all(n in r for n in (ECRAN, CASQUE, ENCEINTES)) and "Mappeur" not in r
             and "Microphone" not in r and regle() == {"micro": "Microphone (fictif)"}, f"« {q} » : les trois sorties, rien changé", r)

print("2. Déplacer la voix : une cible unique")
for q, cible in [("mets ta voix sur le casque", CASQUE), ("parle dans le casque", CASQUE), ("fais sortir ta voix sur les enceintes", ENCEINTES),
                 ("passe ta voix sur les haut-parleurs", ENCEINTES), ("change ta sortie audio sur l'écran", ECRAN),
                 ("Jarvis, tu peux mettre ta voix sur le casque bluetooth s'il te plaît", CASQUE), ("mets ta voix sur la carte son fictive", ENCEINTES)]:
    remise(sons="windows")
    r = S.commande(q)
    verifier(r and r.startswith(f"C'est fait, ma voix sort maintenant sur {cible}.") and "restent sur la sortie de Windows" in r
             and regle() == {"micro": "Microphone (fictif)", "sons": "windows", "voix": cible}, f"« {q} » → {cible}, micro et bips inchangés", (r, regle()))
remise()
traitee, r, effets = moteur("mets ta voix sur le casque")
verifier(traitee and "ma voix sort maintenant sur " + CASQUE in str(r) and not effets and regle().get("voix") == CASQUE, "par le moteur : réglé localement, aucun autre effet", (r, effets))
remise(CASQUE)
r = S.commande("mets ta voix sur le casque")
verifier(r == f"Ma voix sort déjà sur {CASQUE}. " + S.RIEN and regle().get("voix") == CASQUE, "déjà sur cette sortie : dit, rien réécrit", r)

print("3. Dans le doute, rien")
remise()
brancher(ECRAN, CASQUE, "Casque (USB Fictif Pro)", ENCEINTES)
r = S.commande("mets ta voix sur le casque")
verifier(r and r.startswith("2 sorties correspondent") and r.endswith(S.RIEN) and "voix" not in regle(), "deux casques : refus, rien changé", r)
r = S.commande("mets ta voix sur le casque usb")
verifier(r and "Casque (USB Fictif Pro)" in r and regle().get("voix") == "Casque (USB Fictif Pro)", "précisé par un mot du nom : une seule cible", r)
remise()
brancher(ECRAN, ENCEINTES)
r = S.commande("mets ta voix sur le casque")
verifier(r and r.startswith("Je ne vois pas de sortie qui corresponde à « casque »") and ECRAN in r and r.endswith(S.RIEN) and "voix" not in regle(),
         "cible absente : dit avec la liste, rien changé", r)
brancher()
r = S.commande("mets ta voix sur le casque")
verifier(r == "Je ne vois aucune sortie audio sur ce PC. " + S.RIEN, "aucune sortie : dit", r)
remise()
A._source_appareils = lambda: (_ for _ in ()).throw(OSError("pilote audio fictif en panne"))
r = S.commande("mets ta voix sur le casque")
verifier(r == "Je n'arrive pas à lire les sorties audio de ce PC. " + S.RIEN and "voix" not in regle(), "liste illisible : dit, rien changé", r)
remise()
with patch.object(A, "index_voix", lambda: None):
    r = S.commande("mets ta voix sur le casque")
verifier(r and r.startswith("Je n'ai pas pu passer ma voix") and "voix" not in {k for k, v in regle().items() if v}, "changement non confirmé : le réglage d'avant est remis", (r, regle()))

print("4. La sortie de Windows : jamais touchée d'ici (détail dans essai_sortie_windows_217)")
import jarvis_sortie_windows as W


class _PCFictif:
    ordres = []
    def sorties(self): return [{"id": "a", "nom": ENCEINTES, "etat": W.ACTIVE}, {"id": "b", "nom": CASQUE, "etat": W.ACTIVE}, {"id": "c", "nom": ECRAN, "etat": W.ACTIVE}]
    def defaut(self): return "a"
    def basculer(self, ident): self.ordres.append(ident)


W._source = _PCFictif()
for q in ["change la sortie audio sur le casque", "mets le son sur le casque", "change de sortie audio", "bascule la sortie son sur l'écran", "passe l'audio sur le casque", "passe l'audio sur les enceintes", "mets le son du pc sur la télé"]:
    remise()
    r = S.commande(q)
    verifier(r and S.RIEN in r and not _PCFictif.ordres and regle() == {"micro": "Microphone (fictif)"}, f"« {q} » : dit, rien changé, aucun ordre", r)
    b.c._attente = None
remise()
traitee, r, effets = moteur("change la sortie audio sur le casque")
verifier(traitee and S.RIEN in str(r) and not effets and not _PCFictif.ordres, "par le moteur : réponse locale, plus d'assistant externe, aucun effet", (r, effets))
W._source = None

print("5. Revenir à Windows, profils")
remise(CASQUE)
for q in ["remets ta voix sur la sortie de Windows", "reviens sur la sortie par défaut", "mets ta voix sur la sortie de windows"]:
    remise(CASQUE)
    r = S.commande(q)
    verifier(r == "C'est fait, ma voix suit de nouveau le haut-parleur de Windows." and not regle().get("voix"), f"« {q} » : retour à Windows", (r, regle()))
remise()
r = S.commande("remets ta voix sur la sortie de Windows")
verifier(r and r.startswith("Ma voix sort déjà sur le haut-parleur de Windows"), "déjà sur Windows : dit", r)
for nom, cible, fonction in [("mode invité", jarvis_extras, "invite"), ("profil enfant", jarvis_enfant, "actif")]:
    remise(ECRAN)
    with patch.object(cible, fonction, lambda: True):
        r1, r2 = S.commande("mets ta voix sur le casque"), S.commande("remets ta voix sur la sortie de Windows")
        r3 = S.commande("quelle est ta sortie audio")
    verifier(r1.endswith(S.RIEN) and r2.endswith(S.RIEN) and "tout le PC" in r1 and regle().get("voix") == ECRAN and r3 == f"Ma voix sort sur {ECRAN}.",
             f"{nom} : aucun changement, la consultation reste possible", (r1, r2, r3))

print("6. Voisins inchangés")
remise()
for q in ["monte le son", "coupe le son", "mets le volume à 30", "mets de la musique sur le casque", "parle plus fort", "parle-moi de la sortie du film",
          "change de voix", "quelle est la sortie de secours", "mets ta voix plus grave", "sur quoi tu travailles", "le son est trop fort",
          "mets le son à fond", "parle plus lentement", "quelle sortie d'autoroute pour Lyon"]:
    verifier(S.commande(q) is None and regle() == {"micro": "Microphone (fictif)"}, f"« {q} » : pas une demande de sortie audio", S.commande(q))
for q in ["monte le son", "parle plus lentement"]:
    traitee, r, _ = moteur(q)
    verifier(traitee and "sortie" not in str(r).lower(), f"« {q} » : la réponse habituelle", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
