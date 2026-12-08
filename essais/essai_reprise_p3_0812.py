# -*- coding: utf-8 -*-
"""P3 (08/12/2026) : se reprendre en parlant. « Mets un minuteur de quinze minutes. non, douze » -> un seul minuteur
de douze minutes ; « non, douze » juste après corrige la commande d'avant. Les phrases qui ne sont PAS une reprise
(« non merci », « non, pas maintenant »...) ne changent rien. Tout passe par le bac à sable."""
import os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bac_a_sable as B          # copie de Jarvis à part, réseau, programmes, clavier et son bloqués
c = B.c
import jarvis_reprise as R

ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


def dit(phrase):
    _traitee, r, actions = B.essayer(phrase)
    return str(r or ""), actions


def minuteurs():
    with c._verrou_rappels:
        return [r for r in c._lire_rappels() if str(r.get("message", "")).startswith(("Le minuteur", "Rappel"))
                or r.get("nom")]


def vider():
    with c._verrou_rappels:
        c._ecrire_rappels([])
    c._derniere_locale.update(texte="", quand=0.0)


# ---------- 1. dans la phrase (le module seul) ----------
for phrase, attendu in (
        ("Mets un minuteur de quinze minutes. non, douze", "Mets un minuteur de 12 minutes"),
        ("mets un minuteur de 15 minutes non pardon 12 minutes", "mets un minuteur de 12 minutes"),
        ("mets un minuteur de 2 heures, enfin 30 minutes", "mets un minuteur de 30 minutes"),
        ("rappelle-moi dans 10 minutes, je veux dire 15", "rappelle-moi dans 15 minutes"),
        ("mets le volume à 30, non 40", "mets le volume à 40"),
        ("mets le son à cinquante enfin plutôt vingt", "mets le son à 20"),
        ("mets le volume à 20 pour cent, non trente", "mets le volume à 30 %"),
        ("mets la fenêtre à gauche, non à droite", "mets la fenêtre à droite"),
        ("mets la fenêtre en haut, pardon en bas", "mets la fenêtre en bas"),
        ("mets un minuteur de 10 minutes pour les pâtes non pour le riz", "mets un minuteur de 10 minutes pour le riz")):
    verifier(f"« {phrase} » -> « {attendu} »", R.dans_la_phrase(phrase) == attendu)
for phrase in ("non merci", "non, pas maintenant", "non", "pardon", "dis-moi s'il va pleuvoir ou non",
               "mets le volume à 30 non merci", "mets un minuteur de 10 minutes, non attends", "enfin bref",
               "est-ce que tu es plutôt chat ou chien", "mets le volume à 30, non, à gauche",
               "je veux dire bonjour à ma mère", "mets la musique non stop", "non je veux dire que c'est bien"):
    verifier(f"« {phrase} » -> inchangé", R.dans_la_phrase(phrase) == phrase)

# ---------- 2. après coup (le module seul) ----------
maintenant = time.time()
verifier("« non, douze » 5 s après un minuteur de 15 min",
         R.apres_coup("non, douze", "mets un minuteur de 15 minutes", maintenant - 5) == "mets un minuteur de 12 minutes")
verifier("« non, 60 » après le volume à 30", R.apres_coup("non, 60", "mets le volume à 30", maintenant - 5) == "mets le volume à 60")
verifier("« pardon, à droite » après « à gauche »",
         R.apres_coup("pardon, à droite", "mets la fenêtre à gauche", maintenant - 5) == "mets la fenêtre à droite")
verifier("« non, douze » 40 s après : rien", R.apres_coup("non, douze", "mets un minuteur de 15 minutes", maintenant - 40) is None)
for phrase in ("non merci", "non, pas maintenant", "non", "non, à droite"):
    verifier(f"« {phrase} » après un minuteur : rien", R.apres_coup(phrase, "mets un minuteur de 15 minutes", maintenant - 5) is None)
verifier("même valeur : rien", R.apres_coup("non, 15", "mets un minuteur de 15 minutes", maintenant - 5) is None)

# ---------- 3. dans Jarvis (bac à sable) ----------
vider()
r, _a = dit("Mets un minuteur de quinze minutes. non, douze")
m = minuteurs()
verifier("un seul minuteur, de 12 minutes", len(m) == 1 and 11 * 60 < m[0]["quand"] - time.time() <= 12 * 60 and "12 minutes" in r)
vider()
r, _a = dit("mets un minuteur de 15 minutes non pardon 12 minutes")
m = minuteurs()
verifier("« non pardon 12 minutes » : un seul minuteur de 12 (avant : 27 minutes)",
         len(m) == 1 and 11 * 60 < m[0]["quand"] - time.time() <= 12 * 60)
vider()
dit("mets un minuteur de 15 minutes")
r, _a = dit("non, douze")
m = minuteurs()
verifier("« non, douze » après coup : remplacé, jamais deux", len(m) == 1 and 11 * 60 < m[0]["quand"] - time.time() <= 12 * 60
         and "12 minutes" in r)
r, _a = dit("non, dix")
m = minuteurs()
verifier("une deuxième reprise corrige encore", len(m) == 1 and 9 * 60 < m[0]["quand"] - time.time() <= 10 * 60)
vider()
r, actions = dit("mets le volume à 30, non 40")
verifier("volume : 40 et pas 30", any("volume à 40" in a for a in actions) and not any("volume à 30" in a for a in actions))
r, actions = dit("non, 60")
verifier("« non, 60 » après coup : volume à 60", any("volume à 60" in a for a in actions))
r, actions = dit("non merci")
verifier("« non merci » ne touche pas au volume", not any("volume" in a for a in actions))
vider()
r, _a = dit("mets un minuteur de 10 minutes pour les pâtes non pour le riz")
m = minuteurs()
verifier("minuteur riz, un seul", len(m) == 1 and m[0].get("nom") == "riz")
vider()
print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
