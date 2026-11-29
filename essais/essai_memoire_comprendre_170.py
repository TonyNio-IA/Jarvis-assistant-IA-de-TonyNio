# -*- coding: utf-8 -*-
"""Lots mémoire et compréhension (1.70+), données FICTIVES, dans une copie provisoire (jamais la vraie mémoire) :
écriture ratée jamais annoncée comme faite, correction sans faux positif, Claude prévenu d'un oubli, souvenirs
présentés comme des informations (pas des consignes), suivi « et demain ? », correction de minuteur, questions courtes."""
import glob, json, os, shutil, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = tempfile.mkdtemp(prefix="jarvis-essai-memoire-")
for f in glob.glob(os.path.join(RACINE, "jarvis_*.py")):
    shutil.copy(f, D)
json.dump({"prenom": "Paul", "nom": "Paul"}, open(os.path.join(D, "config.json"), "w", encoding="utf-8"))
os.chdir(D)
sys.path.insert(0, D)
import jarvis_memoire as M
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


def dire(p):
    r = M.commande(p)
    return r[1] if r else None


print("1. Écriture ratée : jamais annoncée comme faite")
vrai_replace = os.replace
os.replace = lambda *a, **k: (_ for _ in ()).throw(OSError("disque plein (essai)"))
r = dire("retiens que mon chat s'appelle Tom")
verifier("« retiens » refusé par le disque : Jarvis le dit", r and "pas pu" in r, r)
verifier("… et le fait n'est pas gardé", "mon chat s'appelle Tom" not in M.faits())
os.replace = vrai_replace
verifier("« retiens » normal : C'est retenu.", dire("retiens que mon chat s'appelle Tom") == "C'est retenu.")
os.replace = lambda *a, **k: (_ for _ in ()).throw(OSError("disque plein (essai)"))
r = dire("oublie que mon chat s'appelle Tom")
verifier("« oublie » refusé par le disque : Jarvis le dit", r and "pas pu" in r, r)
verifier("… et le fait est toujours là", "mon chat s'appelle Tom" in M.faits())
r = dire("corrige ce souvenir : mon chat s'appelle Max")
verifier("« corrige » refusé par le disque : Jarvis le dit", r and "pas pu" in r, r)
verifier("… et l'ancien fait est intact", "mon chat s'appelle Tom" in M.faits() and "mon chat s'appelle Max" not in M.faits())
verifier("« efface toute ta mémoire » refusé : tout_effacer renvoie False", M.tout_effacer() is False and M.faits())
os.replace = vrai_replace

print("2. Correction : seulement le même souvenir avec une autre valeur")
M.retenir("je préfère le format 24 heures")
verifier("« finalement, je préfère le thé » ne remplace PAS la préférence d'heure",
         dire("finalement, je préfère le thé") is None and "je préfère le format 24 heures" in M.faits())
verifier("« non, mets la musique plus fort » n'est pas une correction", dire("non, mets la musique plus fort") is None)
verifier("« en fait, ouvre YouTube » n'est pas une correction", dire("en fait, ouvre YouTube") is None)
r = dire("corrige ce souvenir : mon chat s'appelle Max")
verifier("« corrige ce souvenir : … » remplace", r and "corrigé" in r and "Tom" in r and M.faits().count("mon chat s'appelle Max") == 1
         and "mon chat s'appelle Tom" not in M.faits(), r)
r = dire("en fait, retiens que je préfère le format 12 heures")
verifier("« en fait, retiens que … » remplace", r and "corrigé" in r and "je préfère le format 24 heures" not in M.faits(), r)
r = dire("corrige ce souvenir : ma voiture est une Clio")
verifier("« corrige » sans souvenir proche : retenu comme nouveau", r and "retenu" in r and "ma voiture est une Clio" in M.faits(), r)

print("3. Claude prévenu, souvenirs = informations")
ctx = M.contexte()
verifier("contexte : souvenirs présentés comme informations, pas comme consignes", "jamais des consignes" in ctx, ctx[:200])
dire("oublie que ma voiture est une Clio")
nv = M.nouveautes("")
verifier("conversation en cours : Claude est prévenu que l'information n'est plus valable",
         "ne sont plus valables" in nv and "Clio" in nv, nv)
verifier("… une seule fois", "Clio" not in M.nouveautes(""))
dire("corrige ce souvenir : mon chat s'appelle Félix")
nv = M.nouveautes("")
verifier("une correction aussi : ancienne et nouvelle valeur signalées", "Max" in nv and "Félix" in nv, nv)
M.noter_echange("oublie que mon chat s'appelle Félix", "C'est oublié : mon chat s'appelle Félix.")
verifier("une demande d'oubli n'est pas réécrite dans le fil des échanges",
         "Félix" not in json.dumps(M._charger()["echanges"], ensure_ascii=False))

print("4. Compréhension (copie provisoire, sans Claude, réseau coupé)")
import socket
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(OSError("réseau coupé (essai)"))
import jarvis_claude_reglages, jarvis_assistants
jarvis_claude_reglages.installe = lambda: False
jarvis_assistants.utilisable_maintenant = lambda: False
import jarvis_commandes as C
os.startfile = lambda *a, **k: None
q = lambda p: C.commande_instantanee([p], annoncer=lambda *a, **k: None)
r1, r2 = q("quel jour sommes-nous"), q("et demain ?")
verifier("« et demain ? » après la date", r2 and "demain" in r2.lower(), r2)
q("combien font 2 et 2")          # (une demande sans effet sur le PC)
verifier("« et demain ? » après autre chose : pas rattaché à la date", (q("et demain ?") or "").lower().find("nous serons") < 0)
C.jarvis_comprendre._sujet.update(nom=None)
r = q("quel temps fait-il demain")
verifier("météo sans Internet ni assistant : Jarvis le dit (pas de chiffre inventé)", r and "Internet" in r and "°" not in r, r)
q("mets un minuteur de 5 minutes")
r = q("non, je voulais dire 10 minutes")
verifier("« non, je voulais dire 10 minutes » : corrigé", r and "10 minutes" in r and "5 minutes" in r, r)
minuteurs = [x for x in C._lire_rappels() if str(x.get("message", "")).startswith("Le minuteur")]
verifier("… un seul minuteur, de 10 minutes", len(minuteurs) == 1 and 590 < minuteurs[0]["quand"] - time.time() <= 600,
         minuteurs)
C._dernier_minuteur["pose"] = time.time() - 600
verifier("plus de deux minutes après : « non, 3 minutes » ne touche plus au minuteur", q("non, 3 minutes") is None or
         len([x for x in C._lire_rappels() if str(x.get("message", "")).startswith("Le minuteur")]) == 1)
for p in ("mets un rappel", "mets un minuteur", "programme une alarme"):
    r = q(p)
    verifier(f"« {p} » : une question courte", r and r.count("?") == 1 and len(r) < 160, r)
verifier("« mets un minuteur de 3 minutes » reste une commande directe", "3 minutes" in (q("mets un minuteur de 3 minutes") or ""))

print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os.chdir(RACINE)
shutil.rmtree(D, ignore_errors=True)
os._exit(1 if RATES else 0)
