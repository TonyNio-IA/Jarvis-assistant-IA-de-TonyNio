# -*- coding: utf-8 -*-
"""
JARVIS - permissions à plusieurs niveaux, historique des actions et retour en arrière (1.74).

Chaque famille d'actions dangereuses de Claude a un niveau, que l'utilisateur change à la voix :
  libre       Claude le fait sans demander (seul le journal le note) ;
  confirmer   Claude doit d'abord avoir l'accord de l'utilisateur (« oui, j'autorise » : 3 minutes d'autorisation) ;
  interdit    Claude ne le fait pas du tout.

Familles et niveau de départ :
  suppression   suppression en masse ou définitive de fichiers, formatage            confirmer
  systeme       registre, démarrage automatique, services, tâches planifiées          confirmer
  securite      antivirus, pare-feu, contrôle de compte utilisateur                   interdit
  envoi         envoi de mails ou de messages                                         confirmer
  installation  téléchargement et installation de logiciels                           confirmer

Le contrôle se fait dans le garde-fou de Claude (jarvis_garde_jeux.py, crochet PreToolUse) : il voit la commande AVANT
qu'elle parte. En cas d'erreur, la commande passe : ce contrôle ne doit jamais empêcher Jarvis de marcher.

Historique : historique_actions.db (SQLite, sur ce PC seulement) : ce que Claude a fait de risqué (ou s'est vu refuser) et
les actions locales de Jarvis (volume, luminosité, applications…). « Qu'est-ce que tu as fait ? » en lit la fin.
Retour en arrière : « annule ta dernière action » remet le volume, le son coupé ou la luminosité comme avant.
Les fichiers permissions.json et historique_actions.db sont personnels : jamais publiés, effacés à la désinstallation.
"""
import json
import os
import re
import sqlite3
import time
import unicodedata

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("permissions.json")
BASE = jarvis_config.chemin("historique_actions.db")
AUTORISATION_S = 180            # « oui, j'autorise » vaut trois minutes
REFUS_RECENT_S = 300            # « oui, j'autorise » ne vaut que juste après un refus
HISTORIQUE_MAX = 2000
ANNULATION_S = 3600             # un retour en arrière reste possible une heure (1.85)

NIVEAUX = ("libre", "confirmer", "interdit")

CATEGORIES = {
    "suppression": {"nom": "la suppression de fichiers en masse ou définitive", "court": "les suppressions", "fem": True, "defaut": "confirmer",
                    "motif": re.compile(
                        r"remove-item\b[^|;\n]*-recurse|remove-item\b[^|;\n]*\*|\brm\s+-\w*[rf]|\bdel\b[^|;\n]*\s/[sqf]\b|"
                        r"\brd\s+/s|\brmdir\s+/s|\bformat-volume\b|\bformat\s+[a-z]:|clear-recyclebin|"
                        r"\[io\.directory\]::delete\([^)]*true|shutil\.rmtree|\bcipher\s+/w", re.I)},
    "systeme": {"nom": "la modification du système (registre, démarrage, services, tâches planifiées)", "court": "les modifications du système", "fem": True,
                "defaut": "confirmer",
                "motif": re.compile(
                    r"\breg(?:\.exe)?\s+(?:add|delete|import|load)\b|set-itemproperty[^|;\n]*hk(?:lm|cu):|new-itemproperty[^|;\n]*hk(?:lm|cu):|"
                    r"\bbcdedit\b|schtasks(?:\.exe)?\s+/(?:create|delete|change)|register-scheduledtask|unregister-scheduledtask|"
                    r"\bsc(?:\.exe)?\s+(?:config|create|delete)\b|set-executionpolicy|(?:disable|enable)-windowsoptionalfeature|"
                    r"\bdiskpart\b|\bbootrec\b|\b(?:set|new|remove)-service\b|powercfg\s+/h(?:ibernate)?\s+off", re.I)},
    "securite": {"nom": "les réglages de sécurité (antivirus, pare-feu, contrôle de compte)", "court": "les réglages de sécurité", "fem": False,
                 "defaut": "interdit",
                 "motif": re.compile(
                     r"\b(?:set|add|remove)-mppreference\b|disable-realtimemonitoring|netsh\s+advfirewall\s+(?:set|add|delete|firewall)|"
                     r"\b(?:set|new|remove|disable)-netfirewall\w*|sc(?:\.exe)?\s+(?:stop|config)\s+windefend|enablelua|consentprompt", re.I)},
    "envoi": {"nom": "l'envoi de mails ou de messages", "court": "les envois de messages", "fem": False, "defaut": "confirmer",
              "motif": re.compile(r"send-mailmessage|smtpclient|outlook\.application|\.sendmail\(|smtplib|sendgrid|\bmsmtp\b", re.I)},
    "installation": {"nom": "le téléchargement et l'installation de logiciels", "court": "les installations", "fem": True, "defaut": "confirmer",
                     "motif": re.compile(
                         r"\bwinget(?:\.exe)?\s+(?:install|upgrade)|\bchoco(?:latey)?\s+(?:install|upgrade)|\bscoop\s+install|"
                         r"\bpip3?\s+install|python(?:\.exe)?\s+-m\s+pip\s+install|\bnpm\s+(?:i|install|add)\b|\bmsiexec\b|add-appxpackage|"
                         r"invoke-webrequest[^|;\n]*(?:\.(?:exe|msi|msix|zip)\b|-outfile)|invoke-restmethod[^|;\n]*\.(?:exe|msi)|"
                         r"start-bitstransfer|\bcurl(?:\.exe)?\s(?:[^|;\n]*\s)?(?:-o|--output)\b|\bwget\b|\.downloadfile\(|\biwr\s[^|;\n]*-outfile", re.I)},
}

# ---------- utilitaires ----------


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .!?")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _tv(tu, vous):
    return vous if _vous() else tu


def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    try:
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER, d, indent=1)
    except OSError as erreur:
        print("Permissions :", erreur)


# ---------- niveaux ----------


def niveau(categorie):
    n = (_lire().get("niveaux") or {}).get(categorie)
    return n if n in NIVEAUX else CATEGORIES[categorie]["defaut"]


def regler(categorie, nouveau):
    if categorie not in CATEGORIES or nouveau not in NIVEAUX:
        raise ValueError((categorie, nouveau))
    d = _lire()
    d.setdefault("niveaux", {})[categorie] = nouveau
    _ecrire(d)


def tous_les_niveaux():
    return {c: niveau(c) for c in CATEGORIES}


def classer(commande):
    """Les familles touchées par une commande (liste vide : rien de dangereux)."""
    commande = str(commande or "")
    return [c for c, v in CATEGORIES.items() if v["motif"].search(commande)]


def refus_documents_windows():
    """Les dossiers et historiques de Windows ne distinguent pas les profils Jarvis."""
    if _restreint():
        return "Je ne peux pas consulter les documents personnels de Windows dans ce profil."
    return None


def _restreint():
    """Mode enfant ou invité : personne ne peut autoriser une action protégée ni assouplir une permission.
    08/12/2026 (sécurité S1) : si la vérification plante, on fait comme si le mode était actif. Cela ne bloque que les
    actions protégées et l'assouplissement des permissions : le reste de Jarvis continue de marcher."""
    try:
        import jarvis_enfant
        import jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception as erreur:
        print("Permissions : vérification du mode enfant / invité impossible, par prudence on bloque :", repr(erreur)[:150])
        return True


def _verbes(commande):
    """Pour chaque famille touchée, les programmes concernés (« winget », « pip », « remove-item »...) :
    ce que « oui, j'autorise » couvre, et rien d'autre."""
    commande = str(commande or "")
    sortie = {}
    for c, v in CATEGORIES.items():
        mots = set()
        for m in v["motif"].finditer(commande):
            premier = re.match(r"[\[\w.\-]+", m.group(0).strip().lower())
            if premier:
                mots.add(re.sub(r"\.exe$", "", premier.group(0)))
        if mots:
            sortie[c] = sorted(mots)
    return sortie


# ---------- autorisations de trois minutes ----------


def autoriser(categorie, secondes=AUTORISATION_S, verbes=None):
    """Autorise une famille pendant trois minutes. Avec « verbes » : seulement pour ces programmes (l'action refusée)."""
    d = _lire()
    fin = time.time() + secondes
    d.setdefault("autorisations", {})[categorie] = {"jusqua": fin, "verbes": sorted(verbes)} if verbes else fin
    _ecrire(d)


def autorise(categorie, verbes=None):
    a = (_lire().get("autorisations") or {}).get(categorie, 0)
    if isinstance(a, dict):
        if float(a.get("jusqua", 0) or 0) <= time.time():
            return False
        permis = set(a.get("verbes") or [])
        return (not verbes) or (not permis) or set(verbes) <= permis
    try:
        return float(a or 0) > time.time()
    except (TypeError, ValueError):
        return False


def retirer_autorisations():
    d = _lire()
    d.pop("autorisations", None)
    d.pop("dernier_refus", None)
    _ecrire(d)


def annuler_installation():
    """Un nouveau sujet d'installation ou profil invalide tout accord ponctuel précédent."""
    d = _lire()
    refus = d.get("dernier_refus") or {}
    droits = d.get("autorisations") or {}
    suppression = False
    if refus.get("categorie") == "installation":
        del d["dernier_refus"]
        suppression = True
    if isinstance(droits.get("installation"), dict) and droits["installation"].get("empreinte"):
        del droits["installation"]
        suppression = True
    if suppression:
        _ecrire(d)


def _noter_refus(categorie, verbes=None, commande=None):
    d = _lire()
    refus = {"categorie": categorie, "ts": time.time(), "verbes": list(verbes or [])}
    d["dernier_refus"] = refus
    if categorie == "installation" and commande:
        refus["empreinte"] = _empreinte(commande)
        # Afficher seulement un nom de paquet, jamais la commande brute ni ses paramètres privés.
        paquet = re.search(r"\b(?:winget(?:\.exe)?|pip3?)\s+install\s+(?:--id[ =]+)?[\"']?([\w][\w.-]*)", commande, re.I)
        if paquet:
            refus["paquet"] = paquet[1][:90]
        droits = d.get("autorisations", {})
        if isinstance(droits.get(categorie), dict) and droits[categorie].get("empreinte"):
            droits.pop(categorie)
    _ecrire(d)


def refus_recent():
    r = _lire().get("dernier_refus") or {}
    if r.get("categorie") in CATEGORIES and 0 <= time.time() - float(r.get("ts", 0) or 0) < REFUS_RECENT_S:
        return r["categorie"]
    return None


# ---------- historique ----------

_SECRET = re.compile(r"(?i)\b(password|passwd|pwd|token|secret|apikey|api_key|key|cle|clé)\b(\s*[=:]\s*|\s+)\S+")


def _propre(texte, longueur=160):
    texte = _SECRET.sub(lambda m: m.group(1) + "=***", re.sub(r"\s+", " ", str(texte or "")).strip())
    texte = re.sub(r"\S+@\S+|\b[\w.+-]+\s+(?:arobase|arobas|arrobase)\s+\S+(?:\s+point\s+\w+)*", "[mail]", texte, flags=re.I)
    return texte[:longueur]


def _titulaire():
    """Même identité que les souvenirs. Aucune reprise si le profil est incertain."""
    try:
        import jarvis_profils
        if _restreint():
            return None
        ident = jarvis_profils.actif()
        if ident is None:
            return ("", "", BASE)
        if not isinstance(ident, str) or not re.fullmatch(r"[\w'-]+(?: [\w'-]+)*", ident) or ident.startswith("_"):
            return None
        racine = os.path.realpath(jarvis_profils.DOSSIER)
        dossier = os.path.join(racine, ident)
        chemin = os.path.join(dossier, "historique_actions.db")
        if not os.path.isdir(dossier) or os.path.realpath(chemin) != chemin:
            return None
        auteur = jarvis_profils.auteur_memoire(ident)
        if auteur and jarvis_profils.actif() == ident:
            return ident, auteur, chemin
    except Exception:
        pass
    return None


def session_historique():
    """Un échange ne peut traverser ni un changement de personne ni le mode invité."""
    session = _session
    titulaire = _titulaire()
    if titulaire and session is _session:
        return session, titulaire[:2]
    return None


def repere_echange(session, numero):
    """Repère différent à chaque tour, sans inscrire le nom du profil dans le journal."""
    import hashlib
    if not session:
        return ""
    return hashlib.sha256((numero + repr(session[1])).encode("utf-8")).hexdigest()


def _base(chemin):
    c = sqlite3.connect(chemin, timeout=5)
    c.execute("CREATE TABLE IF NOT EXISTS actions (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, source TEXT, categorie TEXT, "
              "resume TEXT, resultat TEXT)")
    return c


_historique_local = False      # vrai seulement dans le vrai Jarvis : les essais n'écrivent jamais dans l'historique réel


def activer_historique():
    global _historique_local
    _historique_local = True


def noter(source, categorie, resume, resultat="fait"):
    """Une ligne d'historique. Ne lève jamais d'erreur : l'historique ne doit rien empêcher.
    Les actions locales (source « local ») ne sont notées que si Jarvis a activé l'historique ; les refus de Claude
    (source « claude », écrits par le garde-fou) le sont toujours."""
    if source == "local" and not _historique_local:
        return
    try:
        titulaire = _titulaire()
        if titulaire is None:
            # Conserver la trace des refus du garde-fou, sans le texte privé de la session.
            if source != "claude" or resultat != "bloque":
                return
            resume = "action protégée refusée"
        c = _base(titulaire[2] if titulaire else BASE)
        with c:
            c.execute("INSERT INTO actions (ts, source, categorie, resume, resultat) VALUES (?,?,?,?,?)",
                      (time.time(), source, categorie or "", _propre(resume), resultat))
            c.execute("DELETE FROM actions WHERE id <= (SELECT MAX(id) FROM actions) - ?", (HISTORIQUE_MAX,))
        c.close()
    except Exception as erreur:
        print("Historique :", erreur)


def dernieres(n=5):
    try:
        titulaire = _titulaire()
        if not titulaire:
            return []
        c = _base(titulaire[2])
        lignes = c.execute("SELECT ts, source, categorie, resume, resultat FROM actions ORDER BY id DESC LIMIT ?", (int(n),)).fetchall()
        c.close()
        return [(ts, source, categorie, _propre(resume), resultat) for ts, source, categorie, resume, resultat in lignes]
    except Exception as erreur:
        print("Historique :", erreur)
        return []


def effacer_historique(attendu=None):
    try:
        titulaire = _titulaire()
        if not titulaire or (attendu is not None and titulaire != attendu):
            return False
        c = _base(titulaire[2])
        with c:
            c.execute("DELETE FROM actions")
        c.close()
        return True
    except Exception as erreur:
        print("Historique :", erreur)


_VERBES_ACTION = re.compile(r"\b(?:monte|baisse|augmente|diminue|coupe|remets?|active|desactive|allume|eteins?|ouvre|ferme|lance|quitte|"
                            r"mets|met|passe|regle|change|supprime|efface|envoie|ecris|cree|installe|telecharge|redemarre|deplace|"
                            r"renomme|copie|colle|bascule|lance|joue|arrete)\b")


def est_action(texte):
    """Vrai pour une demande qui agit (« monte le son ») et non pour une question (« quelle heure est-il »)."""
    s = _simple(texte)
    return bool(_VERBES_ACTION.search(s)) and not re.match(r"^(?:jarvis )?(?:quel|quelle|combien|est[- ]ce|qui|que|ou|quand|pourquoi)\b", s)


def _quand(ts):
    t = time.localtime(ts)
    jour = time.strftime("%d/%m", t)
    if time.strftime("%d/%m", time.localtime()) == jour:
        return time.strftime("à %Hh%M", t)
    return time.strftime("le %d/%m à %Hh%M", t)


def resume_historique(n=5):
    lignes = dernieres(n)
    if not lignes:
        return "Je n'ai encore rien noté : aucune action n'est dans mon historique."
    parties = []
    for ts, source, categorie, resume, resultat in reversed(lignes):
        nom = CATEGORIES[categorie]["court"] if categorie in CATEGORIES else ""
        if resultat == "bloque":
            parties.append(f"{_quand(ts)}, j'ai refusé {nom or 'une action'}")
        else:
            parties.append(f"{_quand(ts)}, {resume or nom}")
    return "Mes dernières actions : " + " ; ".join(parties) + "."


# ---------- retour en arrière ----------

_session = object()


def changer_session():
    global _session
    _session = object()
    _annulations.clear()
    annuler_installation()


_proprietaire_annulations = None
_annulations = []          # [(heure, description, fonction, accord_demande)]


def enregistrer_annulation(description, fonction, confirmer=False):
    """Garde de quoi défaire une action locale (volume, luminosité, réglage, fichier déplacé). Dix au plus, une heure.
    confirmer=True : Jarvis demande ton accord avant de remettre en place (toujours le cas pour un fichier)."""
    global _proprietaire_annulations
    titulaire = _titulaire()
    if titulaire != _proprietaire_annulations:
        _annulations.clear()
        _proprietaire_annulations = titulaire
    if not titulaire:
        return
    _annulations.append((time.time(), description, fonction, bool(confirmer)))
    del _annulations[:-10]


def annulable():
    """2.17 : vrai si une action de Jarvis peut encore être défaite pour ce profil. Ne défait rien."""
    titulaire = _titulaire()
    if not titulaire or titulaire != _proprietaire_annulations:
        return False
    return any(time.time() - heure <= ANNULATION_S for heure, _, _, _ in _annulations)


def annuler_derniere(demander_confirmation=None):
    """Défait la dernière action locale encore annulable. Renvoie la phrase à dire."""
    titulaire = _titulaire()
    if not titulaire or titulaire != _proprietaire_annulations:
        return "Je n'ai rien à défaire pour ce profil."
    while _annulations:
        heure, description, fonction, confirmer = _annulations[-1]
        if time.time() - heure > ANNULATION_S:
            _annulations.clear()
            break

        session = _session
        def defaire(_entree=(heure, description, fonction, confirmer)):
            if (session is not _session or titulaire != _titulaire() or titulaire != _proprietaire_annulations
                    or not 0 <= time.time() - heure <= ANNULATION_S or _entree not in _annulations):
                return "Cette demande n'est plus valable. Je n'ai rien modifié."
            _annulations.remove(_entree)
            try:
                fonction()
            except Exception as erreur:
                print("Retour en arrière :", erreur)
                return "Je n'ai pas réussi à défaire : " + description + "."
            noter("local", "", "annulé : " + description, "annule")
            return "C'est défait : " + description + "."
        if confirmer:
            if demander_confirmation is None:
                return "Il me faut ton accord pour défaire : " + description + ". Redis-le quand je peux te le demander."
            demander_confirmation(defaire)
            return _tv(f"Je dois remettre en place : {description}. Tu es d'accord ? Dis oui.",
                       f"Je dois remettre en place : {description}. Êtes-vous d'accord ? Dites oui.")
        return defaire()
    return "Je n'ai rien à défaire : je ne garde que ce que je viens de changer (son, luminosité, réglages, fichiers déplacés), pendant une heure."


def deplacer_annulable(source, destination, description=None):
    """Déplace un fichier ou un dossier et garde de quoi le remettre (avec ton accord). Ne remplace jamais rien."""
    import shutil
    if os.path.exists(destination):
        raise FileExistsError(destination)
    shutil.move(source, destination)

    def remettre():
        if os.path.exists(source):
            raise FileExistsError("la place d'origine est déjà prise : " + source)
        if not os.path.exists(destination):
            raise FileNotFoundError("le fichier n'est plus là : " + destination)
        shutil.move(destination, source)
    enregistrer_annulation(description or f"{os.path.basename(destination)} est remis dans {os.path.dirname(source) or 'son dossier'}",
                           remettre, confirmer=True)
    return destination


def renommer_annulable(chemin, nouveau_nom):
    """Renomme un fichier ou un dossier (même dossier) et garde de quoi remettre l'ancien nom (avec ton accord)."""
    destination = os.path.join(os.path.dirname(chemin), nouveau_nom)
    description = f"{nouveau_nom} reprend son nom d'avant, {os.path.basename(chemin)}"
    deplacer_annulable(chemin, destination, description)
    return destination


# ---------- le contrôle (appelé par le garde-fou de Claude) ----------


def _empreinte(commande):
    import hashlib
    return hashlib.sha256(commande.encode("utf-8")).hexdigest()


def _installation_autorisee(commande, verbes):
    """Un accord oral vaut pour une seule tentative de la commande identique, même entre processus."""
    import jarvis_fichier_partage
    with jarvis_fichier_partage.verrou(str(FICHIER), delai=2):
        d = _lire()
        droit = d.get("autorisations", {}).get("installation")
        if not isinstance(droit, dict) or not droit.get("empreinte"):
            return autorise("installation", verbes)
        if droit["empreinte"] != _empreinte(commande) or not autorise("installation", verbes):
            return False
        del d["autorisations"]["installation"]
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER, d, indent=1)
        return True


def decision(commande):
    """None si la commande peut partir, sinon la raison du refus donnée à Claude."""
    familles = classer(commande)
    if not familles:
        return None
    verbes = _verbes(commande)
    for ordre in ("interdit", "confirmer"):
        for f in familles:
            if niveau(f) != ordre:
                continue
            nom = CATEGORIES[f]["nom"]
            if ordre == "interdit":
                noter("claude", f, commande, "bloque")
                return (f"Bloqué par Jarvis : l'utilisateur a interdit {nom} (permissions). Ne le fais pas et n'essaie pas "
                        f"autrement. Dis-lui en une phrase que c'est interdit dans ses permissions ; s'il veut le permettre, "
                        f"il doit dire : « mets {CATEGORIES[f]['court']} en confirmation ».")
            if _restreint():
                noter("claude", f, commande, "bloque")
                return (f"Bloqué par Jarvis : le mode enfant ou invité est actif, et personne ne peut y autoriser {nom}. "
                        f"Ne le fais pas et n'essaie pas autrement. Dis simplement que ce n'est pas possible pour l'instant.")
            permis = (_installation_autorisee(commande, verbes.get(f)) if f == "installation"
                      else autorise(f, verbes.get(f)))
            if not permis:
                _noter_refus(f, verbes.get(f), commande)
                noter("claude", f, commande, "bloque")
                return (f"Jarvis demande d'abord l'accord de l'utilisateur pour {nom}. N'exécute pas cette commande pour "
                        f"l'instant. Dis-lui en une ou deux phrases, sans lire de code, ce que tu veux faire et pourquoi, et "
                        f"que s'il est d'accord il doit dire : « oui, j'autorise ». Puis arrête-toi et attends.")
    for f in familles:
        noter("claude", f, commande, "fait")
    return None


# ---------- les demandes à la voix ----------

_NOMS = (
    ("securite", r"securite|antivirus|pare[- ]?feu|defender|controle de compte"),
    ("systeme", r"systeme|registre|demarrage automatique|services?|taches? planifiees?"),
    ("suppression", r"suppressions?|supprimer|effacer|effacements?|nettoyages?|formatage"),
    ("installation", r"installations?|installer|telechargements?|telecharger"),
    ("envoi", r"envois?|envoyer|mails?|messages? (?:envoyes?)?"),
)


def _famille(s):
    for cle, motif in _NOMS:
        if re.search(r"\b(?:" + motif + r")\b", s):
            return cle
    return None


def _liste():
    parties = []
    for c, n in tous_les_niveaux().items():
        parties.append(f"{CATEGORIES[c]['court']} : " + {"libre": "libre", "confirmer": "avec ton accord", "interdit": "interdit"}[n])
    texte = "Mes permissions : " + " ; ".join(parties) + "."
    if _vous():
        texte = texte.replace("ton accord", "votre accord")
    return texte + _tv(" Pour en changer, dis par exemple « interdis les installations ».",
                       " Pour en changer, dites par exemple « interdisez les installations ».")


def _accord_installation(s, refus):
    import jarvis_fichier_partage
    with jarvis_fichier_partage.verrou(str(FICHIER), delai=2):
        d = _lire()
        if d.get("dernier_refus") != refus:
            return "La demande a changé. Je n’autorise rien."
        del d["dernier_refus"]
        paquet = _simple(refus.get("paquet", ""))
        logiciels = {paquet, paquet.split(".")[-1]} if paquet else set()
        accord = re.fullmatch(r"(?:(?:oui|ok|d'accord)\W+)?(?:je t'autorise|je vous autorise|j'autorise|autorise)"
                              r"(?: (?:a |de )?(?:l'installation|installer|cette installation|le telechargement|"
                              r"telecharger|l'installer|le telecharger)(?:(?: de)? ([\w.-]+))?)?", s)
        if _restreint() or niveau("installation") != "confirmer":
            _ecrire(d)
            return "Je ne peux pas accepter cette autorisation dans ce mode."
        if not 0 <= time.time() - refus["ts"] < REFUS_RECENT_S:
            _ecrire(d)
            return "La confirmation a expiré. Il faut redemander l’installation."
        if not accord or (accord[1] and accord[1] not in logiciels):
            _ecrire(d)
            return ("J’annule cette demande, sans installer quoi que ce soit. Pour réessayer, "
                    "redemande-moi le logiciel souhaité puis confirme uniquement par « oui, j’autorise ».")
        d.setdefault("autorisations", {})["installation"] = {
            "jusqua": time.time() + AUTORISATION_S, "verbes": refus["verbes"], "empreinte": refus["empreinte"]}
        jarvis_donnees.ecrire_json_ou_erreur(FICHIER, d, indent=1)
        noter("local", "installation", "accord ponctuel pour une tentative", "autorise")
        return ("Accord valable une seule fois pendant trois minutes, uniquement pour cette commande. "
                "Il faut maintenant redemander la même action.")


def commande(t, demander_confirmation=None):
    """La réponse à dire, ou None si la phrase ne concerne pas les permissions."""
    s = _simple(t)
    s = re.sub(r"^(?:jarvis\W+)", "", s)
    if not s or len(s.split()) > 25:
        return None
    if re.match(r"^(?:oui|non|annule|stop|ok|d'accord|je t'autorise|je vous autorise|j'autorise|autorise)\b", s):
        refus = _lire().get("dernier_refus") or {}
        if refus.get("categorie") == "installation" and refus.get("empreinte"):
            try:
                return _accord_installation(s, refus)
            except OSError:
                return "Je n’ai pas pu enregistrer cet accord. Aucune installation lancée."
    # « oui, j'autorise » : juste après un refus de ma part
    # 13/12/2026 (Drive, PC 7ae507 : « Oui, j'autorise l'installation de Kokoro » redit dix fois) : l'accord donné avec
    # le nom de ce qu'on installe est le même accord, pour la même action refusée (jamais plus large), et seulement
    # quand c'est bien une installation qui vient d'être refusée.
    accord_long = re.match(r"^(?:oui\W+|ok\W+|d'accord\W+)?(?:je t'autorise|je vous autorise|j'autorise)\W+(?:a |de )?"
                           r"(?:l'installation|cette installation|le telechargement|ce telechargement|installer|telecharger|"
                           r"l'installer|le telecharger)\b.{0,90}$", s)
    if (re.match(r"^(?:oui\W+|ok\W+|d'accord\W+)?(?:je t'autorise|je vous autorise|j'autorise|autorise)(?: \w+){0,3}\W*$", s)
            and not re.search(r"\b(?:les|des|la|le)\b", s)) or (accord_long and refus_recent() == "installation"):
        f = refus_recent()
        if not f:
            return None
        if _restreint():
            return "En mode enfant ou invité, je ne peux pas accepter cette autorisation."
        autoriser(f, verbes=(_lire().get("dernier_refus") or {}).get("verbes") or None)
        noter("local", f, "autorisation de trois minutes", "autorise")
        return _tv(f"C'est noté : tu m'autorises {CATEGORIES[f]['court']} pendant trois minutes. Redemande-moi ce que tu voulais.",
                   f"C'est noté : vous m'autorisez {CATEGORIES[f]['court']} pendant trois minutes. Redemandez-moi ce que vous vouliez.")
    if re.search(r"\b(?:annule|defais|defaire|reviens en arriere sur)\b.{0,12}\b(?:ta derniere action|ce que tu (?:viens de|as) faire?|la derniere chose|ta derniere modification)\b", s) \
            or re.match(r"^(?:annule|defais) (?:ta derniere action|la derniere action|tout ca)$", s):
        return annuler_derniere(demander_confirmation)
    if re.search(r"\b(?:qu'est[- ]ce que tu (?:as fait|viens de faire)|ce que tu (?:as fait|viens de faire)|ton historique|historique de tes actions|"
                 r"tes (?:dernieres|derniers) (?:actions|actes)|journal de tes actions|quelles? actions as[- ]tu faites?)\b", s) \
            and not re.search(r"\b(?:efface|supprime|vide)\b", s):
        return resume_historique()
    if re.search(r"\b(?:efface|supprime|vide|oublie)\b.{0,15}\b(?:ton historique|l'historique de tes actions|le journal de tes actions)\b", s):
        if demander_confirmation is None:
            return None
        titulaire = _titulaire()
        if not titulaire:
            return "Je ne peux pas effacer l'historique dans cette session."
        session = _session
        accord = [True]

        def confirmer_effacement():
            if not accord or not accord.pop() or session is not _session:
                return "Cette demande n'est plus valable."
            if effacer_historique(titulaire):
                return "C'est effacé : mon historique d'actions est vide."
            return "Je n'ai pas pu effacer cet historique."
        demander_confirmation(confirmer_effacement)
        return _tv("Tu veux vraiment effacer tout mon historique d'actions ? Dis oui pour confirmer.",
                   "Vous voulez vraiment effacer tout mon historique d'actions ? Dites oui pour confirmer.")
    if re.search(r"\b(?:quelles? sont|montre|liste|dis[- ]moi|rappelle[- ]moi)\b.{0,25}\b(?:permissions?|autorisations?|droits?)\b", s) \
            or re.search(r"\bce que tu (?:peux|as le droit de) faire sans (?:me )?demander\b", s):
        return _liste()
    # régler un niveau
    f = _famille(s)
    if not f:
        return None
    nouveau = None
    if re.search(r"\bdemande[- ]moi\b.{0,10}\bavant\b|\bavant de\b.{0,20}\b(?:me )?(?:demander|prevenir)\b", s) or \
            re.search(r"\b(?:mets|passe|regle|remets)\b.{0,40}\ben (?:confirmation|mode confirmation|demande)\b", s):
        nouveau = "confirmer"
    elif re.search(r"\b(?:interdis|interdit|defends)[- ]?(?:toi|moi)?\b.{0,30}", s) or \
            re.search(r"\b(?:mets|passe|regle|remets)\b.{0,40}\ben (?:interdit|interdiction)\b", s) or \
            re.search(r"\bne (?:fais|fait) plus (?:de |d')?\w+\b.{0,25}\bsans mon accord\b", s):
        nouveau = "interdit"
    elif re.search(r"\b(?:tu peux|tu as le droit de|autorise[- ]toi a?|je t'autorise a)\b.{0,40}\bsans (?:me )?(?:demander|confirmation|mon accord)\b", s) or \
            re.search(r"\b(?:mets|passe|regle|remets)\b.{0,40}\ben libre\b", s):
        nouveau = "libre"
    if not nouveau:
        return None
    # « interdis les installations » est une règle de permission, pas une phrase sur autre chose
    if not re.search(r"\b(?:permissions?|droits?|fichiers?|logiciels?|programmes?|applications?|mails?|messages?|systeme|registre|"
                     r"antivirus|pare[- ]?feu|installations?|suppressions?|envois?|installer|supprimer|envoyer|telecharger|"
                     r"telechargements?|effacer|defender|securite|services?)\b", s):
        return None
    actuel = niveau(f)
    if actuel == nouveau:
        return _tv(f"C'est déjà ainsi : {CATEGORIES[f]['court']} sont déjà « {nouveau.replace('confirmer', 'avec ton accord')} ».",
                   f"C'est déjà ainsi : {CATEGORIES[f]['court']} sont déjà « {nouveau.replace('confirmer', 'avec votre accord')} ».")
    affaiblit = NIVEAUX.index(nouveau) < NIVEAUX.index(actuel)          # libre < confirmer < interdit : on enlève une protection
    if affaiblit:
        if _restreint():
            return "En mode enfant ou invité, je ne change pas mes permissions."
        if demander_confirmation is None:
            return None                       # sans moyen de confirmer, on n'enlève jamais une protection
        demander_confirmation(lambda: _appliquer(f, nouveau))
        court = CATEGORIES[f]["court"]
        if nouveau == "libre":
            return _tv(f"Tu veux vraiment me permettre {court} sans te demander ? Dis oui pour confirmer.",
                       f"Vous voulez vraiment me permettre {court} sans vous demander ? Dites oui pour confirmer.")
        return _tv(f"Tu veux vraiment me permettre {court}, avec ton accord à chaque fois ? Dis oui pour confirmer.",
                   f"Vous voulez vraiment me permettre {court}, avec votre accord à chaque fois ? Dites oui pour confirmer.")
    return _appliquer(f, nouveau)


def _appliquer(f, nouveau):
    if _restreint() and NIVEAUX.index(nouveau) < NIVEAUX.index(niveau(f)):
        return "En mode enfant ou invité, je ne change pas mes permissions."
    regler(f, nouveau)
    noter("local", f, f"niveau de {CATEGORIES[f]['court']} : {nouveau}", "reglage")
    court = CATEGORIES[f]["court"]
    if nouveau == "libre":
        return _tv(f"C'est noté : {court} sont libres, je ne te demanderai plus rien.",
                   f"C'est noté : {court} sont libres, je ne vous demanderai plus rien.")
    if nouveau == "confirmer":
        return _tv(f"C'est noté : je te demanderai ton accord pour {court}.",
                   f"C'est noté : je vous demanderai votre accord pour {court}.")
    accord = "interdites" if CATEGORIES[f].get("fem") else "interdits"
    return f"C'est noté : {court} sont {accord}, je ne les ferai pas."
