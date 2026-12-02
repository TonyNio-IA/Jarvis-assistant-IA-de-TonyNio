# -*- coding: utf-8 -*-
"""Essai du titre (« Monsieur ») : beaucoup moins souvent, et « arrête de m'appeler monsieur » compris sous toutes ses
formes (vues dans les rapports ou imaginées). Dans le bac à sable : rien n'est écrit dans les fichiers de Jarvis.
    python essais\\essai_titre_monsieur.py"""
import contextlib, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
os.environ.pop("JARVIS_STYLE_ESSAI", None)       # la suite lance les essais en style « naturel » : ici, le majordome
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_caractere as K
import jarvis_personnalite as P
ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    if cond:
        ok += 1
    else:
        ko += 1
        print("NON", nom, "->", detail)


def dire(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")


def remettre():
    # 2.0 : par défaut, Jarvis dit le PRÉNOM ; ces essais partent d'un utilisateur qui a CHOISI « Monsieur »
    P._regler(titre="Monsieur", vous=None)
    K._depuis_titre[0] = K.ECART_TITRE


import jarvis_config
P._regler(titre=None, vous=None)
verif("2.0 : titre par défaut = le prénom (plus « Monsieur »)", K.titre() == (jarvis_config.PRENOM or ""), K.titre())
_garde = jarvis_config.PRENOM
jarvis_config.PRENOM = ""
verif("2.0 : sans prénom, aucun titre", K.titre() == "", K.titre())
_h = [K.habiller("C'est fait.") for _ in range(8)]
verif("2.0 : sans prénom, phrases propres et sans titre", all(not re.search(r",\s*[.!?]|^,|,$|Monsieur|Madame", s) for s in _h), _h)
jarvis_config.PRENOM = _garde


PETITES = ["C'est fait.", "J'ouvre Chrome.", "Il est 8 h.", "D'accord.", "C'est noté.", "Je lance la musique.",
           "Je ferme Chrome.", "Avec plaisir.", "Je n'ai rien trouvé.", "Le volume est à 40 %."] * 6

# ---------- 1. « Monsieur » beaucoup moins souvent ----------
remettre()
verif("titre choisi : Monsieur", K.titre() == "Monsieur", K.titre())
sorties = [K.habiller(x) for x in PETITES]
avec = [i for i, s in enumerate(sorties) if "Monsieur" in s]
verif("au plus une réponse sur quatre avec « Monsieur »", len(avec) <= len(PETITES) // 4 + 1, f"{len(avec)} / {len(PETITES)}")
verif("jamais deux réponses proches avec « Monsieur »", all(b_ - a >= K.ECART_TITRE + 1 for a, b_ in zip(avec, avec[1:])), avec)
verif("le titre revient quand même de temps en temps", len(avec) >= 3, len(avec))
for s in sorties:
    verif("phrase propre sans le titre", not re.search(r"^,|,\s*[.,!?]|\s,|,,|^\s*[a-zé]", s), s)
for avant, apres in (("Bien entendu, Monsieur. J'ouvre Chrome.", "Bien entendu. J'ouvre Chrome."),
                     ("Monsieur, il est 8 h.", "Il est 8 h."), ("Il est 8 h, Monsieur.", "Il est 8 h."),
                     ("Hélas, Monsieur, je n'ai rien trouvé.", "Hélas, je n'ai rien trouvé."),
                     ("Monsieur, vous voulez vraiment éteindre ? Dites oui pour confirmer.",
                      "Vous voulez vraiment éteindre ? Dites oui pour confirmer.")):
    verif(f"sans_titre « {avant} »", K.sans_titre(avant, "Monsieur") == apres, K.sans_titre(avant, "Monsieur"))
verif("consigne de Claude : rarement", "rarement" in K.consigne("claude"))

# ---------- 2. « arrête de m'appeler monsieur », sous toutes ses formes ----------
STOP = ["Arrête de m'appeler monsieur.", "Jarvis, je voudrais bien que tu arrête de m'appeler monsieur.",
        "Tu as entendu ma requête de ne plus m'appeler monsieur ?", "ne m'appelle plus monsieur", "ne m'appelle pas monsieur",
        "arrête de dire monsieur", "arrête de dire monsieur tout le temps", "tu dis trop monsieur", "dis moins monsieur",
        "arrête avec les monsieur", "plus de monsieur", "pas de monsieur s'il te plaît", "je ne veux plus que tu m'appelles monsieur",
        "je ne suis pas un monsieur", "pourquoi tu continues à m'appeler monsieur", "de m'appeler monsieur",
        "cesse de m'appeler monsieur", "stop avec les monsieur", "arrête de me dire monsieur", "ne me dis plus monsieur",
        "je veux pas que tu m'appelles monsieur", "arrête de m'appeler comme ça", "ne m'appelle plus comme ça"]
for p in STOP:
    remettre()
    r = dire(p)
    verif(f"« {p} » : plus de titre", K.titre() == "", f"titre={K.titre()!r} ; réponse={r!r}")
    verif(f"« {p} » : réponse claire", "ne vous appelle plus" in r and "Comme ça" not in r, r)
    sorties = [K.habiller(x) for x in PETITES[:20]]
    verif(f"« {p} » : plus aucun Monsieur ensuite", not any("Monsieur" in s for s in sorties), [s for s in sorties if "Monsieur" in s][:2])
    verif(f"« {p} » : propre ensuite", all(not re.search(r"^,|,\s*[.,!?]|,,", s) for s in sorties), sorties[:3])
remettre()
dire("arrête de m'appeler monsieur")
cons = K.consigne("claude")
verif("Claude est prévenu : aucun titre", "n'en utilise jamais" in cons and "Bien entendu, Monsieur" not in cons, cons[-400:])
verif("« comment tu m'appelles » : aucun titre", "aucun titre" in dire("comment tu m'appelles"))
verif("« quel est ton style » : aucun titre", "aucun titre" in dire("quel est ton style"))

# ---------- 3. un autre nom, dans la même phrase ou après ----------
remettre()
r = dire("Non, par contre ce que je voudrais c'est que t'arrête de m'appeler monsieur mais que tu m'appelles Paul.")
verif("« …mais que tu m'appelles Paul »", K.titre() == "Paul", (K.titre(), r))
remettre()
r = dire("arrête de m'appeler monsieur, appelle-moi plutôt Camille")
verif("« …appelle-moi plutôt Camille »", K.titre() == "Camille", (K.titre(), r))
remettre()
dire("appelle-moi Paul")
verif("« appelle-moi Paul »", K.titre() == "Paul", K.titre())
r = dire("arrête de m'appeler Paul")
verif("« arrête de m'appeler Paul » : plus de titre", K.titre() == "", (K.titre(), r))
remettre()
r = dire("appelle-moi par mon prénom")
verif("« appelle-moi par mon prénom » : jamais « Par mon prénom »", "Par mon prénom" not in r and K.titre().lower() != "par mon prénom",
      (K.titre(), r))
remettre()
r = dire("je suis une femme")
verif("« je suis une femme » : Madame", K.titre() == "Madame", (K.titre(), r))
remettre()
dire("arrête de m'appeler monsieur")
dire("appelle-moi Monsieur")
verif("on peut revenir à « Monsieur »", K.titre() == "Monsieur", K.titre())

# ---------- 4. ce qui ne touche PAS au titre ----------
for p in ("le monsieur de la météo a dit qu'il pleut", "un monsieur a sonné à la porte", "comment dit-on monsieur en anglais",
          "monsieur propre", "qui est monsieur Bean", "ouvre le dossier musique", "plus de lumière", "arrête la musique",
          "pas de souci", "je suis une grande fan de Daft Punk"):
    remettre()
    dire(p)
    verif(f"« {p} » : titre inchangé", K.titre() == "Monsieur", K.titre())
remettre()
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
