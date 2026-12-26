# -*- coding: utf-8 -*-
"""JARVIS 2.23 - les souvenirs dans les mots de tous les jours (problèmes n° 102, 143, 154, 197, 212, 245, 266, 363).

Avant les autres commandes (avant) :
  - « retiens que mon rendez-vous est mardi à 14 h » : la mémoire répond la première, pas l'agenda ni la météo ;
  - « mon chat s'appelle Félix maintenant » : le souvenir qui commence pareil est corrigé ;
  - « oublie où est ma voiture », « oublie le gratin dauphinois » : le souvenir est relu, puis effacé après un « oui » ;
  - « où habite ma tante Odette ? » : la réponse est cherchée dans les souvenirs, par ses mots importants.
Une question privée sans souvenir (« où sont mes clés ? ») ne part jamais sur Google (prive).
Tout reste sur ce PC. Rien n'est inventé : la réponse est un souvenir, tel qu'il a été dit."""
import os
import re
import time
import unicodedata

VIDES = set("""a ai as au aux avec c ce ces cest cette comment d dans de des dis dit donne du elle elles en es est et etait fait faire il ils j je l la le les leur lui m ma me mes moi mon n ne nos
notre nous on ont ou par pas peux pour qu quand que quel quelle quelles quels qui quoi rappelle s sa sais sait savoir se ses son sont sur t ta te tes toi ton tu un une va vas vont vos votre vous y
retenu souviens connais appelle appellent nom prenom chose choses trouve trouver range rangee rangees mis mise jarvis redis combien deja""".split())
_GENERAL = re.compile(r"\b(?:recette|definition|signifie|veut dire|c'est quoi (?:un|une|des)|capitale|histoire|prix|coute|meteo|temps fait|cherche|google|un|une|des)\b")
_PERSO = re.compile(r"\b(?:ma|mon|mes|notre|nos|j'ai|je|sais sur|te souviens|te rappelles)\b")
_QUESTION = re.compile(r"^(?:et )?(?:ou |ou'|qui |que |quoi |quel|quand |a quelle |a qui |chez qui |c'est (?:quoi|quand|qui|ou) |comment s'appel|qu'est-ce que tu sais|(?:est-ce que )?tu (?:te souviens|te rappelles|sais|connais) |"
                       r"(?:re)?dis-moi (?:ou|qui|quel|quand|comment|le |la |les |mon |ma )|rappelle-moi (?:ou|qui|quel|quand|comment|le (?:code|nom|prenom|numero)|la (?:couleur|date|taille|marque)|l'(?:adresse|anniversaire)))")
_AUTRE = re.compile(r"\b(?:rappels?|minuteurs?|reveils?|alarmes?|agenda|liste|notes?|heure est|jour (?:est|sommes)|volume|musique|chanson|fenetres?|onglets?|fichiers?|dossiers?|logiciels?|programmes?|version|adresse ip|"
                    r"ip|mails?|routines?|profils?|regles?|decisions?|processeur|memoire vive|disque|batterie|ecran|souris|clavier)\b")
_AIDE = re.compile(r"\b(?:comment (?:reparer|nettoyer|soigner|enlever|faire|savoir|changer|accelerer)|pourquoi|que faire|est-ce normal|c'est quoi un|quel est le prix)\b")
_PRIVE = re.compile(r"^(?:tu sais |dis-moi |est-ce que tu sais |tu te souviens )?(?:(?:ou|quand|comment|a quelle heure|qui|quel(?:le)?s?|c'est quoi|c'est quand|quel age)\b.{0,40}?)"
                    r"\b(?:mon|ma|mes|notre|nos|j'ai (?:range|mis|pose|gare|laisse|cache))\b")
_WEB = re.compile(r"\b(?:mon (?:ordinateur|ordi|pc|telephone|adresse ip)|mes (?:mails?|messages?|photos)|google|internet|cherche)\b")
_RETIENS = re.compile(r"^\W*(?:jarvis\W+)?(?:retiens|retenez|souviens-toi|souvenez-vous|n'oublie pas|n'oubliez pas|m[ée]morise|m[ée]morisez)\s+(?:bien\s+)?(?:qu(?:e |')|pour tout le monde qu(?:e |'))(?P<x>.+)$", re.I)
_CODES = re.compile(r"\b(?:mot de passe|code (?:secret|pin|de carte|de ma carte)|numero de (?:carte|securite sociale)|carte (?:bleue|bancaire))\b")
_MAINTENANT = re.compile(r"^(?:non\W+|en fait\W+|finalement\W+)?(?P<x>(?:mon|ma|mes|notre|nos) .+?)(?: maintenant| desormais| a present)$")
_DEJA_DIT = re.compile(r"\b(?:dit|raconte|confie|parle)s? (?:sur|de|du|des|a propos|au sujet)\b")      # « ce que je t'ai dit sur… » : jarvis_eventail
_VERBE = re.compile(r"\b(?:s'appellent|s'appelle|est|sont|habite|habitent|travaille|travaillent|a|ont|va|vont)\b")
_OUBLIE = re.compile(r"^(?:tu peux )?(?:oublie|oublier|efface|supprime)(?: le souvenir)? (?P<x>(?:ou |quand |comment |le |la |les |l'|mon |ma |mes |de |du |sur |que ).{3,80})$")
_PAS_OUBLIE = re.compile(r"\b(?:ca|cela|tout|demande|conversation|historique|recherche|fichier|dossier|page|texte|mot|ligne|phrase|corbeille|cache|ce que)\b")
SENSIBLE = re.compile(r"\b(?:malade|maladie|allergi\w+|traitement|medicament\w*|ordonnance|diabet\w+|enceinte|depress\w+|operation|opere\w*|hopital|cancer|tension|"       # santé
                      r"salaire|gagne \d+|dettes?|credit|decouvert|compte en banque|economies|"                                                                      # argent
                      r"mot de passe|code|digicode|identifiant|cadeaux?|surprise|pour l'anniversaire de)\b")


def simple(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'").replace("œ", "oe")) if not unicodedata.combining(c)).strip(" ?.!,;:")


def _racine(m):
    for f in ("ent", "ees", "ee", "es", "s", "x", "e"):
        if m.endswith(f) and len(m) - len(f) >= 3:
            return m[:-len(f)]
    return m


def mots(t):
    return {_racine(m) for m in re.findall(r"[a-z0-9]+", simple(t)) if m not in VIDES and (len(m) > 1 or m.isdigit())}


def _faits():
    import jarvis_memoire as M
    return M.faits()


def chercher(question, seuil=None):
    """Les souvenirs qui contiennent presque tous les mots importants de la question (jamais « à peu près »)."""
    s, k = simple(question), mots(question)
    if not k or (_GENERAL.search(s) and not _PERSO.search(s)):
        return []
    notes = [(len(k & mots(f)) / len(k), f) for f in _faits()]
    haut = max((n for n, _ in notes), default=0)
    if haut < (seuil or (0.6 if _PERSO.search(s) else 0.75)):
        return []
    # « mon frère » ne répond pas avec un souvenir sur « ma sœur » : avec deux mots, il faut les deux
    if len(k) == 2 and haut < 1:
        return []
    return [f for n, f in notes if n == haut]


_TU = ((r"\bj'ai\b", "tu as"), (r"\bje suis\b", "tu es"), (r"\bj'aime\b", "tu aimes"), (r"\bj'habite\b", "tu habites"), (r"\bje m'appelle\b", "tu t'appelles"), (r"\bj'adore\b", "tu adores"),
       (r"\bje pr[ée]f[èe]re\b", "tu préfères"), (r"\bje travaille\b", "tu travailles"), (r"\bje vais\b", "tu vas"), (r"\bje fais\b", "tu fais"), (r"\bje prends\b", "tu prends"), (r"\bje d[ée]teste\b", "tu détestes"),
       (r"\bje n'aime\b", "tu n'aimes"), (r"\bje mets\b", "tu mets"), (r"\bje mange\b", "tu manges"), (r"\bje pars\b", "tu pars"))


def a_dire(fait):
    """Le souvenir redit à la personne ; dès qu'une transformation serait douteuse, ses propres mots entre guillemets."""
    import jarvis_memoire as M
    t = str(fait)
    if not re.search(r"\b(?:je|me|moi|nous|nos|notre)\b|\b[jm]'", t.replace("’", "'"), re.I):
        r = M.a_dire([t])[0]
        return r[:1].upper() + r[1:]
    r = t.replace("’", "'")
    for a, b in _TU:
        r = re.sub(a, b, r, flags=re.I)
    if re.search(r"\b(?:je|me|moi|nous|nos|notre)\b|\b[jm]'", r, re.I):
        return f"Voici ce qui m'a été dit : « {t} »"
    r = re.sub(r"\b([Mm])(on|a|es)\b", lambda m: ("T" if m[1] == "M" else "t") + m[2], r)
    return r[:1].upper() + r[1:]


def prive(question):
    """Vrai si la question parle des affaires ou des proches de la personne : jamais proposée à Google."""
    q = simple(question)
    return bool((_PRIVE.search(q) or re.search(r"^ou est-ce que j'ai (?:range|mis|pose|gare|laisse)\b", q)) and not _AIDE.search(q) and not _WEB.search(q))


def pas_retenu(question):
    m = re.search(r"\b((?:mon|ma|mes|notre|nos) [\w'’-]+(?: [\w'’-]+)?)\W*$", str(question), re.I)
    quoi = m[1].lower() if m and not re.search(r"\b(?:est|sont|a|s'appelle)\b", m[1], re.I) else "mes clés"
    est = "sont" if quoi.startswith(("mes ", "nos ")) else "est"
    return f"Je ne le sais pas : ça ne m'a pas encore été dit. Dis-moi par exemple « retiens que {quoi} {est}… », et je m'en souviendrai."


def avant(texte, demander=None, invite=False):
    """La réponse de la mémoire, ou None. Appelée une fois par demande, avant les commandes habituelles."""
    if invite:
        return None
    import jarvis_memoire as M
    t = str(texte or "").replace("’", "'").strip()
    s = simple(re.sub(r"^\W*jarvis\W+", "", t, flags=re.I))
    m = _RETIENS.match(t)
    if m and not M.est_a_faire(m["x"]) and not _CODES.search(simple(m["x"])) and not re.search(r"\b(?:site|page|adresse) \S+\.\w{2,}|musique preferee", simple(m["x"])):
        r = None if M._enfant() else _nouvel_endroit(m["x"].strip(" .!?"), M)
        if r:
            return r
        r = M.commande(t)
        if r and r[0] == "dire":
            _dernier.update(fait=m["x"].strip(" .!?"), quand=time.monotonic())
        return r[1] if r and r[0] == "dire" else None
    m = _MAINTENANT.match(s)
    if m:
        r = _corriger(t, M)
        if r:
            return r
    m = _CORRIGE.match(s)
    if m and not M._enfant():
        r = _corriger_dernier(t, M)
        if r:
            return r
    m = _OUBLIE.match(s)
    if m and demander and not _PAS_OUBLIE.search(m["x"]) and not _AUTRE.search(m["x"]):
        if m["x"].startswith("que ") or M._OUBLIER_SUJET.match(t) or M._OUBLIER_OU.match(t):
            r = M.commande(t)
            if r and r[0] == "dire" and "est oublié" in r[1]:
                return r[1]
        trouves = chercher(m["x"], 0.99)
        if len(trouves) == 1:
            fait = trouves[0]
            if M._enfant():
                return None                                     # la commande habituelle protège les souvenirs des adultes

            def effacer():
                r = M.oublier_exact(fait)
                return "C'est oublié." if r else "Je n'ai pas pu l'effacer : le fichier de ma mémoire est inaccessible sur ce PC."
            demander(effacer)
            return f"J'ai retenu ceci : « {fait} ». Je l'oublie ? Dis oui pour confirmer."
        if len(trouves) > 1:
            return f"J'ai {len(trouves)} souvenirs là-dessus : " + " ; ".join(trouves[:5]) + f". Dis-moi lequel, par exemple : oublie que {trouves[0]}."
    if _QUESTION.match(s) and not _DEJA_DIT.search(s) and not _AUTRE.search(s) and not _AIDE.search(s):
        trouves = chercher(s)
        if trouves:
            return " ".join(a_dire(f).rstrip(".") + "." for f in trouves[-3:])
    return None


_CORRIGE = re.compile(r"^(?:(?:non|corrige|en fait|finalement|je corrige|erreur)\W+)+(?:elle|il|elles|ils|c')(?:\W|$)")
_dernier = {"fait": "", "quand": 0.0}


_ENDROIT = re.compile(r"^(?P<qui>(?:mon|ma|mes|notre|nos|le|la|les|l') ?[\w' -]{2,40}?) (?:est|sont|se trouve|se trouvent)(?: (?:bien |maintenant )?(?:garee?s?|rangee?s?|cachee?s?|posee?s?|stationnee?s?))? "
                      r"(?:au|aux|a|dans|sur|sous|chez|derriere|devant|pres|dehors|en haut|en bas|cote|rue|place|niveau|avenue)\b")


def _nouvel_endroit(fait, M):
    """« ma voiture est garée au parking nord » alors qu'elle était notée « au nord » : le nouvel endroit remplace l'ancien."""
    m = _ENDROIT.match(simple(fait))
    if not m or re.search(r"\b(?:ne|n'|pas|plus|jamais|aussi|souvent|parfois|toujours|tous les)\b", simple(fait)):
        return None
    anciens = [f for f in M.faits(miens=True) if simple(f) != simple(fait)
               and (x := _ENDROIT.match(simple(f))) and x["qui"] == m["qui"]]
    if not anciens:
        return None
    with M._verrou:
        d = M._charger()
        i = next((i for i, f in enumerate(d["faits"]) if f["texte"] == anciens[-1]), None)
        ancien = M._retirer(d, i, fait) if i is not None else None
    if not ancien:
        return None
    for f in anciens[:-1]:
        M.oublier_exact(f)
    _dernier.update(fait=fait, quand=time.monotonic())
    return f"C'est retenu : {a_dire(fait)[0].lower() + a_dire(fait)[1:]}. J'oublie l'ancien endroit."


def a_redire(fait):
    """« mon chat s'appelle Caramel » redit à la personne : « ton chat s'appelle Caramel », au milieu d'une phrase."""
    dit = str(a_dire(fait) or fait).strip().rstrip(".")
    if dit.startswith("Voici ce qui m'a été dit"):
        return f"« {fait} »"
    return dit[:1].lower() + dit[1:] if str(fait)[:1].islower() else dit


def _corriger_dernier(t, M):
    """« Retiens que ma voiture est au nord » puis « corrige, elle est au sud » : seulement dans les deux minutes, et le même verbe."""
    if not _dernier["fait"] or time.monotonic() - _dernier["quand"] > 120:
        return None
    suite = re.sub(r"(?i)^\W*(?:jarvis\W+)?(?:(?:non|corrige|en fait|finalement|je corrige|erreur)\W+)+(?:elles?|ils?|c)\W*", "", t).strip(" .!?")
    fait = next((f for f in M.faits(miens=True) if simple(f) == simple(_dernier["fait"])), None)
    m = re.match(r"(?i)(s'appellent|s'appelle|est|sont|habite|habitent|travaille|travaillent|a|ont|va|vont)\s+(.{2,})$", suite)
    v = re.search(r"(?i)\s" + re.escape(m[1]) + r"\s", fait) if fait and m else None
    if not v or v.start() < 3:
        return None
    nouveau = fait[:v.start()] + " " + suite
    if simple(nouveau) == simple(fait):
        return "Je l'avais déjà retenu."
    with M._verrou:
        d = M._charger()
        i = next((i for i, f in enumerate(d["faits"]) if f["texte"] == fait), None)
        ancien = M._retirer(d, i, nouveau) if i is not None else None
    if ancien:
        _dernier.update(fait=nouveau, quand=time.monotonic())
        return f"C'est corrigé : {a_redire(nouveau)}."
    return "Je n'ai pas pu l'enregistrer : le fichier de ma mémoire est inaccessible sur ce PC."


def _corriger(t, M):
    """« mon chat s'appelle Félix maintenant » : le souvenir qui commence pareil (même sujet, même verbe) prend la nouvelle valeur."""
    nouveau = re.sub(r"(?i)^\W*(?:jarvis\W+)?(?:(?:non|en fait|finalement)\W+)?", "", t)
    nouveau = re.sub(r"(?i)\s+(?:maintenant|d[ée]sormais|[àa] pr[ée]sent)\W*$", "", nouveau).strip()
    v = _VERBE.search(simple(nouveau))
    if not v or v.start() < 5:
        return None
    debut = simple(nouveau)[:v.end()]
    memes = [f for f in M.faits(miens=True) if simple(f).startswith(debut + " ")]
    if len(memes) != 1:
        return None
    if simple(memes[0]) == simple(nouveau):
        return "Je l'avais déjà retenu."
    with M._verrou:
        d = M._charger()
        i = next((i for i, f in enumerate(d["faits"]) if f["texte"] == memes[0]), None)
        ancien = M._retirer(d, i, nouveau) if i is not None else None
    return f"C'est corrigé : {a_redire(nouveau)}." if ancien else "Je n'ai pas pu l'enregistrer : le fichier de ma mémoire est inaccessible sur ce PC."


# ---------- Partagé ou gardé pour soi (décision de Tonynio, 25/12/2026) ----------

def plusieurs():
    try:
        import jarvis_profils
        return bool(jarvis_profils._lire())
    except Exception:
        return False


def garder_pour_soi(texte):
    """Santé, argent, mots de passe, codes, cadeaux et surprises : pour la personne seule, quand il y a plusieurs profils."""
    return plusieurs() and bool(SENSIBLE.search(simple(texte)))


def avertir_partage():
    """La première fois seulement : ce souvenir peut être redit aux autres personnes de la maison."""
    try:
        import jarvis_config
        temoin = jarvis_config.chemin("souvenirs_partage.flag")
        if not plusieurs() or os.path.exists(temoin):
            return ""
        with open(temoin, "w", encoding="utf-8") as f:
            f.write("dit")
        return " Les autres personnes de la maison pourront aussi me le demander ; pour le garder pour toi, dis « retiens en secret que »."
    except Exception as erreur:
        print("Souvenirs partagés :", type(erreur).__name__)
        return ""
