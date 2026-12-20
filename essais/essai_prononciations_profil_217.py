# -*- coding: utf-8 -*-
"""2.17 (objectif 4) : prononciations apprises PAR PROFIL, modifiables et effaçables, avec des phrases naturelles.
- profil principal : corrections.json, pour tout le foyer (comme avant) ;
- profil secondaire : profils/<id>/corrections.json, appliqué d'abord pour lui seul ;
- « quand je dis X, c'est Y », « tu as compris X mais j'ai dit Y », « change la correction de X en Y »,
  « oublie la prononciation de X », « quelles prononciations as-tu apprises ».
Bac à sable, données provisoires, mots FICTIFS."""
import contextlib, io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_corrections as K
import jarvis_profils as P
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def corr(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return K.corriger(p)

tmp = os.path.abspath(tempfile.gettempdir()).lower()
verifier(os.path.abspath(K.FICHIER).lower().startswith(tmp), "corrections dans un dossier provisoire", K.FICHIER)
avant_foyer = len(K._lire_fichier(K.FICHIER))
P._actif = None
r = dit("quand tu entends zorbelix, c'est Zorbalix")
verifier("noté" in r and corr("lance zorbelix") == "lance zorbalix", "forme historique « quand tu entends » (principal)", r)
r = dit("quand je dis brumivo, c'est Brumiva")
verifier("noté" in r and "brumiva" in corr("ouvre brumivo"), "« quand je dis X, c'est Y »", r)
r = dit("tu as compris kalitro mais j'ai dit Kalitra")
verifier("noté" in r and "kalitra" in corr("lance kalitro"), "« tu as compris X mais j'ai dit Y »", r)
verifier(len(K._lire_fichier(K.FICHIER)) == avant_foyer + 3, "principal : écrit dans corrections.json du foyer")

# profil secondaire
P._actif = "essai-p2"
r = dit("quand je dis pomelune, c'est Pomeluna")
fp = K._fichier_profil()
verifier(fp and os.path.isfile(fp) and "essai-p2" in fp, "profil secondaire : son propre fichier", fp)
verifier(len(K._lire_fichier(K.FICHIER)) == avant_foyer + 3, "profil secondaire : le fichier du foyer n'a pas bougé")
verifier("pomeluna" in corr("ouvre pomelune") and "zorbalix" in corr("lance zorbelix"),
         "profil secondaire : ses corrections ET celles du foyer")
dit("quand je dis brumivo, c'est Brumoka")       # sa propre prononciation passe avant celle du foyer
verifier("brumoka" in corr("ouvre brumivo"), "profil secondaire : sa correction passe avant celle du foyer")
r = dit("quelles prononciations as-tu apprises")
verifier("pomeluna" in r.lower(), "« quelles prononciations as-tu apprises »", r)
P._actif = None
verifier("pomelune" in corr("ouvre pomelune") and "brumiva" in corr("ouvre brumivo"),
         "retour au principal : les corrections du profil secondaire ne s'appliquent plus")

# modifier, effacer
r = dit("change la correction de zorbelix en Zorbulox")
verifier("zorbulox" in corr("lance zorbelix"), "« change la correction de X en Y »", r)
r = dit("oublie la prononciation de kalitro")
verifier("oublié" in r and "kalitro" in corr("lance kalitro"), "« oublie la prononciation de X »", r)
P._actif = "essai-p2"
r = dit("oublie la correction de pomelune")
verifier("oublié" in r and "pomelune" in corr("ouvre pomelune") and "zorbulox" in corr("lance zorbelix"),
         "profil secondaire : efface la sienne, garde celles du foyer", r)
P._actif = None
# jamais appliqué à la phrase qui apprend, et pas de faux apprentissage
verifier(corr("quand je dis zorbelix, c'est Zorbulox") == "quand je dis zorbelix, c'est Zorbulox",
         "la phrase d'apprentissage n'est jamais corrigée")
r = dit("quand je dis oui, c'est non")
verifier("trop courant" in r, "mot trop courant refusé", r)
for f in (K.FICHIER,):
    with open(f, encoding="utf-8") as h:
        json.load(h)
verifier(True, "fichier du foyer toujours lisible (JSON)")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
