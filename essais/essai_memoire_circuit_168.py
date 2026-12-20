# -*- coding: utf-8 -*-
"""Mémoire par sujet dans le vrai circuit des commandes (bac à sable : copie de Jarvis, rien ne se passe sur le PC)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_memoire as m
sys.stdout.reconfigure(encoding="utf-8")
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


# Vérifier la destination réelle avant d'effacer la mémoire fictive.
import tempfile
racine = os.path.realpath(b.DOSSIER)
isole = (os.path.samefile(os.path.dirname(racine), tempfile.gettempdir())
         and os.path.basename(racine).startswith("jarvis-bac-a-sable-")
         and os.path.normcase(os.path.realpath(m.FICHIER)) == os.path.normcase(os.path.join(racine, "memoire.json")))
verifier(isole, "mémoire de l'essai : dans la copie provisoire")
if not isole:
    raise SystemExit(1)
m.tout_effacer()
for phrase in ("retiens que ma voiture est une Clio grise", "retiens qu'on a décidé de refaire la terrasse en mai"):
    t, r, a = b.essayer(phrase)
    # (le caractère de majordome ajoute parfois « Monsieur » : « C'est retenu, Monsieur. »)
    verifier(t and str(r).startswith("C'est retenu"), f"« {phrase} » -> {r}")
cas = [("qu'est-ce que tu as retenu sur ma voiture", "Clio"),
       ("rappelle-moi ce qu'on avait décidé pour la terrasse", "terrasse en mai"),
       ("qu'est-ce qu'on avait décidé pour le jardin", "rien retenu sur le jardin"),
       ("qu'est-ce que tu sais sur ma voiture", "Clio"),
       ("cherche dans ta mémoire la terrasse", "terrasse en mai")]
for phrase, attendu in cas:
    t, r, a = b.essayer(phrase)
    verifier(t and attendu in str(r) and not a, f"« {phrase} » -> {str(r)[:90]}")
t, r, a = b.essayer("rappelle-moi dans 10 minutes de sortir le linge")
verifier(t and "retenu" not in str(r).lower() and "10 minutes" in str(r), "un vrai rappel reste un rappel -> " + str(r)[:80])
t, r, a = b.essayer("qu'est-ce que tu sais sur les trous noirs")
verifier("retenu" not in str(r).lower(), "« sais sur les trous noirs » : pas la mémoire -> " + str(r)[:70])
t, r, a = b.essayer("qu'est-ce que tu as retenu")
verifier(t and "2 choses" in str(r), "liste complète, comme avant -> " + str(r)[:80])
print(f"\n{ok} / {total} essais réussis.")
