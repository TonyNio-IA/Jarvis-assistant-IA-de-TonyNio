# -*- coding: utf-8 -*-
"""2.16 (sujets 2 et 3), dans le bac à sable (rien n'est fait sur le PC, aucun paiement, aucune vraie fenêtre) :
- les formulations réelles de soutien (« comment on fait pour faire un don ? », « est-ce qu'on peut faire des dons pour
  Jarvis ? », « ouvre la page pour les dons »…), au singulier et au pluriel, au tutoiement et au vouvoiement, et les
  retranscriptions « dom » / « dent » DANS cette tournure, passent par la voix complète de Jarvis et ouvrent la page
  « Soutenir Jarvis », sans recherche sur Internet ni navigateur ;
- les phrases hors sujet (dentiste, DOM-TOM, don de sang, don au Téléthon…) ne sont pas détournées ; les négations
  et les refus n'ouvrent rien ; un enfant n'ouvre jamais rien ;
- sujet 2 : Jarvis n'annonce l'ouverture QUE si la page est vraiment affichée ; fenêtre en échec : réponse honnête ;
  fenêtre lente : il le dit ;
- les assistants connaissent la vraie possibilité de soutien (consigne factuelle, absente pour un enfant)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
c = b.c
RACINE = b.SOURCE
import jarvis_soutien as S
import jarvis_famille
import jarvis_reglages_ui as R

ok = []
ouvertures = []
FAUSSE = lambda: ouvertures.append("Soutenir Jarvis")
S.ouvrir_reglages = FAUSSE


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte, flush=True)


def remise(enfant=False):
    c._attente = None
    jarvis_famille.enfant_actif = lambda: enfant
    S.SUGGESTIONS = True
    S._memo.clear()
    try:
        jarvis_famille._regler(None, soutien={})
    except Exception as erreur:
        print("remise :", erreur)


def dire(phrase):
    del b.bloque[:]
    del ouvertures[:]
    r = c.commande_instantanee([phrase], annoncer=lambda *a, **k: None)
    time.sleep(0.05)
    return str(r or ""), list(ouvertures), list(b.bloque)


OUVRENT = ["Comment on fait pour faire un don ?", "Comment on fait pour faire un don pour Jarvis ?",
           "Est-ce qu'on peut faire des dons pour Jarvis ?", "Ouvre la page pour les dons.",
           "Comment soutenir Jarvis financièrement ?", "comment on fait pour faire un dom",
           "je voudrais faire un dom pour jarvis", "comment faire un dent pour jarvis", "je veux faire des dons à jarvis",
           "comment faire des dons", "peut-on faire des dons", "comment est-ce qu'on fait un don",
           "comment je fais pour faire un don", "comment donner de l'argent à jarvis", "comment aider jarvis financièrement",
           "où est la page des dons", "ouvrez la page des dons", "je voudrais vous faire un don", "comment te faire un don",
           "est-ce que je peux faire un don", "ouvre la page des dents"]
INTACTES = ["fais un don au téléthon", "je voudrais faire un don à la croix rouge", "j'ai mal aux dents",
            "je vais chez le dentiste demain", "quels sont les DOM-TOM", "comment faire un don de sang",
            "il a un don pour la musique", "mon bébé fait ses dents", "le don de soi"]
REFUS = ["je ne veux pas faire de don", "ne m'ouvre pas la page des dons", "pas de dons"]

remise()
for p in OUVRENT:
    r, o, bl = dire(p)
    verifier(o == ["Soutenir Jarvis"] and not bl and "ouvre la page" in r,
             f"« {p} » : page « Soutenir Jarvis », sans Internet ({r[:50]!r}, bloqué : {bl[:1]})")
for p in INTACTES:
    r, o, bl = dire(p)
    verifier(not o and "Soutenir" not in r, f"« {p} » : pas détourné vers les dons ({r[:50]!r})")
for p in REFUS:
    r, o, bl = dire(p)
    verifier(not o and not bl, f"« {p} » : rien n'est ouvert ({r[:50]!r})")
remise(enfant=True)
for p in OUVRENT[:6]:
    r, o, bl = dire(p)
    verifier(not o and not bl and "ouvre" not in r, f"enfant : « {p} » n'ouvre rien ({r[:50]!r})")
remise()
r, o, bl = dire("fais un don de 10 euros à jarvis")
verifier(o == ["Soutenir Jarvis"] and "jamais de paiement" in r and not bl, "demande de paiement : jamais de paiement, la page seulement")

# ---- sujet 2 : l'annonce suit l'affichage réel
S.ouvrir_reglages = S._ouvrir_reglages
_vrai_ouvrir = R.ouvrir


def ouvrir_echec():
    R._fenetre["echec"] = (time.time(), 'image "pyimage1" does not exist')


def ouvrir_reussi():
    R._fenetre["montree"] = (time.time(), "Soutenir Jarvis")
    R._fenetre["ouverte"] = True


R.ouvrir = ouvrir_echec
r, o, bl = dire("Comment on fait pour faire un don ?")
verifier("n'ai pas réussi" in r and "ouvre la page" not in r, f"fenêtre en échec : aucune annonce d'ouverture ({r[:70]!r})")
R.ouvrir = ouvrir_reussi
r, o, bl = dire("Comment on fait pour faire un don ?")
verifier("ouvre la page" in r, f"fenêtre affichée : l'ouverture est annoncée ({r[:60]!r})")
R.ouvrir = lambda: R._fenetre.update(ouverte=True)
_attendre = R.attendre_page
R.attendre_page = lambda cat, depuis, delai=8.0: _attendre(cat, depuis, 0.4)
r, o, bl = dire("Comment on fait pour faire un don ?")
verifier("en train de s'ouvrir" in r and "Je vous ouvre" not in r and "Je t'ouvre" not in r,
         f"fenêtre lente : il le dit, sans prétendre qu'elle est ouverte ({r[:60]!r})")
R.attendre_page = _attendre
R.ouvrir = _vrai_ouvrir
S.ouvrir_reglages = FAUSSE

# ---- les assistants connaissent la vraie possibilité de soutien
import jarvis_config
cons = getattr(jarvis_config, "CONSIGNE_SOUTIEN", "")
verifier("PayPal" in cons and "facultatif" in cons and "Soutenir Jarvis" in cons and "jamais de paiement" in cons,
         "consigne factuelle : gratuit, facultatif, PayPal, page « Soutenir Jarvis », jamais de paiement")
src = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier('CONSIGNE_SOUTIEN' in src, "Claude reçoit la consigne de soutien")
import jarvis_claude as JC
verifier(all(JC._PARLE_SOUTIEN.search(p) for p in ("est-ce qu'il existe un système de dons ?", "Jarvis est-il gratuit ?",
                                                   "comment soutenir le projet", "on peut payer par PayPal ?"))
         and not any(JC._PARLE_SOUTIEN.search(p) for p in ("quelle heure est-il", "raconte une blague", "mets la musique")),
         "… seulement quand la demande parle de soutien, de dons, de gratuité ou de paiement")
# 19/12/2026 : la taille dépend du prénom de la personne (cité 4 fois). Mesurée toujours avec le nom par défaut
# (« l'utilisateur », celui d'un PC neuf et des essais de GitHub) et comparée à la 2.15 mesurée de la même façon : 7513
# caractères (avant : seuil fixe de 7500, passé ici avec « TonyNio », raté sur GitHub alors que rien n'avait grossi).
import jarvis_config as _JCF
_nom = _JCF.NOM
_taille = len(JC.CONSIGNES) - JC.CONSIGNES.count(_nom) * len(_nom) + JC.CONSIGNES.count(_nom) * len("l'utilisateur")
TAILLE_2_15 = 7513
verifier("CONSIGNE_SOUTIEN" not in JC.CONSIGNES and JC.CONSIGNES.count(_nom) >= 1 and _taille <= TAILLE_2_15,
         f"les consignes permanentes de Claude ne grossissent pas par rapport à la 2.15 ({_taille} caractères "
         f"avec le nom par défaut, 2.15 : {TAILLE_2_15})")
import jarvis_assistants as A
remise()
verifier(cons in A.consigne(), "les autres assistants (Gemini, Groq…) la reçoivent pour un adulte")
remise(enfant=True)
verifier(cons not in A.consigne(), "… mais pas pour un enfant")
remise()
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
