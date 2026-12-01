# -*- coding: utf-8 -*-
"""
JARVIS - un nom d'appel de plus, pour tout le PC (1.85, décidé avec Tonynio le 01/12/2026).

« Jarvis » reste TOUJOURS actif. On peut en plus choisir UN seul autre nom (« Friday »), le même pour tout le PC et tous les
profils. « Jarvis, appelle-toi Friday » : Jarvis te fait dire le nom dix fois, une fois à la fois, et retient comment le
micro l'entend (le micro comprend souvent un mot inventé de plusieurs façons). Puis un test de contrôle : tu dis le nom,
Jarvis confirme qu'il t'a reconnu. Rien ne quitte le PC.
« Jarvis, quel est ton autre nom ? », « Jarvis, reviens à ton seul nom » (efface le nom perso).
"""
import json
import os
import re
import time
import unicodedata

import jarvis_config

FICHIER = jarvis_config.chemin("nom_appel.json")
NB_PRONONCIATIONS = 10
MAX_ESSAIS_TEST = 3
DELAI_INACTIVITE_S = 300
INTERDITS = {"jarvis", "oui", "non", "stop", "merci", "bonjour", "bonsoir", "salut", "allo", "ordinateur", "ecoute", "ecoutez",
             "annule", "arrete", "pause", "plus", "moins", "alexa", "siri", "google", "claude", "maison", "bravo", "super",
             "ok", "okay", "voila", "alors", "dis", "dit", "hey", "hello"}
COMMUNS = {"avec", "dans", "pour", "vous", "nous", "cette", "comme", "mais", "tout", "fait", "plus", "bien", "tres", "merci",
           "bonjour", "salut", "oui", "non", "que", "qui", "les", "des", "une", "est", "pas", "sur", "par", "ils", "elle", "elles",
           "mon", "ton", "son", "mes", "tes", "ses", "aux", "ces", "ont", "sont", "tous", "toute", "rien", "alors", "donc", "puis",
           "quoi", "quand", "ou", "et", "il", "je", "tu", "on", "le", "la", "un", "de", "du", "en", "au", "ce", "se", "me", "te"}

_etat = {"phase": "", "nom": "", "recus": [], "essais": 0, "quand": 0.0}   # phase : "" | "apprend" | "test"
_cache = {"mtime": None, "data": {"nom": "", "variantes": []}}


def normaliser(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^0-9a-z]+", " ", t).strip()


def _lire():
    try:
        m = os.path.getmtime(FICHIER)
    except OSError:
        return {"nom": "", "variantes": []}
    if _cache["mtime"] != m:
        try:
            with open(FICHIER, encoding="utf-8") as f:
                d = json.load(f)
            nom = normaliser(d.get("nom"))
            _cache["data"] = {"nom": nom, "variantes": [v for v in (normaliser(x) for x in d.get("variantes", [])) if v]} if nom else \
                {"nom": "", "variantes": []}
        except (OSError, ValueError, AttributeError):
            _cache["data"] = {"nom": "", "variantes": []}
        _cache["mtime"] = m
    return _cache["data"]


def _ecrire(nom, variantes):
    donnees = {"nom": nom, "variantes": variantes}
    provisoire = FICHIER + ".tmp"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
    os.replace(provisoire, FICHIER)
    _cache["mtime"] = None


def nom():
    """L'autre nom d'appel (« friday »), ou '' s'il n'y en a pas."""
    return _lire()["nom"]


def formes():
    """Toutes les façons d'entendre l'autre nom (le nom, puis les prononciations apprises)."""
    d = _lire()
    return ([d["nom"]] + [v for v in d["variantes"] if v != d["nom"]]) if d["nom"] else []


def motif():
    """Morceau d'expression régulière qui reconnaît « Jarvis » ou l'autre nom (pour Whisper, qui écrit le nom tel quel)."""
    autres = [re.escape(f) for f in formes() if " " not in f]
    return "(?:jarvis" + "".join("|" + a for a in autres) + ")"


def valide(texte):
    """(nom normalisé, '') si le nom convient, sinon ('', raison dite à voix haute)."""
    n = normaliser(texte)
    if not n or " " in n:
        return "", "Il me faut un seul mot comme nom d'appel."
    if not 3 <= len(n) <= 14 or not n.isalpha():
        return "", "Le nom doit faire entre trois et quatorze lettres, sans chiffre."
    if n in INTERDITS or n in COMMUNS:
        return "", f"« {n} » est un mot trop courant : je me réveillerais sans arrêt. Choisis un nom plus original."
    return n, ""


def _variante_possible(heard, nom_choisi):
    """Une façon dont le micro a entendu le nom : un ou deux mots, jamais un mot courant ni très court."""
    mots = normaliser(heard).split()
    while len(mots) > 1 and mots[0] in ("un", "une", "le", "la", "les", "l", "mon", "ma", "et", "eh", "ok", "euh", "hein") and " ".join(mots[1:]) == nom_choisi:
        mots = mots[1:]      # « un chef », « euh chef » : le micro a ajouté un petit mot devant le nom
    if not mots or len(mots) > 2:
        return ""
    if any(m in COMMUNS or m in INTERDITS or len(m) < 3 for m in mots) and normaliser(heard) != nom_choisi:
        return ""
    return " ".join(mots)


def adapter(phrase, resultat):
    """Remplace l'autre nom (et ses prononciations apprises) par « jarvis » dans ce que Vosk a entendu, pour que tout le reste
    de Jarvis fonctionne sans rien changer. Renvoie (phrase, resultat)."""
    fs = formes()
    if not fs:
        return phrase, resultat
    un, deux = {f for f in fs if " " not in f}, {f for f in fs if " " in f}
    mots = [str(w) for w in (resultat.get("result") and [x.get("word", "") for x in resultat["result"]] or str(phrase).split())]
    sortie, i, change = [], 0, False
    while i < len(mots):
        if i + 1 < len(mots) and normaliser(mots[i] + " " + mots[i + 1]) in deux:
            sortie.append("jarvis")
            i += 2
            change = True
        elif normaliser(mots[i]) in un:
            sortie.append("jarvis")
            i += 1
            change = True
        else:
            sortie.append(mots[i])
            i += 1
    if not change:
        return phrase, resultat
    nouvelle = " ".join(sortie)
    resultat = dict(resultat)
    resultat["text"] = nouvelle
    if resultat.get("result"):
        mots_vosk, k, j = resultat["result"], 0, 0
        nouveaux = []
        while j < len(mots_vosk):
            m = dict(mots_vosk[j])
            if j + 1 < len(mots_vosk) and normaliser(m.get("word", "") + " " + mots_vosk[j + 1].get("word", "")) in deux:
                m["word"], m["end"] = "jarvis", mots_vosk[j + 1].get("end", m.get("end"))
                j += 2
            else:
                if normaliser(m.get("word", "")) in un:
                    m["word"] = "jarvis"
                j += 1
            nouveaux.append(m)
        resultat["result"] = nouveaux
    return nouvelle, resultat


# ---------- apprentissage et test ----------

def apprentissage_en_cours():
    if _etat["phase"] and time.time() - _etat["quand"] > DELAI_INACTIVITE_S:
        _etat.update(phase="", nom="", recus=[], essais=0)
    return bool(_etat["phase"])


def _reste():
    return NB_PRONONCIATIONS - len(_etat["recus"])


def entendu(phrase):
    """Pendant l'apprentissage et le test : ce que Jarvis dit après avoir entendu `phrase` (ou None = rien à dire)."""
    if not apprentissage_en_cours():
        return None
    _etat["quand"] = time.time()
    n = normaliser(phrase)
    if not n:
        return None
    if re.search(r"\b(?:annule|arr[eê]te|stop|laisse tomber|oublie)\b", n) or n in ("annule", "arrete", "stop"):
        _etat.update(phase="", nom="", recus=[], essais=0)
        return "D'accord, j'arrête : je garde mes noms d'avant."
    if _etat["phase"] == "apprend":
        v = _variante_possible(phrase, _etat["nom"])
        if not v:
            return f"Je n'ai pas bien compris, redis juste « {_etat['nom']} »."
        _etat["recus"].append(v)
        if _reste() > 0:
            return f"Bien. Encore {_reste()}." if _reste() <= 3 or len(_etat["recus"]) % 3 == 0 else None
        distinctes = list(dict.fromkeys(_etat["recus"]))
        _ecrire(_etat["nom"], distinctes)
        _etat.update(phase="test", essais=0)
        return (f"J'ai fini, j'ai retenu {len(distinctes)} façon{'s' if len(distinctes) > 1 else ''} de t'entendre dire "
                f"{_etat['nom']}. Maintenant un test : dis juste {_etat['nom']}.")
    # phase test
    _etat["essais"] += 1
    if n.split() and any(f == n or f in n.split() or f == " ".join(n.split()[:2]) for f in formes()):
        _etat.update(phase="", nom="", recus=[], essais=0)
        return "Parfait, je t'ai bien reconnu. Tu peux m'appeler Jarvis ou par ce nom, partout sur le PC."
    if _etat["essais"] >= MAX_ESSAIS_TEST:
        _etat.update(phase="", nom="", recus=[], essais=0)
        return ("Je ne te reconnais pas bien avec ce nom : l'apprentissage est trop irrégulier. Je te propose d'en choisir "
                "un autre, plus facile à distinguer, dans les Réglages, rubrique Voix et son, partie Mot d'appel. "
                "En attendant, le nom est gardé et Jarvis marche toujours.")
    return f"Je n'ai pas reconnu. Redis juste {_etat['nom']}."


_CHANGER = re.compile(r"^\W*(?:jarvis\W+)?(?:appelle[- ]toi|change (?:ton|de) nom (?:en|pour|par)|je (?:veux|voudrais) (?:t'appeler|que tu t'appelles)|"
                      r"(?:ton|ton autre) nom(?: d'appel)?,? (?:c'est|sera|est)|ajoute (?:un autre|le) nom(?: d'appel)?)\s+(?P<nom>[\w'-]+)\W*$")
_RETIRER = re.compile(r"\b(?:reviens|retourne|reste)\b.{0,15}\b(?:seul nom|nom d'origine|jarvis (?:tout )?seul|nom d'avant)|"
                      r"\b(?:retire|enl[èe]ve|supprime|efface|oublie)\b.{0,15}\bautre nom\b")
_QUEL = re.compile(r"\b(?:quel|comment)\b.{0,20}\b(?:autre nom|nom d'appel)\b|\bton autre nom\b")
_REFAIRE = re.compile(r"\b(?:teste|v[ée]rifie|contr[ôo]le)\b.{0,20}\bnom d'appel\b")


def commande(t, enfant=False, invite=False):
    """La phrase à dire, ou None si ce n'est pas pour le nom d'appel."""
    bas = str(t or "").lower().replace("’", "'").strip()
    m = _CHANGER.match(bas)
    if m or _RETIRER.search(bas) or _REFAIRE.search(bas):
        if enfant or invite:
            return "Seul un adulte peut changer mon nom d'appel."
    if m:
        n, raison = valide(m.group("nom"))
        if not n:
            return raison
        _etat.update(phase="apprend", nom=n, recus=[], essais=0, quand=time.time())
        return (f"D'accord, tu pourras m'appeler {n} en plus de Jarvis, sur tout le PC. Je dois apprendre comment tu le dis : "
                f"dis {n}, une seule fois à chaque fois, {NB_PRONONCIATIONS} fois. Dis annule pour arrêter.")
    if _RETIRER.search(bas):
        if not nom():
            return "Je n'ai pas d'autre nom que Jarvis."
        ancien = nom()
        _ecrire("", [])
        return f"C'est fait, je ne réponds plus à {ancien}, seulement à Jarvis."
    if _REFAIRE.search(bas):
        if not nom():
            return "Je n'ai pas d'autre nom que Jarvis, rien à tester."
        _etat.update(phase="test", nom=nom(), recus=[], essais=0, quand=time.time())
        return f"D'accord, dis juste {nom()}."
    if _QUEL.search(bas):
        return (f"En plus de Jarvis, tu peux m'appeler {nom()}." if nom()
                else "Je ne réponds qu'à Jarvis. Dis « appelle-toi » suivi d'un nom pour m'en donner un autre.")
    return None


DEMANDE = jarvis_config.chemin("nom_appel_demande.json")
_dernier_controle = [0.0]


def effacer():
    """Efface l'autre nom d'appel (Jarvis reste toujours actif)."""
    _ecrire("", [])


def demander_depuis_reglages(texte, enfant=False, invite=False):
    """Appelé par la fenêtre des Réglages quand on valide le nom écrit à la main. Renvoie (ok, message).
    Le nom est déposé dans un petit fichier : Jarvis (qui écoute) le prend et lance l'apprentissage à la voix."""
    if enfant or invite:
        return False, "Seul un adulte peut changer mon nom d'appel."
    n, raison = valide(texte)
    if not n:
        return False, raison
    provisoire = DEMANDE + ".tmp"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump({"nom": n, "quand": time.time()}, f)
    os.replace(provisoire, DEMANDE)
    affiche = " ".join(str(texte).split()) or n
    return True, (f"D'accord : Jarvis va te demander de dire « {affiche} » à voix haute, {NB_PRONONCIATIONS} fois, "
                  "puis il fera un petit test. Il parle dans quelques secondes. Jarvis doit être lancé.")


def demande_reglages():
    """Appelé par la boucle d'écoute (toutes les 2 secondes au plus) : si les Réglages ont déposé un nom,
    lance l'apprentissage et renvoie la phrase à dire, sinon None."""
    maintenant = time.time()
    if maintenant - _dernier_controle[0] < 2:
        return None
    _dernier_controle[0] = maintenant
    if not os.path.exists(DEMANDE):
        return None
    try:
        with open(DEMANDE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    try:
        os.remove(DEMANDE)
    except OSError:
        return None
    if not isinstance(d, dict) or maintenant - float(d.get("quand", 0) or 0) > 600:
        return None
    n, _raison = valide(str(d.get("nom", "")))
    if n and apprentissage_en_cours() and _etat.get("nom") == n:
        return None          # validé deux fois (Entrée puis le bouton) : on ne recommence pas l'apprentissage
    return commande("appelle-toi " + str(d.get("nom", "")))


def se_presenter(texte):
    """Quand Jarvis parle de lui (« Je m'appelle Jarvis… ») : s'il a un nom perso, il le dit, et rappelle que Jarvis marche aussi."""
    autre = nom()
    if not autre or not isinstance(texte, str):
        return texte
    perso = autre[:1].upper() + autre[1:]
    texte = re.sub(r"\bJe m'appelle Jarvis\b", f"Je m'appelle {perso}, et aussi Jarvis", texte, count=1)
    return re.sub(r"\bJe suis Jarvis\b", f"Je suis {perso}, aussi appelé Jarvis", texte, count=1)
