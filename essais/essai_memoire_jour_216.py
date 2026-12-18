# -*- coding: utf-8 -*-
"""2.16 (sujet 4), bac à sable, mémoire FICTIVE (aucune vraie mémoire touchée) :
- « quel jour j'ai natation ? » recevait la date du jour : maintenant la réponse vient du souvenir ; sans souvenir, la
  question continue vers l'assistant (jamais la date du jour) ;
- les vraies questions de date donnent toujours la date du jour (non-régression) ;
- l'animal fictif « Bulle est notre chat » : le souvenir transmis à l'assistant dit « chat », avec la consigne de le
  reprendre exactement (sexe, espèce, jour, heure) et de dire « je ne sais pas » sinon."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
c = b.c
import jarvis_memoire as M

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte, flush=True)


def dire(p):
    return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None) or "")


aujourd = time.strftime("%d").lstrip("0")
for p in ["quel jour on est", "c'est quel jour aujourd'hui", "quelle date sommes-nous", "on est quel jour du mois",
          "quel jour de la semaine on est", "dis-moi quel jour on est", "quelle est la date d'aujourd'hui",
          "on est le combien"]:
    r = dire(p)
    verifier("Nous sommes" in r or aujourd in r, f"« {p} » : la date du jour ({r[:45]!r})")

for p in ["quel jour j'ai natation", "c'est quel jour la natation", "quel jour j'ai piscine"]:
    r = dire(p)
    verifier("Nous sommes" not in r, f"sans souvenir, « {p} » n'est plus pris pour la date ({r[:45]!r})")

M.retenir("la natation d'Axel est le mercredi à 17 h")
M.retenir("Bulle est notre chat, un mâle")
for p in ["quel jour j'ai natation", "c'est quel jour la natation", "quel jour est la natation d'Axel",
          "quelle date la natation"]:
    r = dire(p)
    verifier("mercredi" in r and "Nous sommes" not in r, f"« {p} » : le jour retenu ({r[:70]!r})")
r = dire("quel jour on est")
verifier("Nous sommes" in r, "avec des souvenirs, « quel jour on est » reste la date du jour")

ctx = M.contexte_assistant("est-ce que Bulle est une chatte")
verifier("Bulle est notre chat" in ctx, "le souvenir « chat » est transmis à l'assistant")
verifier("espèce et sexe" in ctx and "ne le sais pas" in ctx, "avec la consigne de le reprendre exactement")
# demandes du terrain (rapports 2.15) traitées en local quand la mémoire a la réponse
M.retenir("mon fils s'appelle Axel")
r = dire("comment s'appelle mon fils ?")
verifier("Axel" in r, f"« comment s'appelle mon fils ? » : le souvenir ({r[:60]!r})")
r = dire("comment s'appelle mon oncle ?")
verifier("Je n'ai rien retenu sur" not in r, "rien retenu sur l'oncle : la question continue vers l'assistant")
avant = sorted(f["texte"] for f in M._charger()["faits"])
r = dire("Bulle n'est pas une chatte, mais un chat")
verifier("C'est bien ce que j'ai retenu" in r and sorted(f["texte"] for f in M._charger()["faits"]) == avant,
         f"correction déjà juste : confirmée, mémoire inchangée ({r[:60]!r})")
M.retenir("Pixel est une chatte tigrée")
r = dire("pixel n'est pas une chatte mais un chat")
textes = [f["texte"] for f in M._charger()["faits"]]
verifier("Pixel est un chat tigrée" in textes or any("Pixel est un chat" in t for t in textes),
         f"correction appliquée au seul mot faux ({[t for t in textes if 'Pixel' in t]})")
verifier(any("natation" in t for t in textes) and any("Axel" in t for t in textes), "les autres souvenirs sont intacts")
avant = sorted(f["texte"] for f in M._charger()["faits"])
r = dire("Axel n'est pas malade mais fatigué")
verifier(sorted(f["texte"] for f in M._charger()["faits"]) == avant, "« n'est pas … mais … » sans mot retenu : rien n'est remplacé")
r = dire("fais-moi un nettoyage du pc")
verifier("stockage" in r and "Je ne supprime rien" in r.replace("ne supprime rien", "ne supprime rien"),
         f"« fais-moi un nettoyage du pc » (rapport 2.15) : en local, rien supprimé ({r[:60]!r})")
r = dire("nettoie les virus de mon ordinateur")
verifier("virus" in r.lower() and "stockage" not in r, f"« nettoie les virus de mon ordinateur » reste l'antivirus ({r[:60]!r})")
M.oublier("natation d'Axel")
M.oublier("Bulle est notre chat")
M.oublier("mon fils s'appelle Axel")
M.oublier("Pixel est")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
