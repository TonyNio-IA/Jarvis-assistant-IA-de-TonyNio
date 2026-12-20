# -*- coding: utf-8 -*-
"""2.17 (objectifs 6 et 7) : au démarrage, les phrases fréquentes déjà sur le disque sont lues tout de suite ; celles
qu'il faut FABRIQUER (voix en ligne + décodage) attendent la fin du chargement des modèles de reconnaissance, réussi
ou non, au plus la minute déjà utilisée. Tout est SIMULÉ : faux chargements, fausse fabrication, dossier provisoire ;
aucun modèle chargé, aucune voix en ligne, aucun micro."""
import os, sys, tempfile, threading, time
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable
import jarvis_claude as j
import jarvis_voix as jv
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

BORNE = 0.8
j.ATTENTE_PREPARATION_S = BORNE                        # la minute, raccourcie pour l'essai
PHRASES = [f"phrase fictive {i}" for i in range(10)]
dossier = tempfile.mkdtemp(prefix="essai_demarrage_etale_")
jv.DOSSIER_CACHE = dossier
jv.MOTEUR = "edge"
jv.av = jv.av or object()
fabriquees = []
def faux_son(texte, *a, **k):
    fabriquees.append((round(time.time() - T0[0], 2), texte))
    return np.zeros(8, dtype=np.float32)
jv._son_pour = faux_son
T0 = [0.0]
def sur_disque(phrases):
    for f in os.listdir(dossier):
        os.remove(os.path.join(dossier, f))
    for p in phrases:
        cle = jv.hashlib.md5(f"{jv.VOIX}|{jv.VITESSE}|{p}".encode("utf-8")).hexdigest()[:16]
        np.save(os.path.join(dossier, "adulte-" + cle + ".npy"), np.ones(4, dtype=np.float32))
appels = []
def lancer(whisper, parakeet, presentes):
    """Démarrage simulé. Rend (instant où chaque phrase est prête à être dite, instants de fabrication, fin des modèles)."""
    sur_disque(presentes)
    jv._cache.clear(); fabriquees.clear(); appels.clear()
    j._modeles_charges.clear()
    j.charger_whisper = lambda: (appels.append("whisper"), whisper())
    j.jarvis_parakeet.charger = lambda: (appels.append("parakeet"), parakeet())
    fin_modeles = [None]
    def modeles():
        try:
            j._charger_modeles()
        except Exception:
            pass
        fin_modeles[0] = time.time() - T0[0]
    T0[0] = time.time()
    fil_modeles = threading.Thread(target=modeles, daemon=True)
    fil_modeles.start()
    fil = threading.Thread(target=j._preparer_plus_tard, args=(PHRASES,), daemon=True)
    fil.start()
    pretes = {}
    while fil.is_alive() and time.time() - T0[0] < BORNE + 1.5:
        for p in PHRASES:
            if p in jv._cache and p not in pretes:
                pretes[p] = time.time() - T0[0]
        time.sleep(0.005)
    for p in PHRASES:
        if p in jv._cache and p not in pretes:
            pretes[p] = time.time() - T0[0]
    if fin_modeles[0] is None:
        fil_modeles.join(0.9)
    return pretes, list(fabriquees), fin_modeles[0]
def dort(s):
    return lambda: time.sleep(s)
def echoue():
    raise RuntimeError("modèle simulé en échec")

print("1. Démarrage habituel : tout est déjà sur le disque")
pretes, fab, fin = lancer(dort(0.4), dort(0.2), PHRASES)
verifier(len(pretes) == 10 and max(pretes.values()) < 0.15, "les 10 phrases sont prêtes tout de suite, pendant le chargement des modèles", pretes)
verifier(not fab, "rien n'est fabriqué (ni voix en ligne, ni décodage)", fab)
verifier(appels == ["whisper", "parakeet"], "Whisper puis Parakeet, dans le même ordre qu'avant", appels)

print("2. Quelques phrases manquent (nouvelle version, voix ou débit changé)")
pretes, fab, fin = lancer(dort(0.3), dort(0.2), PHRASES[:6])
tot = [pretes[p] for p in PHRASES[:6]]; tard = [t for t, _ in fab]
verifier(len(tot) == 6 and max(tot) < 0.15, "les 6 déjà sur le disque : prêtes tout de suite (la première demande les trouve)", tot)
verifier(len(fab) == 4 and min(tard) >= 0.48, "les 4 à fabriquer : seulement après la fin des deux modèles (0,5 s)", fab)
verifier(max(tard) < 0.75, "… et aussitôt après, sans attendre la borne", fab)
verifier(len(pretes) == 10, "à la fin, les 10 phrases sont prêtes")

print("3. Modèle en échec, absent ou désactivé")
pretes, fab, fin = lancer(echoue, dort(0.2), PHRASES[:6])
verifier(j._modeles_charges.is_set() and len(fab) == 4 and max(t for t, _ in fab) < 0.25, "Whisper en échec : la fabrication n'attend pas dans le vide", fab)
pretes, fab, fin = lancer(dort(0.2), echoue, PHRASES[:6])
verifier(len(fab) == 4 and 0.18 <= min(t for t, _ in fab) < 0.45, "Parakeet en échec : fabrication juste après", fab)
pretes, fab, fin = lancer(lambda: None, lambda: None, PHRASES[:6])
verifier(len(fab) == 4 and max(t for t, _ in fab) < 0.2, "modèles absents ou désactivés (retour immédiat) : fabrication immédiate", fab)

print("4. Modèle très lent (téléchargement, PC saturé)")
pretes, fab, fin = lancer(dort(BORNE + 1.2), dort(0), PHRASES[:6])
tard = [t for t, _ in fab]
verifier(len(fab) == 4 and BORNE - 0.05 <= min(tard) <= BORNE + 0.2, "la fabrication part à la borne, jamais plus tard", fab)
verifier(max(pretes[p] for p in PHRASES[:6]) < 0.15, "… et les phrases du disque n'ont pas attendu", pretes)

print("5. Tout premier lancement (presque rien sur le disque)")
pretes, fab, fin = lancer(dort(0.1), dort(0.1), PHRASES[:2])
tard = [t for t, _ in fab]
verifier(len(fab) == 8 and BORNE - 0.05 <= min(tard) <= BORNE + 0.2, "la minute d'attente d'avant est gardée, sans attente ajoutée", fab)
pretes, fab, fin = lancer(dort(BORNE + 1.2), dort(0), PHRASES[:2])
tard = [t for t, _ in fab]
verifier(len(fab) == 8 and min(tard) <= BORNE + 0.2, "… même si les modèles ne sont pas finis : une seule minute, pas deux", fab)

print("6. Le reste")
sur_disque(PHRASES[:1])
verifier(jv.preparee_sur_disque(PHRASES[0]) and not jv.preparee_sur_disque(PHRASES[1]), "« déjà sur le disque » : oui / non")
v = jv.VITESSE; jv.VITESSE = "débit fictif"
verifier(not jv.preparee_sur_disque(PHRASES[0]), "un autre débit n'a pas ses phrases : elles seront fabriquées")
jv.VITESSE = v
source = open(j.__file__, encoding="utf-8-sig").read()
verifier("threading.Thread(target=_charger_modeles, daemon=True).start()" in source
         and "lambda: (charger_whisper(), jarvis_parakeet.charger())" not in source, "le démarrage passe par le chargement qui signale sa fin")
verifier('if _phase_audio[0] == "demarrage":' in source, "le rangement des pertes du micro par moment est inchangé")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
