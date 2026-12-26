# -*- coding: utf-8 -*-
"""2.23, lot 18 : tu et vous (n° 3, 34, 187, 267). Phrases inventées, bac à sable."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_vouvoyer as V, jarvis_caractere as K, jarvis_personnalite as P, jarvis_accueil as A, jarvis_pratique as PR
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
for t, a in [("Entre le jeudi premier janvier 2026 et le dimanche premier mars, il y a 59 jours.", None), ("Tu n'as pas de routine. Crée-en une d'abord.", "Vous n'avez pas de routine. Créez-en une d'abord."),
             ("C'est une action que je ne mets pas dans une routine : elle éteint, supprime, envoie, installe ou touche à tes secrets.", "C'est une action que je ne mets pas dans une routine : elle éteint, supprime, envoie, installe ou touche à vos secrets."),
             ("Je n'ai pas compris, redemande-moi ça.", "Je n'ai pas compris, redemandez-moi ça."), ("Dis oui pour confirmer, non pour annuler.", "Dites oui pour confirmer, non pour annuler."), ("Clique sur la vidéo, puis redis-moi « plein écran ».", "Cliquez sur la vidéo, puis redites-moi « plein écran »."),
             ("Windows ouvre la page, et ferme l'ancienne. Regarde ton écran.", "Windows ouvre la page, et ferme l'ancienne. Regardez votre écran."), ("Vérifie le nom, ou installe-le d'abord.", "Vérifiez le nom, ou installez-le d'abord."), ("Si tu veux, je lance la musique et coupe le son des alertes.", "Si vous voulez, je lance la musique et coupe le son des alertes."),
             ("Attends un peu et réessaie.", "Attendez un peu et réessayez."), ("Il fait froid : prends ton manteau.", "Il fait froid : prenez votre manteau."), ("C'est fait.", None), ("Je n'ai rien fermé. Mets cet onglet devant, puis dis « ferme l'onglet ».", "Je n'ai rien fermé. Mettez cet onglet devant, puis dites « ferme l'onglet »."),
             ("Pour te connecter, entre toi-même ton identifiant.", "Pour vous connecter, entrez vous-même votre identifiant."), ("D'accord, j'attends. Redemande-le-moi quand tu veux que je le fasse.", "D'accord, j'attends. Redemandez-le-moi quand vous voulez que je le fasse."),
             ("Mets d'abord le navigateur au premier plan, puis redemande-le-moi.", "Mettez d'abord le navigateur au premier plan, puis redemandez-le-moi.")]:
    x = V.vouvoyer(t); v(x == (a or t), f"« {t[:70]} »", x)
PR._ecrire_listes({"courses": ["regarde les promos", "lait"], "ton cadeau": ["prends tes gants"]})
x = V.vouvoyer("Sur ta liste de courses : regarde les promos, lait."); v(x == "Sur votre liste de courses : regarde les promos, lait.", "les mots de la liste ne changent pas", x)
x = V.vouvoyer("J'ai lu « prends tes gants », dis oui."); v("prends tes gants" in x and "dites oui" in x, "ce qui est cité non plus", x)
x = V.vouvoyer("Dis-moi : prends tes gants. Ensuite, ferme ta porte."); v(V._B not in x, "aucune marque invisible ne reste", repr(x))
g, h = P.reglages, A._lire
try:
    P.reglages = lambda ident=None: {}; A._lire = lambda: {"vous": False}; v(K.vouvoie() is False, "« tutoie » choisi à l'installation : tu")
    A._lire = lambda: {"vous": True}; v(K.vouvoie() is True, "« vouvoie » choisi à l'installation : vous")
    P.reglages = lambda ident=None: {"vous": False} if ident == "" else {}; v(K.vouvoie() is False, "nouveau profil : comme le foyer")
    P.reglages = lambda ident=None: {"vous": True} if ident is None else {"vous": False}; v(K.vouvoie() is True, "choix personnel : le plus fort")
finally: P.reglages, A._lire = g, h
import jarvis_nature as N
v(N.enonce_sans_ordre("demande-moi avant d'installer") is None, "« demande-moi avant d'installer » : une permission, comme avant", N.enonce_sans_ordre("demande-moi avant d'installer"))
v("attends" in str(N.enonce_sans_ordre("attends mon autorisation avant d'ouvrir Chrome")), "« attends mon autorisation… » : inchangé")
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
