# -*- coding: utf-8 -*-
"""UN SEUL BOUTON : tous les essais de Jarvis, à lancer avant chaque publication.

    python tests\\tous_les_essais.py            -> lance tout, puis ouvre une fenêtre (tableau + bouton Copier)
    python tests\\tous_les_essais.py --sans-fenetre
    python tests\\tous_les_essais.py --rapide      -> (01/12/2026) ne relance que les essais dont le code a changé ; PAS pour publier\n    python tests\\tous_les_essais.py --un-par-un   -> comme avant 1.85 : un essai après l'autre (plus lent)
    python tests\\tous_les_essais.py --prudent     -> les anciens essais (bac à sable, copies) un par un, comme avant

1.85 (plus rapide, rien de moins) : chaque essai a son propre dossier provisoire (bac à sable ou copie), donc tous tournent
à plusieurs en même temps ; les plus longs (durées du passage précédent) partent les premiers, pour ne pas finir
par un long essai seul. Un essai raté sous la charge est toujours relancé seul : rien n'est caché.

1.85 : les essais isolés (chacun dans son dossier provisoire) tournent à plusieurs en même temps ; ceux du bac à sable et
des copies provisoires restent un par un (ils partagent un dossier). Les essais du dossier « essais » sont aussi lancés.

Rien ne touche la vraie installation :
  - les essais « isolés » (bac à sable, ou dossier provisoire) sont lancés tels quels ;
  - les anciens essais des mises à jour sont lancés dans une copie provisoire de Jarvis (lancer_isole.py) ;
  - les essais qui tapent au clavier, parlent au vrai Claude ou ne sont pas isolés ne sont PAS lancés.
Le programme Python utilisé est celui de Jarvis (python-env), comme chez les utilisateurs.
"""
import glob, hashlib, json, os, py_compile, re, shutil, subprocess, sys, time
import concurrent.futures, threading
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
ESSAIS = os.path.join(RACINE, "essais")          # 1.85 : les essais des nouveautés y sont rangés
# 02/12/2026 (demande de TonyNio) : les fenêtres des essais s'affichaient sur son écran et il cliquait dessus sans le
# vouloir. Sans fenêtre de résultat, toute la suite tourne sur un BUREAU WINDOWS CACHÉ (outils\bureau_cache.py) : les
# fenêtres existent vraiment (les essais restent complets) mais il ne les voit pas. JARVIS_BUREAU_VISIBLE=1 : comme avant.
_BC = os.path.join(RACINE, "outils", "bureau_cache.py")
if ("--sans-fenetre" in sys.argv and not os.environ.get("JARVIS_SUR_BUREAU_CACHE")
        and not os.environ.get("JARVIS_BUREAU_VISIBLE") and os.path.isfile(_BC) and os.name == "nt"):
    import importlib.util
    import tempfile as _tf
    _s = importlib.util.spec_from_file_location("bureau_cache", _BC)
    _bc = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(_bc)
    os.environ["JARVIS_SUR_BUREAU_CACHE"] = "1"
    _sortie = os.path.join(_tf.gettempdir(), "jarvis-essais-bureau-cache-%d.txt" % os.getpid())
    _code = _bc.lancer([sys.executable, os.path.abspath(__file__)] + sys.argv[1:], dossier=RACINE, sortie=_sortie)
    sys.stdout.write(open(_sortie, encoding="utf-8", errors="replace").read())
    sys.stdout.flush()
    sys.exit(_code)
# beaucoup d'essais attendent (Chrome, réseau, fenêtres) plus qu'ils ne calculent : un essai par fil de calcul, 8 au plus
EN_MEME_TEMPS = 1 if "--un-par-un" in sys.argv else max(1, min(6, (os.cpu_count() or 4)))
PRUDENT = "--prudent" in sys.argv
MODIF = "--modif" in sys.argv            # 04/12/2026 : niveau rapide, après chaque modification (voir plus bas)
RAPIDE = "--rapide" in sys.argv          # 01/12/2026 : ne relance que les essais dont le code (ou celui de Jarvis qu'ils utilisent) a changé
CACHE = os.path.join(ICI, "tous_les_essais_cache.json")
CREATEUR = os.path.join(RACINE, "createur")      # 02/12/2026 : le Centre de contrôle est dans Jarvis 2 (l'ancien C:\Jarvis-Createur est retiré)
DUREE_CACHE = 48 * 3600                  # un essai repris ne l'est que si son dernier passage vert a moins de 48 h
# Un essai qui dépend de l'heure, du réseau, de Windows ou de fichiers vivants (Drive, GitHub, Gemini...) est TOUJOURS relancé :
# son résultat peut changer sans que le moindre fichier change.
TOUJOURS = re.compile(r"urllib|requests|https?://|socket|Drive|drive|github|GitHub|Google|google|gemini|Gemini|datetime|strftime|localtime|"
                      r"APPDATA|schtasks|taskkill|winreg|ctypes|pytest|Popen|subprocess|chrome|tkinter|input\(|random")
_index_fichiers, _hashes = None, {}


def _index():
    """Nom de fichier de code -> chemin, dans Jarvis, ses sous-dossiers utiles et le Centre de contrôle."""
    global _index_fichiers
    if _index_fichiers is None:
        d = {}
        for dossier in (RACINE, os.path.join(RACINE, "rapports"), ESSAIS, CREATEUR):
            for f in glob.glob(os.path.join(dossier, "*")):
                if os.path.isfile(f):
                    d.setdefault(os.path.basename(f), f)
        _index_fichiers = d
    return _index_fichiers


_infos = {}                                   # 16/12/2026 : chaque fichier lu UNE fois par passage (empreinte + noms cités)


def _info(f):
    """(empreinte SHA-256, fichiers de code qu'il cite) d'un fichier, calculés une seule fois. Avant, chaque essai relisait
    et réanalysait tous les programmes de Jarvis dont il dépend (des dizaines de milliers de lectures par passage)."""
    if f not in _infos:
        import hashlib
        try:
            data = open(f, "rb").read()
        except OSError:
            _infos[f] = ("?", ())
            return _infos[f]
        texte = data.decode("utf-8", errors="ignore")
        noms = re.findall(r"[\w\-]+\.(?:py|pyw|ps1|gs|html|bat)", texte)
        noms += [m + ".py" for m in re.findall(r"\b(jarvis_\w+|signature_jarvis)\b", texte)]
        idx = _index()
        _infos[f] = (hashlib.sha256(data).hexdigest(), tuple(dict.fromkeys(idx[n] for n in noms if n in idx)))
    return _infos[f]


def _empreinte_fichier(f):
    return _info(f)[0]


def empreinte_essai(chemin, strict=True):
    """Empreinte de TOUT ce dont l'essai dépend (lui, les programmes de Jarvis qu'il cite, de proche en proche, les scripts, pages et
    installateurs qu'il nomme, le lanceur). Aucune empreinte (None) = toujours relancé. Rien n'est supposé : un nom cité, même dans
    un commentaire, compte comme une dépendance (plus de relances, jamais de moins)."""
    try:
        source = open(chemin, encoding="utf-8", errors="ignore").read()
    except OSError:
        return None
    if strict and TOUJOURS.search(source) and not re.search(r"JARVIS_ESSAI_PUR", source):
        return None
    import hashlib
    idx = _index()
    vus, a_voir = {}, ([chemin, os.path.abspath(__file__)] if strict else [chemin])
    while a_voir:                                  # mêmes fichiers suivis qu'avant, mais lus une seule fois (voir _info)
        f = a_voir.pop()
        if f in vus:
            continue
        empreinte, cites = _info(f)
        vus[f] = empreinte
        a_voir.extend(c for c in cites if c not in vus)
    if "Jarvis-Createur" in source or re.search(r"Jarvis 2.{1,2}createur", source):                       # le Centre de contrôle : tous ses fichiers comptent
        for f in glob.glob(os.path.join(CREATEUR, "*.py*")) + glob.glob(os.path.join(CREATEUR, "*.html")):
            vus[f] = _empreinte_fichier(f)
    vus[os.path.join(RACINE, "VERSION")] = _empreinte_fichier(os.path.join(RACINE, "VERSION"))
    return hashlib.sha256("|".join(f"{k}:{v}" for k, v in sorted(vus.items())).encode()).hexdigest()


def _lire_cache():
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        return {}
# Les essais à fenêtres ou à Chrome sont sensibles à la charge (délais d'affichage) : 3 au plus en même temps, les autres
# places servent aux essais légers. Mesuré le 01/12/2026 : sans cette limite, 8 essais à fenêtres ratent sous la charge
# et sont relancés seuls (3 minutes perdues).
LOURD = re.compile(r"import tkinter|from tkinter|tkinter as|jarvis_reglages_ui|jarvis_affichage|chrome\.exe|--headless|pygame")
LOURDS_EN_MEME_TEMPS = 3
try:                                   # 18/12/2026 : regulation de la charge (voir tests\regulation_charge.py)
    import regulation_charge as _rc
    REGULATEUR = _rc.Regulateur() if "--sans-regulation" not in sys.argv else None
except Exception:
    REGULATEUR = None
# 04/12/2026 : essais qui MESURENT UN TEMPS (vitesse de la parole, fin rapide d'une réponse) : ils ratent dès que le PC
# est chargé. Ils sont lancés seuls, un par un, quand tous les autres ont fini.
SEULS = {"essai_demarrage_etale_217.py", "essai_conversation_integration.py", "essai_parole_174.py",
         "essai_audio_pertes_1712.py", "essai_motappel_rapide.py",
         "essai_controle_parallele_217.py",  # mesure comparative sans concurrence extérieure
         "essai_images_reglages_216.py",  # 34 ouvertures Tk, sans concurrence avec les autres essais
         "essai_textes_coupes_tous_ecrans.py",  # vraies fenêtres et mesures pour chaque échelle
         "essai_pilotage_fenetre_createur_1812.py",  # démarrage Chrome et mesures de charge au repos
         "essai_discussion.py"}      # 20/12/2026 : animations mesurées en temps réel (veille, survol). Plus bas : 17/12/2026 : mesure un retard de fils avec 3 fils qui calculent : seul, sans gêner les autres
# 23/12/2026 : cet essai ajoute près de 4 minutes de mesures seulement AFFICHÉES (aucun contrôle n'en dépend). Tous ses contrôles
# restent dans la suite ; pour les mesures, le lancer à part.
os.environ.setdefault("ESSAI_PILOTAGE_SANS_MESURES", "1")


def _avancer_motappel():
    """Calculer les notes puis mesurer la vitesse à part. Refaire les deux à chaque suite.
    L'ouvrier de préparation et ses enfants héritent d'un profil provisoire dès leur premier import."""
    essai = next((os.path.join(d, "essai_motappel_rapide.py") for d in (ICI, ESSAIS) if os.path.exists(os.path.join(d, "essai_motappel_rapide.py"))), None)
    if not essai:
        return None
    espace = tempfile.mkdtemp(prefix="motappel-", dir=DOSSIER_DONNEES)
    os.environ["JARVIS_MOTAPPEL_NOTES"] = os.path.join(espace, "notes.json")
    env = dict(os.environ, JARVIS_DONNEES_ESSAI=espace, JARVIS_ESSAI_DONNEES_VIERGES="1",
               JARVIS_JOURNAL_ESSAI=os.path.join(espace, "rapports_journal.jsonl"))
    return subprocess.Popen([PYTHON, essai, "--notes"], cwd=ICI, env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=0x08004000)


_sources_lourdes = set()
# Essais qui se partagent une même ressource fixe : jamais deux en même temps (01/12/2026 : les essais du Tchat écrivent
# tous C:\Jarvis-Createur\tchat_web_adresse.txt ; lancés ensemble, l'un lisait l'adresse du serveur de l'autre).
# 01/12/2026 (soir) : chaque essai reçoit maintenant son propre fichier d'adresse (JARVIS_TCHAT_ADRESSE) ; seuls restent
# un par un les essais qui modifient le même fichier du Tchat.
RESSOURCES = {"pistes du Tchat": re.compile(r"pistes_traitees\.json"),
              "questionnaires du Tchat": re.compile(r"questionnaires_traites\.json")}
_verrous = {nom: threading.Lock() for nom in RESSOURCES}
_ressource_de = {}
PYTHON = os.path.join(RACINE, "python-env", "Scripts", "python.exe")
if not os.path.exists(PYTHON):
    PYTHON = sys.executable
import tempfile
DOSSIER_ADRESSES = tempfile.mkdtemp(prefix="jarvis-tchat-adresses-")      # un fichier d'adresse du Tchat par essai
# Seul essai qui parle exprès au VRAI dépôt Google : il y envoie un rapport, un message et un questionnaire sous un numéro
# de PC tiré au hasard, puis efface tout (« Effacer mes données »). Il garde son propre journal, dans un dossier provisoire.
VRAI_DEPOT = set()          # 17/12/2026 : plus aucun essai automatique ne parle au vrai dépôt Google (essai_rapports.py utilise un dépôt simulé)
ISOLE = re.compile(r"bac_a_sable|mkdtemp|TemporaryDirectory")
# 04/12/2026 : essais non isolés lancés avec des DONNÉES PROVISOIRES (JARVIS_DONNEES_ESSAI : jarvis_config.chemin
# renvoie une copie de chaque fichier de données). Liste vérifiée par outils\classer_essais.py.
try:
    DONNEES = set(json.load(open(os.path.join(ICI, "donnees_provisoires.json"), encoding="utf-8"))["bons"])
except Exception:
    DONNEES = set()
DOSSIER_DONNEES = tempfile.mkdtemp(prefix="jarvis-essais-donnees-")
# Une série peut créer son dossier seulement après les imports. Dès le premier import
# jarvis_compte est susceptible d'initialiser le propriétaire du dossier de programmes.
# Les séries lancées sans leur propre copie reçoivent donc un espace vierge dès le départ.
_donnees_directes = set()
COPIE = ("essai_maj_bloquee.py", "essai_maj_forcee.py", "essai_maj_testeurs.py", "essai_maj_manquees.py",
         "essai_maj_bouton.py", "essai_bilan_maj.py",                       # lancés dans une copie provisoire
         # 02/12/2026 : dossier provisoire, mais écrivaient quand même la vraie mémoire / initiative (vu par la garde)
         "essai_conversation_integration.py", "essai_1_23.py")
JAMAIS = {"essai_frappe_harnais.py": "tape au clavier",                     # jamais lancés d'ici
          "essai_tablette_reel.py": "parle au vrai Claude (quota)",
          # 07/12/2026 : essais EN DIRECT (voix fabriquée sur Internet, jouée au haut-parleur pour la tablette, puis
          # lecture du journal de Jarvis lancé) : impossibles dans le bac à sable, à lancer à la main
          "essai_tablette_hautparleur.py": "en direct : haut-parleur, Internet et Jarvis lancé",
          "essai_tablette_tele.py": "en direct : haut-parleur, Internet et Jarvis lancé"}
try:      # 04/12/2026 : le tri des essais jamais lancés (outils\\trier_essais.py) : chacun a sa raison
    JAMAIS.update(json.load(open(os.path.join(ICI, "jamais_lances.json"), encoding="utf-8")))
except Exception:
    pass
CONNUS = {}          # 20/12/2026 : plus aucune exception (les deux d'avant étaient périmées et cachaient n'importe quelle panne)
try:      # anciens essais (non isolés) qui réussissent dans le bac à sable : liste faite par base_anciens_essais.py
    ANCIENS = set(json.load(open(os.path.join(ICI, "anciens_dans_le_bac.json"), encoding="utf-8"))["bons"])
except Exception:
    ANCIENS = set()
# 1.85 : essais sans dossier provisoire mais qui ne touchent à aucun fichier (tout est remplacé par des faux)
# 2.24 : appels et presse-papiers simulés. Les autres anciens essais passent par le bac.
# Ces contrôles lisent le code et sollicitent des objets fictifs en mémoire.
SANS_FICHIER = {"essai_delais_b12_224.py", "essai_micro_b15_224.py", "essai_reacteur_invisible_224.py",
                "essai_appareils_reels_simules_224.py", "essai_fin_calcul_oral_224.py",
                "essai_langue_orale_224.py", "essai_reconnexion_mobile_224.py", "essai_retour_ecran_224.py",
                "essai_depot.py", "essai_verifier_release.py", "essai_guide_ia_178.py", "essai_fenetre_cle_177.py",
                "essai_tablette_110.py", "essai_bandeau_rappels_217.py", "essai_boutons_185.py", "essai_commandes_verif_185.py", "essai_fenetres_verif_185.py",
                "essai_recherche_web_185.py", "essai_aiguilleur.py", "essai_parole_174.py",
                "essai_preparer_readme_createur_222.py", "essai_images_tenables_222.py",   # 2.22 : lisent seulement le code
                "essai_voix_flux_arret_1612.py",        # 16/12/2026 : faux service de voix, aucun fichier
                "essai_instables_1612.py",              # 16/12/2026 : faux résultats, aucun essai lancé
                "essai_preparer_geres_1612.py",         # 16/12/2026 : lit seulement le code de la préparation
                "essai_empreintes_suite_1612.py",       # 16/12/2026 : lit seulement des fichiers (empreintes)
                "essai_audio_pertes_1712.py",           # 17/12/2026 : faux rappel audio en mémoire, aucun fichier
                "essai_presque_jarvis_1712.py",           # 17/12/2026 : lit seulement jarvis_claude.py et les enregistrements
"essai_aucun_envoi_reel_1712.py", "essai_salutation_reveil_1712.py",
                # 2.17 : fonctions pures (lecture du code ou faux), aucun fichier écrit
                "essai_memoire_pc_217.py", "essai_panne_ia_217.py", "essai_prenom_reponse_217.py",
                # 2.20 : interpréteurs neufs qui importent seulement faster_whisper, aucun fichier écrit
                "essai_whisper_import_220.py", "essai_demandes_2212_220.py", "essai_recherche_reglages_220.py", "essai_liaison_validee_220.py", "essai_conditions_220.py", "essai_vision_220.py", "essai_conso_220.py", "essai_veille_profonde_220.py", "essai_reglages_pc_220.py", "essai_branchement_pc_220.py", "essai_extraits_220.py",
                "essai_vouvoyer_217.py"}          # 17/12/2026 : ne contacte rien (sous-processus sans réseau)         # 17/12/2026 : lit seulement jarvis_claude.py et les enregistrements
ECHEC = re.compile(r"^\s*(?:NON|ÉCHEC|ECHEC|FAIL|KO|RAT[ÉE])\b")   # 17/12/2026 : « RATÉ » aussi, pour voir quelle vérification a échoué
_PARTIEL = re.compile(r"(\d+)\s*/\s*(\d+)\s+(?:essais?|vérifications?|contrôles?|configurations?)\b")


def _partiel(bilan):
    """Vrai pour « 3 / 5 essais réussis » : un essai qui sort avec le code 0 malgré tout passait pour bon."""
    m = _PARTIEL.search(bilan)
    return bool(m) and int(m[1]) < int(m[2])


MAUVAIS_BILAN = re.compile(r"IL Y A UN PROBLEME|RESULTAT : ECHEC|[1-9]\d* ÉCHEC|erreurs? ?: ?[1-9]|ECHECS : [1-9]|échecs : [1-9]")


# ---------- 16/12/2026 : PROGRESSION en temps réel, sauvegarde après CHAQUE essai, REPRISE, un seul passage à la fois ----
# outils\suite_progression.json est réécrit (en entier, sans risque de fichier à moitié écrit) au début et à la fin de
# chaque essai : phase, essais en cours, faits / total, réussis, ratés, résultat de chaque essai, puis code de sortie et
# bilan. Un passage coupé (ex. mise à jour de l'application Claude) peut être REPRIS : les essais déjà verts avec le même
# code sont gardés, les autres relancés (--reprendre). outils\suite.verrou empêche deux passages en même temps.
PROGRESSION = os.path.join(RACINE, "outils", "suite_progression.json")
VERROU_SUITE = os.path.join(RACINE, "outils", "suite.verrou")
REPRENDRE = "--reprendre" in sys.argv
_ANCIEN_PASSAGE = None                       # le passage coupé à reprendre (lu au début, voir __main__)
_prog = {}
_prog_verrou = threading.Lock()
_EMPS = {}                                   # empreinte de chaque essai (pour ne reprendre qu'un essai inchangé)


def progression(**maj):
    with _prog_verrou:
        # seulement un VRAI passage complet (lancé par __main__) écrit la progression : un outil qui emprunte lancer()
        # (ex. lancer_quelques.py) ne doit jamais écraser celle du dernier passage (vu le 16/12/2026 à 19h40)
        if not (_prog.get("pid") or maj.get("pid")):
            return
        _prog.update(maj)
        _prog["maj"], _prog["maj_texte"] = time.time(), time.strftime("%d/%m/%Y %H:%M:%S")
        try:
            tmp = PROGRESSION + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_prog, f, ensure_ascii=False, indent=1)
            os.replace(tmp, PROGRESSION)
        except OSError as erreur:
            print("(progression non écrite :", erreur, ")", flush=True)


def _debut_essai(nom):
    with _prog_verrou:
        _prog.setdefault("en_cours", {})[nom] = time.strftime("%H:%M:%S")
    progression()


def _fin_essai(r):
    with _prog_verrou:
        nom = r["nom"]
        _prog.setdefault("en_cours", {}).pop(nom, None)
        _prog.setdefault("resultats", {})[nom] = {
            "bon": r.get("bon"), "bilan": str(r.get("bilan") or "")[:110], "sorte": r.get("sorte", ""), "s": r.get("s", 0),
            "heure": time.strftime("%H:%M:%S"), "echecs": list(r.get("echecs") or [])[:3], "emp": _EMPS.get(nom)}
        res = _prog["resultats"].values()
        _prog["faits"] = sum(1 for x in res if x["bon"] is not None and x["sorte"] != "contrôle")
        _prog["ok"] = sum(1 for x in res if x["bon"] is True and x["sorte"] != "contrôle")
        _prog["non"] = sum(1 for x in res if x["bon"] is False and x["sorte"] != "contrôle")
    progression()


def _pid_vivant(pid, motif="tous_les_essais"):
    try:
        import psutil
        p = psutil.Process(int(pid))
        return p.is_running() and motif in " ".join(p.cmdline())
    except Exception:
        return False


def prendre_verrou():
    """Un seul passage à la fois : un autre passage vivant -> on s'arrête (code 2), sans rien toucher."""
    try:
        autre = json.load(open(VERROU_SUITE, encoding="utf-8"))
        if autre.get("pid") != os.getpid() and _pid_vivant(autre.get("pid")):
            print(f"Une suite des essais tourne déjà (lancée le {autre.get('debut')}, processus {autre.get('pid')}) : "
                  "pas de second passage en même temps.", flush=True)
            sys.exit(2)
    except (OSError, ValueError):
        pass
    os.makedirs(os.path.dirname(VERROU_SUITE), exist_ok=True)   # 17/12/2026 : sur GitHub le dossier outils n'existe pas
    json.dump({"pid": os.getpid(), "debut": time.strftime("%d/%m/%Y %H:%M:%S")}, open(VERROU_SUITE, "w", encoding="utf-8"))


def rendre_verrou():
    try:
        if json.load(open(VERROU_SUITE, encoding="utf-8")).get("pid") == os.getpid():
            os.remove(VERROU_SUITE)
    except (OSError, ValueError):
        pass


def ancienne_progression():
    """Le passage précédent s'il a été COUPÉ (pas fini) : pour --reprendre."""
    try:
        p = json.load(open(PROGRESSION, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if p.get("etat") == "fini" or _pid_vivant(p.get("pid")):
        return None
    return p


def lancer(commande, delai=420):
    nom = os.path.basename(commande[-1])
    if REGULATEUR is not None:
        REGULATEUR.feu_vert()                  # 18/12/2026 : pas de nouvel essai quand le processeur depasse 90 % (jamais d'attente infinie)
    _debut_essai(nom)
    try:
        ressource = _ressource_de.get(nom)
        if ressource:
            with _verrous[ressource]:
                return _lancer(commande, delai)
        return _lancer(commande, delai)
    finally:                                   # plus « en cours » dès qu'il est fini (même si son résultat est noté après)
        with _prog_verrou:
            _prog.setdefault("en_cours", {}).pop(nom, None)
            if str(_prog.get("phase", "")).startswith("relance"):
                _prog["relances_faites"] = _prog.get("relances_faites", 0) + 1
        progression()


def _recu_avant_coupure(erreur):
    """Ce que l'essai avait écrit avant d'être coupé (avant : jeté, on ne savait pas où il s'était arrêté)."""
    flux = [f.decode("utf-8", "replace") if isinstance(f, bytes) else (f or "") for f in (erreur.stdout, erreur.stderr)]
    return "\n".join(flux)


def _espace_essai(nom):
    if nom in DONNEES:
        return {"JARVIS_DONNEES_ESSAI": tempfile.mkdtemp(prefix="d-", dir=DOSSIER_DONNEES)}
    if nom in _donnees_directes:
        return {"JARVIS_DONNEES_ESSAI": tempfile.mkdtemp(prefix="i-", dir=DOSSIER_DONNEES),
                "JARVIS_ESSAI_DONNEES_VIERGES": "1"}
    return {}


def _lancer(commande, delai=420):
    # Un dossier temporaire par lancement isole aussi les habitudes, même lors des relances.
    JOURNAL_ESSAI = os.path.join(tempfile.mkdtemp(prefix="jarvis-essais-"), "rapports_journal.jsonl")
    debut = time.time()
    coupe = False
    try:
        p = subprocess.run(commande, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=delai,
                           cwd=ICI, creationflags=0x08000000,
                           env=(dict(os.environ, PYTHONIOENCODING="utf-8", JARVIS_STYLE_ESSAI="naturel")
                                if os.path.basename(commande[-1]) in VRAI_DEPOT
                                else dict(os.environ, PYTHONIOENCODING="utf-8", JARVIS_JOURNAL_ESSAI=JOURNAL_ESSAI,
                                          JARVIS_STYLE_ESSAI="naturel",       # les anciens essais testent l'ancien ton
                                          JARVIS_TCHAT_ADRESSE=os.path.join(DOSSIER_ADRESSES, os.path.basename(commande[-1]) + ".txt"),
                                          **_espace_essai(os.path.basename(commande[-1])))))
        sortie, code = (p.stdout + "\n" + p.stderr), p.returncode
    except subprocess.TimeoutExpired as erreur:
        sortie, code, coupe = _recu_avant_coupure(erreur), "délai dépassé", True
    lignes = [l for l in sortie.splitlines() if l.strip()]
    echecs = [l.strip()[:170] for l in lignes if ECHEC.match(l)]
    if code and not echecs and os.path.basename(commande[-1]) in (
            "essai_textes_coupes_reglages.py", "essai_textes_coupes_tous_ecrans.py"):
        # Conserver aussi la mesure lorsque le libellé coupé contient un saut de ligne.
        echecs = [l.strip()[:170] for l in lignes if l.startswith(("COUPÉ", "ERREUR")) or " » ->" in l]
    trace = [l.strip()[:170] for l in lignes if re.search(r"Traceback|^\w*Error:|^\w+Exception:", l)]
    bilan = next((l.strip() for l in reversed(lignes) if re.search(r"\d+\s*/\s*\d+|réussi|BON|OK|erreurs?|ÉCHEC|ECHEC|PROBLEME", l)), "")
    if coupe:                                  # jamais la dernière ligne « réussie » comme bilan d'un essai coupé
        etapes = [l.strip() for l in lignes if re.match(r"ETAPE-UI ", l)]
        bilan = f"coupé après {delai:g} s, {len(lignes)} lignes reçues" + (" ; " + etapes[-1] if etapes else "")
    bon = code == 0 and not echecs and not trace and not MAUVAIS_BILAN.search(bilan) and not _partiel(bilan)
    return {"bon": bon, "code": code, "bilan": bilan[:110], "echecs": echecs[:6] + trace[:2], "s": round(time.time() - debut)}


# 02/12/2026 : GARDE DES VRAIS FICHIERS. Un essai mal isolé peut écrire dans les vraies données de Jarvis (mémoire,
# tablette, initiative…). Avant le passage, une copie de toutes les données ; après, tout fichier changé est REMIS tel
# qu'il était (un fichier apparu est mis de côté, jamais effacé), et la suite le signale en rouge.
EXT_DONNEES = (".json", ".jsonl", ".db", ".txt", ".ini", ".csv")


def _donnees():
    res = {}
    # 02/12/2026 : aussi les Documents\Rapports de Jarvis de l'utilisateur (des essais y avaient écrit des rapports)
    for dossier in (RACINE, os.path.join(RACINE, "tablette"),
                    os.path.join(os.path.expanduser("~"), "Documents", "Rapports de Jarvis")):
        for f in glob.glob(os.path.join(dossier, "*")):
            if os.path.isfile(f) and os.path.splitext(f)[1].lower() in EXT_DONNEES:
                try:
                    res[f] = hashlib.md5(open(f, "rb").read()).hexdigest()
                except OSError:
                    pass
    return res


def garder_donnees():
    copie = tempfile.mkdtemp(prefix="jarvis-garde-donnees-")
    avant = _donnees()
    for i, f in enumerate(avant):
        shutil.copy2(f, os.path.join(copie, str(i)))
    return copie, avant


def verifier_donnees(copie, avant):
    apres = _donnees()
    touches = []
    for i, (f, h) in enumerate(avant.items()):
        if apres.get(f) != h:
            shutil.copy2(os.path.join(copie, str(i)), f)
            touches.append(os.path.relpath(f, RACINE) + (" (remis)" if f in apres else " (effacé : remis)"))
    cote = os.path.join(RACINE, "tests", "ecrits_par_les_essais")
    for f in apres:
        if f not in avant:
            os.makedirs(cote, exist_ok=True)
            shutil.move(f, os.path.join(cote, os.path.basename(f)))
            touches.append(os.path.relpath(f, RACINE) + " (apparu : mis dans tests\\ecrits_par_les_essais)")
    shutil.rmtree(copie, ignore_errors=True)
    return {"bon": not touches, "code": 0, "echecs": touches[:6],
            "bilan": ("aucun vrai fichier touché par les essais" if not touches
                      else f"{len(touches)} vrai(s) fichier(s) écrit(s) par un essai mal isolé (remis)"), "s": 0}


# 15/12/2026 : UN SEUL SYSTÈME D'ESSAIS. Les essais publiés (dossier « essais », lancés par GitHub après copie dans
# « tests ») et ceux de ce PC (dossier « tests ») doivent être les mêmes. Avant, une même série pouvait différer d'un
# dossier à l'autre (ce PC et GitHub n'essayaient pas la même chose), deux essais de « tests » étaient vides (et passaient
# pour bons), et quatre essais n'étaient jamais lancés sans que personne le voie. Tout cela bloque maintenant la publication.
AIDES = ("tous_les_essais.py", "lancer_dans_bac.py", "lancer_isole.py", "bac_a_sable.py", "anciens_dans_le_bac.json",
         "donnees_provisoires.json", "jamais_lances.json", "regulation_charge.py")


def _contenu(f):
    try:
        return open(f, "rb").read().replace(b"\r\n", b"\n").lstrip(b"\xef\xbb\xbf")
    except OSError:
        return None


def coherence(resultats):
    """Le contrôle « cohérence des essais » (voir AIDES plus haut)."""
    problemes = []
    deux = os.path.isdir(ESSAIS) and os.path.normcase(os.path.abspath(ESSAIS)) != os.path.normcase(os.path.abspath(ICI))
    tn = {os.path.basename(f): f for f in glob.glob(os.path.join(ICI, "essai_*.py"))}
    en = {os.path.basename(f): f for f in glob.glob(os.path.join(ESSAIS, "essai_*.py"))} if deux else {}
    if deux:
        for nom in AIDES:
            a, b = _contenu(os.path.join(ICI, nom)), _contenu(os.path.join(ESSAIS, nom))
            if a is None or b is None:
                problemes.append(f"{nom} : absent du dossier {'tests' if a is None else 'essais'}")
            elif a != b:
                problemes.append(f"{nom} : différent entre tests et essais")
        for nom in sorted(set(tn) & set(en)):
            if _contenu(tn[nom]) != _contenu(en[nom]):
                problemes.append(f"{nom} : différent entre tests et essais (ce PC et GitHub n'essaient pas la même chose)")
    for nom, f in sorted(list(tn.items()) + list(en.items())):
        if len((_contenu(f) or b"").strip()) < 50:
            problemes.append(f"{nom} : fichier vide")
    for r in resultats:
        if r.get("bilan") == "pas isolé (ancien essai)":
            problemes.append(f"{r['nom']} : jamais lancé (ni isolé, ni données provisoires, ni dans la liste des essais manuels)")
    problemes = list(dict.fromkeys(problemes))
    return {"bon": not problemes, "code": 0, "echecs": problemes[:40], "s": 0,
            "bilan": ("tests et essais identiques, aucun essai vide, aucun essai oublié" if not problemes
                      else f"{len(problemes)} problème(s) : essais différents, vides ou jamais lancés")}


def _compiler_224(f, dossier_provisoire, reutiliser=True):
    """Compile chaque source à chaque passage. Seul l'import suivant peut gagner du temps."""
    # Un cache contrôlé par le contenu, et non par l'heure de modification,
    # permet à chaque interpréteur de relire le programme déjà compilé.
    # Pas de copie du résultat d'un essai, ni d'import dans le processus parent.
    import importlib.util
    import os
    import py_compile
    import sys
    mode = py_compile.PycInvalidationMode.CHECKED_HASH
    sortie = importlib.util.cache_from_source(f)
    cache = os.path.dirname(sortie)
    chemin = os.path.abspath(cache)
    if os.name == "nt" and "~" in chemin and reutiliser and not sys.pycache_prefix:
        # Windows donne parfois TEMP sous forme courte (8.3). Développer uniquement
        # les noms du dossier existant, sans suivre les liens ni les jonctions.
        import ctypes
        parent, dernier = os.path.split(chemin)
        long = ctypes.create_unicode_buffer(32768)
        taille = ctypes.windll.kernel32.GetLongPathNameW(parent, long, len(long))
        if 0 < taille < len(long):
            chemin = os.path.join(long.value, dernier)
    if (reutiliser and not sys.pycache_prefix
            and os.path.normcase(os.path.realpath(cache)) == os.path.normcase(chemin)
            and not os.path.islink(sortie)):
        try:
            return py_compile.compile(f, cfile=sortie, doraise=True, invalidation_mode=mode)
        except OSError:
            # Cache bloqué ou installation en lecture seule. La compilation reste obligatoire.
            pass
    return py_compile.compile(f, cfile=os.path.join(dossier_provisoire, os.path.basename(sortie)),
                              doraise=True, invalidation_mode=mode)


def _inventaire(resultats):
    un_par_un, ensemble = [], []
    fichiers = sorted(glob.glob(os.path.join(ICI, "essai_*.py")))
    deja = {os.path.basename(f) for f in fichiers}
    # du dossier « essais » : seulement ceux qui n'existent pas déjà dans tests (les autres en sont d'anciennes copies)
    fichiers += [f for f in sorted(glob.glob(os.path.join(ESSAIS, "essai_*.py"))) if os.path.basename(f) not in deja]
    for f in fichiers:
        nom = os.path.basename(f)
        if nom in JAMAIS:
            resultats.append({"nom": nom, "sorte": "pas lancé", "bon": None, "bilan": JAMAIS[nom], "echecs": [], "s": 0})
            continue
        source = open(f, encoding="utf-8", errors="ignore").read()
        if LOURD.search(source):
            _sources_lourdes.add(nom)
        for ressource, motif in RESSOURCES.items():
            if motif.search(source):
                _ressource_de[nom] = ressource
        # 15/12/2026 : où qu'il soit rangé (tests ou essais), un ancien essai garde sa façon d'être lancé
        if nom in ANCIENS and not ISOLE.search(source) and nom not in COPIE:
            un_par_un.append((nom, [PYTHON, os.path.join(ICI, "lancer_dans_bac.py"), nom], "ancien, dans le bac à sable"))
        elif nom in COPIE:
            un_par_un.append((nom, [PYTHON, os.path.join(ICI, "lancer_isole.py"), nom], "copie provisoire"))
        elif ISOLE.search(source) or nom in SANS_FICHIER:
            # Appeler le bac en sous-processus n'isole pas les imports du parent.
            if not re.search(r"(?m)^[ \t]*(?:from|import)[ \t]+bac_a_sable\b", source):
                _donnees_directes.add(nom)
            ensemble.append((nom, [PYTHON, f], "isolé"))
        elif nom in DONNEES:
            ensemble.append((nom, [PYTHON, f], "données provisoires"))
        else:
            resultats.append({"nom": nom, "sorte": "pas lancé", "bon": None, "bilan": "pas isolé (ancien essai)", "echecs": [], "s": 0})
    return un_par_un, ensemble


def verifier_inventaire():
    """Contrôle le vrai plan d'exécution sans lancer les essais ou changer la preuve."""
    for nom in AIDES:
        chemin = os.path.join(ICI, nom)
        with open(chemin, "rb") as fichier:
            contenu = fichier.read()
        if nom.endswith(".json"):
            liste = json.loads(contenu.decode("utf-8-sig"))
            if not isinstance(liste, dict) or (nom != "jamais_lances.json" and not isinstance(liste.get("bons"), list)):
                raise ValueError("Liste invalide : " + nom)
        else:
            compile(contenu, chemin, "exec")
    resultats = []
    un_par_un, ensemble = _inventaire(resultats)
    controle = coherence(resultats)
    if not controle["bon"]:
        raise ValueError(controle["bilan"] + "\n" + "\n".join(controle["echecs"]))
    fichiers = {}
    for dossier in (ESSAIS, ICI):
        for chemin in glob.glob(os.path.join(dossier, "essai_*.py")):
            fichiers[os.path.basename(chemin)] = chemin
    noms = [item[0] for item in un_par_un + ensemble] + [r["nom"] for r in resultats]
    if not fichiers or len(noms) != len(fichiers) or set(noms) != set(fichiers):
        raise ValueError("Inventaire vide, incomplet ou doublon")
    for chemin in fichiers.values():
        with open(chemin, "rb") as fichier:
            compile(fichier.read(), chemin, "exec")
    print(f"Inventaire valide : {len(fichiers)} séries, {len(un_par_un) + len(ensemble)} automatiques et {len(resultats)} manuelles.")


def tout():
    resultats = []
    verrou = threading.Lock()
    copie_donnees, empreintes_donnees = garder_donnees()

    def noter(nom, r, sorte):
        with verrou:
            _noter(nom, r, sorte)

    def _noter(nom, r, sorte):
        r.update(nom=nom, sorte=sorte)
        if not r["bon"] and nom in CONNUS:
            r["connu"] = CONNUS[nom]
        resultats.append(r)
        _fin_essai(r)                                  # 16/12/2026 : sauvegardé tout de suite (reprise possible)
        print(("OK   " if r["bon"] else "connu" if r.get("connu") else "NON  "), nom, "|", r["bilan"], flush=True)
        if not r["bon"]:
            for ligne in (r.get("echecs") or [])[:5]:      # le détail, pour comprendre sans relancer
                print("        >", ligne, flush=True)
            if not r.get("echecs") and r.get("code"):
                print("        > code de sortie", r.get("code"), flush=True)

    # 1. tous les programmes se compilent
    mauvais = []
    for f in sorted(glob.glob(os.path.join(RACINE, "jarvis_*.py"))):
        try:
            _compiler_224(f, DOSSIER_DONNEES, not sys.dont_write_bytecode or "--compilation-verifiee" in sys.argv)
        except py_compile.PyCompileError as erreur:
            mauvais.append(os.path.basename(f) + " : " + str(erreur)[:120])
    nb = len(glob.glob(os.path.join(RACINE, "jarvis_*.py")))
    noter("compilation", {"bon": not mauvais, "code": 0, "bilan": f"{nb - len(mauvais)} / {nb} programmes se compilent",
                          "echecs": mauvais[:6], "s": 0}, "contrôle")
    # 2. essais : ceux qui partagent un dossier (bac à sable, copie provisoire) un par un ; les isolés à plusieurs
    un_par_un, ensemble = _inventaire(resultats)
    noter("cohérence des essais", coherence(resultats), "contrôle")

    # durées du passage précédent : les plus longs d'abord (un essai inconnu, peut-être nouveau, part tôt lui aussi)
    try:
        with open(os.path.join(ICI, "tous_les_essais.json"), encoding="utf-8") as flux:
            anciens = json.load(flux)
        durees = {r["nom"]: max(0, float(r.get("s", 0))) for r in anciens}
        instables_avant = {r["nom"] for r in anciens if r.get("premier_essai") or r.get("bon") is False}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        durees, instables_avant = {}, set()
    SEULS.update(t[0] for t in ensemble + un_par_un if _taille_224(t[0], durees, instables_avant) == "seul")
    if not PRUDENT:
        ensemble, un_par_un = ensemble + un_par_un, []
    else:
        ensemble += [t for t in un_par_un if t[0] in SEULS]
        un_par_un = [t for t in un_par_un if t[0] not in SEULS]
    ensemble.sort(key=lambda t: -durees.get(t[0], 60))
    un_par_un.sort(key=lambda t: -durees.get(t[0], 60))

    # 1.85 (soir) : empreintes de tous les essais ; en mode --rapide, ceux dont rien n'a changé depuis leur dernier passage VERT sont repris
    emps, emps2 = {}, {}
    for liste in (ensemble, un_par_un):
        for t in liste:
            chemin = os.path.join(ICI, t[0]) if os.path.exists(os.path.join(ICI, t[0])) else os.path.join(ESSAIS, t[0])
            emps[t[0]] = empreinte_essai(chemin)
            emps2[t[0]] = empreinte_essai(chemin, strict=False)
    _EMPS.update(emps)
    # 16/12/2026 : REPRISE d'un passage coupé. Seulement si le code essayé est exactement le même (empreinte de tout le
    # code ET de chaque essai) : un essai déjà VERT est gardé ; un essai raté, en cours ou pas encore lancé est relancé.
    if REPRENDRE:
        ancien = _ANCIEN_PASSAGE                      # lu AVANT que ce passage n'écrive sa propre progression
        if not ancien:
            print("Reprise : aucun passage coupé à reprendre, passage complet.", flush=True)
        elif ancien.get("empreinte_code") != _prog.get("empreinte_code"):
            print("Reprise impossible : le code a changé depuis le passage coupé, passage complet.", flush=True)
        else:
            gardes = 0
            for liste in (ensemble, un_par_un):
                for t in list(liste):
                    vieux = (ancien.get("resultats") or {}).get(t[0])
                    if vieux and vieux.get("bon") is True and vieux.get("emp") and vieux.get("emp") == emps.get(t[0]):
                        liste.remove(t)
                        r = {"bon": True, "code": 0, "bilan": vieux.get("bilan", ""), "echecs": [], "s": vieux.get("s", 0),
                             "repris_de": ancien.get("debut_texte")}
                        noter(t[0], r, t[2] + ", repris du passage coupé")
                        gardes += 1
            progression(reprise_de=ancien.get("debut_texte"), repris=gardes)
            print(f"Reprise du passage coupé du {ancien.get('debut_texte')} : {gardes} essais verts gardés (même code), "
                  f"{len(ensemble) + len(un_par_un)} à lancer.", flush=True)
    progression(phase="essais en parallèle", total=len(ensemble) + len(un_par_un) + sum(
        1 for r in resultats if r.get("sorte", "") not in ("contrôle", "pas lancé")))
    if RAPIDE or MODIF:
        ancien = _lire_cache()
        for liste in (ensemble, un_par_un):
            for t in list(liste):
                c = ancien.get(t[0])
                # --modif : repris si RIEN de ce dont il dépend n'a changé depuis son dernier passage vert (sans limite
                # d'âge, même pour un essai à fenêtres ou à réseau) ; --rapide : la règle prudente d'avant
                if c and ((MODIF and emps2.get(t[0]) and c.get("emp2") == emps2[t[0]]) or
                          (not MODIF and emps.get(t[0]) and c.get("emp") == emps[t[0]]
                           and time.time() - c.get("quand", 0) < DUREE_CACHE)):
                    liste.remove(t)
                    r = dict(c["res"])
                    r.update(nom=t[0], sorte=t[2] + ", repris (rien n'a changé)", s=0, vert_le=c.get("quand", 0))
                    resultats.append(r)
        print(f"Mode rapide : {sum('repris' in r['sorte'] for r in resultats)} essais repris (code inchangé depuis leur dernier passage vert), "
              f"{len(ensemble) + len(un_par_un)} à relancer.", flush=True)

    def file_un_par_un():
        for nom, commande, sorte in un_par_un:
            noter(nom, lancer(commande), sorte)

    _nouveau = EN_MEME_TEMPS > 1 and not un_par_un and "--ancien-ordonnancement" not in sys.argv
    _notes = None  # Les notes du mot d’appel ne doivent pas concurrencer les autres travaux.
    if _nouveau:
        _ordonnancer(ensemble, noter, durees)
    places_legeres = max(1, EN_MEME_TEMPS - (min(LOURDS_EN_MEME_TEMPS, max(1, EN_MEME_TEMPS - 2)) if EN_MEME_TEMPS > 1 else 0))
    with concurrent.futures.ThreadPoolExecutor(max_workers=places_legeres) as pool:
        seul = pool.submit(file_un_par_un)            # (--prudent) une place sert aux anciens essais, un à la fois
        # deux files : les essais à fenêtres (3 places) et les légers (les autres places), chacune les plus longs d'abord
        lourds = [t for t in ensemble if t[0] in _sources_lourdes and t[0] not in SEULS] if EN_MEME_TEMPS > 1 and not _nouveau else []
        legers = [t for t in ensemble if t not in lourds and t[0] not in SEULS] if not _nouveau else []
        places_lourdes = min(LOURDS_EN_MEME_TEMPS, max(1, EN_MEME_TEMPS - 2))
        with concurrent.futures.ThreadPoolExecutor(max_workers=places_lourdes) as pool_lourd:
            travaux = [pool_lourd.submit(lambda n=nom, c=commande, s=sorte: noter(n, lancer(c), s)) for nom, commande, sorte in lourds]
            travaux += [pool.submit(lambda n=nom, c=commande, s=sorte: noter(n, lancer(c), s)) for nom, commande, sorte in legers]
            for tache in [seul] + travaux:
                tache.result()
    # 3. un essai raté pendant que plusieurs tournaient est relancé SEUL : sous la charge, certains délais fixes deviennent
    #    trop courts (fenêtres, sons). Raté aussi seul = vrai raté ; réussi seul = noté comme tel, rien n'est caché.
    #    01/12/2026 (soir) : deux relances à la fois (jamais deux essais à fenêtres ensemble : la charge reste faible), et
    #    un échec CONNU n'est plus relancé (il rate pareil seul : 1 à 2 minutes perdues à chaque fois).
    if any(t[0] == "essai_motappel_rapide.py" for t in ensemble):
        progression(phase="préparation des mesures du mot d’appel")
        _notes = _avancer_motappel()
    if _notes is not None:
        try:
            _notes.wait(timeout=600)
        except subprocess.TimeoutExpired:              # l'essai recalculera tout lui-même
            _notes.kill()
            _notes.wait(timeout=15)
    progression(phase="essais seuls et mesures de temps")
    for nom, commande, sorte in [t for t in ensemble if t[0] in SEULS]:
        r_seul = lancer(commande)
        if r_seul.get("bon") is False:      # 04/12/2026 : la machine finit parfois les essais précédents : un second essai, au calme
            print("seul ", nom, "(raté : second essai dans 10 secondes)", flush=True)
            premier = r_seul
            time.sleep(10)
            r_seul = lancer(commande)
            r_seul["premier_essai"] = _premier(premier)     # 16/12/2026 : le premier essai raté n'est plus perdu
            sorte += ", au second essai"
        noter(nom, r_seul, sorte + ", seul (mesure de temps)")
    if EN_MEME_TEMPS > 1:
        commandes = {nom: (commande, sorte) for nom, commande, sorte in ensemble if nom not in SEULS}
        a_relancer = [r for r in resultats if r.get("bon") is False and r["nom"] in commandes and not r.get("connu")]
        verrou_fenetres = threading.Lock()

        def relance(r):
            commande, _ = commandes[r["nom"]]
            if r["nom"] in _sources_lourdes:
                with verrou_fenetres:
                    return lancer(commande)
            return lancer(commande)
        for r in a_relancer:
            print("seul ", r["nom"], "(raté pendant que plusieurs essais tournaient : relancé)", flush=True)
        progression(phase="relance seule des essais ratés", relances_total=len(a_relancer),
                    relances=[r["nom"] for r in a_relancer])
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as relances:      # 04/12/2026 : vraiment seul
            secondes = list(relances.map(relance, a_relancer))
        for r, r2 in zip(a_relancer, secondes):
            sorte = commandes[r["nom"]][1]
            r2["premier_essai"] = _premier(r)                # 16/12/2026 : le premier essai raté n'est plus perdu
            if r2["bon"]:
                r.update(r2, nom=r["nom"], sorte=sorte + ", réussi relancé seul")
                r.pop("connu", None)
                print("OK   ", r["nom"], "| réussi relancé seul :", r["bilan"], flush=True)
            else:
                r.update(r2, nom=r["nom"], sorte=sorte + ", raté aussi seul")
                print("NON  ", r["nom"], "| raté aussi seul :", r["bilan"], flush=True)
                for ligne in (r.get("echecs") or [])[:5]:
                    print("        >", ligne, flush=True)
            _fin_essai(r)                                    # 16/12/2026 : le résultat de la relance, sauvegardé
    progression(phase="contrôles de fin")
    noter("garde des vrais fichiers", verifier_donnees(copie_donnees, empreintes_donnees), "contrôle")
    try:                                               # passages verts gardés pour le mode --rapide (un essai raté en est retiré)
        cache = _lire_cache()
        for r in resultats:
            if r.get("bon") is True and "repris" not in r.get("sorte", "") and emps2.get(r["nom"]):
                cache[r["nom"]] = {"emp": emps.get(r["nom"]), "emp2": emps2[r["nom"]], "quand": time.time(), "res": {k: r[k] for k in ("bon", "code", "bilan", "echecs", "s")}}
            elif r.get("bon") is False:
                cache.pop(r["nom"], None)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as erreur_cache:
        print("(cache du mode rapide non écrit :", erreur_cache, ")")
    resultats.sort(key=lambda r: (r["sorte"] == "contrôle" and 0 or 1, r["nom"]))
    json.dump(resultats, open(os.path.join(ICI, "tous_les_essais.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return resultats


def _places_224(mesure, maximum):
    """Nombre de travaux légers admissibles. Le régulateur par lancement garde le dernier mot."""
    if mesure is None:
        return min(maximum, 4)
    cpu, ram = mesure
    cible = 1 if cpu >= 90 or ram < 1500 else 3 if cpu >= 80 or ram < 2400 else 4 if cpu >= 70 or ram < 3500 else 6
    return min(maximum, cible)


def _taille_224(nom, durees, instables):
    # Tous les essais qui exigent un bureau libre ou une mesure restent seuls.
    if nom in SEULS or nom in instables or durees.get(nom, 0) >= 120 or nom in {"essai_tchat_web_questionnaires_180.py", "essai_tchat_web_gemini_180.py"}:
        return "seul"
    if nom in _sources_lourdes or durees.get(nom, 0) >= 30:
        return "moyen"
    return "leger"


def _ordonnancer(taches, noter, durees=None):
    """Les tâches les plus longues partent d'abord. Le contingent s'adapte à la charge sans interrompre les essais."""
    file = [t for t in taches if t[0] not in SEULS]
    actifs = {}
    def travail(t):
        nom, commande, sorte = t
        noter(nom, lancer(commande), sorte)
    with concurrent.futures.ThreadPoolExecutor(max_workers=EN_MEME_TEMPS) as pool:
        while file or actifs:
            while file:
                lire_charge = getattr(REGULATEUR, "charge", None)
                mesure = lire_charge() if lire_charge else None
                places = _places_224(mesure, EN_MEME_TEMPS)
                if len(actifs) >= places:
                    break
                fenetres = sum(n in _sources_lourdes for n in actifs.values())
                moyens = sum(_taille_224(n, durees or {}, ()) == "moyen" for n in actifs.values())
                # Un essai moyen restreint le groupe entier. Ne pas empiler trois navigateurs.
                if moyens and len(actifs) >= min(places, 4 if places > 4 else 3):
                    break
                choix = next((t for t in file if
                              (fenetres < 2 or t[0] not in _sources_lourdes)
                              and (len(actifs) < (4 if places > 4 else 3)
                                   or _taille_224(t[0], durees or {}, ()) == "leger")), None)
                if choix is None:
                    break
                file.remove(choix)
                actifs[pool.submit(travail, choix)] = choix[0]
            if actifs:
                termines, _ = concurrent.futures.wait(actifs, timeout=1.0, return_when=concurrent.futures.FIRST_COMPLETED)
                for futur in termines:
                    actifs.pop(futur)
                    futur.result()


def _premier(r):
    """16/12/2026 (audit 2.13) : ce que disait le PREMIER essai raté (avant, un essai réussi à la relance effaçait la trace
    de son échec : un essai instable passait pour sûr)."""
    return {"bilan": r.get("bilan"), "echecs": list(r.get("echecs") or [])[:5]}


def instables(resultats):
    """Les séries bonnes qui n'ont réussi qu'au second essai."""
    return [r for r in resultats if r.get("bon") is True and r.get("premier_essai")]


def resume(resultats):
    lances = [r for r in resultats if r["bon"] is not None]
    bons = [r for r in lances if r["bon"]]
    connus = [r for r in lances if not r["bon"] and r.get("connu")]
    mauvais = [r for r in lances if not r["bon"] and not r.get("connu")]
    version = ""
    try:
        version = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()).group(1)
    except Exception:
        pass
    lignes = [f"TOUS LES ESSAIS DE JARVIS {version} - {time.strftime('%d/%m/%Y %H:%M')}",
              f"{len(bons)} séries bonnes sur {len(lances)} lancées ; {len(mauvais)} à regarder ; {len(connus)} échec(s) connu(s) et expliqué(s) ; "
              f"{len(resultats) - len(lances)} non lancées (pas isolées).",
              "VERDICT : " + ("RIEN DE CASSÉ, on peut publier." if not mauvais else "NE PAS PUBLIER avant d'avoir regardé les séries ci-dessous."), ""]
    nb_repris = sum("repris" in r.get("sorte", "") for r in resultats)
    if nb_repris:
        lignes.insert(3, f"MODE RAPIDE : {nb_repris} essais repris tels quels (code inchangé depuis leur dernier passage vert). "
                         "Un essai repris a déjà réussi sur exactement ce code.")
    if mauvais:
        lignes.append("À REGARDER")
        for r in mauvais:
            lignes.append(f"- {r['nom']} : {r['bilan']}")
            lignes += ["    " + e for e in r["echecs"]]
        lignes.append("")
    if connus:
        lignes.append("ÉCHECS CONNUS (pas des défauts de Jarvis)")
        lignes += [f"- {r['nom']} : {r['connu']}" for r in connus] + [""]
    a_surveiller = instables(resultats)
    if a_surveiller:
        lignes.append(f"RÉUSSIES SEULEMENT AU SECOND ESSAI ({len(a_surveiller)}, instables : à surveiller)")
        for r in a_surveiller:
            lignes.append(f"- {r['nom']} : au premier essai : {r['premier_essai'].get('bilan')}")
            lignes += ["    " + e for e in r["premier_essai"].get("echecs") or []]
        lignes.append("")
    lignes.append("SÉRIES BONNES")
    lignes += [f"- {r['nom']} : {r['bilan']}" for r in bons]
    return "\n".join(lignes), mauvais, connus


PUBLICATION = r"C:\Jarvis-2-publication"


def empreinte_code(racine):
    """Empreinte de tous les programmes de Jarvis d'un dossier (fins de ligne ignorées) : dit exactement quel code a été essayé."""
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(racine, "jarvis_*.py"))):
        h.update(os.path.basename(f).encode())
        h.update(open(f, "rb").read().replace(b"\r\n", b"\n"))
    # 16/12/2026 (audit 2.13) : aussi les modules demandés (requirements*.txt), les essais publiés et le lanceur des
    # essais avec ses listes. Avant, un essai modifié ou affaibli ne remettait pas en cause le résultat de la suite.
    # Les essais du Centre de contrôle (ils citent « createur ») restent sur ce PC : ils ne comptent pas.
    aides = ("tous_les_essais.py", "lancer_dans_bac.py", "lancer_isole.py", "bac_a_sable.py", "anciens_dans_le_bac.json",
             "donnees_provisoires.json", "jamais_lances.json", "regulation_charge.py")
    essais = os.path.join(racine, "essais")
    autres = sorted(glob.glob(os.path.join(racine, "requirements*.txt")))
    for f in sorted(glob.glob(os.path.join(essais, "essai_*.py"))):
        with open(f, "rb") as x:
            if b"createur" not in x.read():
                autres.append(f)
    autres += [os.path.join(essais, a) for a in aides if os.path.isfile(os.path.join(essais, a))]
    for f in autres:
        h.update(os.path.relpath(f, racine).replace("\\", "/").encode())
        with open(f, "rb") as x:
            h.update(x.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def empreinte_essais(racine):
    """Empreinte de TOUS les essais et de leurs aides, dans tests et essais, y compris ceux qui restent sur ce PC (absents de
    empreinte_code). La même que dans createur\\publier.py. Un essai modifié, ajouté ou retiré après la suite : preuve périmée."""
    h = hashlib.sha256()
    for dossier in ("essais", "tests"):
        noms = [os.path.basename(f) for f in glob.glob(os.path.join(racine, dossier, "essai_*.py"))]
        for nom in sorted(noms) + sorted(a for a in AIDES if os.path.isfile(os.path.join(racine, dossier, a))):
            with open(os.path.join(racine, dossier, nom), "rb") as x:
                h.update(f"{dossier}/{nom}:{hashlib.sha256(x.read().replace(bytes([13, 10]), bytes([10]))).hexdigest()}|".encode())
    return h.hexdigest()


def fichiers_du_code(racine):
    """2.14 : l'empreinte de chaque fichier compté dans empreinte_code (pour dire LESQUELS ont changé)."""
    vus = {}
    for f in sorted(glob.glob(os.path.join(racine, "jarvis_*.py")) + glob.glob(os.path.join(racine, "requirements*.txt"))
                    + glob.glob(os.path.join(racine, "essais", "*.py")) + glob.glob(os.path.join(racine, "essais", "*.json"))
                    # les essais rangés seulement dans « tests » sont lancés eux aussi : changés en route, leur résultat ne vaut plus
                    + glob.glob(os.path.join(racine, "tests", "essai_*.py")) + [os.path.join(racine, "tests", a) for a in AIDES]):
        if os.path.basename(f) in ("tous_les_essais.json", "tous_les_essais_cache.json") or not os.path.isfile(f):
            continue                                 # résultats écrits par la suite elle-même
        try:
            with open(f, "rb") as x:
                vus[os.path.relpath(f, racine)] = hashlib.sha256(x.read().replace(b"\r\n", b"\n")).hexdigest()
        except OSError:
            vus[os.path.relpath(f, racine)] = "illisible"
    return vus


def code_inchange(debut, fichiers_debut):
    """2.14 (TonyNio) : le code essayé doit être le même au début et à la fin de la suite. S'il a changé pendant les
    essais (un fichier modifié pendant qu'ils tournaient), le résultat ne vaut pas pour le code actuel : la validation est
    bloquée (contrôle raté -> « NE PAS PUBLIER »)."""
    fin = empreinte_code(RACINE)
    r = {"nom": "code inchangé pendant la suite", "sorte": "contrôle", "code": 0, "s": 0, "echecs": []}
    apres = fichiers_du_code(RACINE)
    if fin == debut and apres == fichiers_debut:
        r.update(bon=True, bilan="même empreinte du code au début et à la fin (" + fin[:12] + ")")
    else:
        changes = sorted(n for n in set(fichiers_debut) | set(apres) if fichiers_debut.get(n) != apres.get(n))
        r.update(bon=False, code=1, bilan="le code a changé PENDANT les essais : validation bloquée, relancer la suite",
                 echecs=["changé : " + n for n in changes[:20]] or ["empreinte " + debut[:12] + " -> " + fin[:12]])
    return r


def infos_personnelles():
    """Niveau rapide : les mots privés (liste du Centre de contrôle) dans les fichiers qui partiraient et qui ont changé
    depuis la dernière publication. Repéré tout de suite, pas au moment de publier."""
    r = {"nom": "infos personnelles", "sorte": "contrôle", "bon": True, "code": 0, "echecs": [], "s": 0,
         "bilan": "aucune information personnelle dans le code modifié"}
    try:
        sys.path.insert(0, CREATEUR)
        import publier as P
        mots = re.compile("|".join(re.escape(m) for m in P.MOTS_PRIVES), re.I)
        trouves = []
        for f in (glob.glob(os.path.join(RACINE, "jarvis_*.py")) + glob.glob(os.path.join(ESSAIS, "*.py"))
                  + glob.glob(os.path.join(RACINE, "README*.md")) + glob.glob(os.path.join(RACINE, "installateur", "*"))):
            if not os.path.isfile(f) or f.lower().endswith(P.BINAIRES):
                continue
            texte = open(f, encoding="utf-8", errors="ignore").read()
            if os.path.dirname(f) == ESSAIS and "createur" in texte:
                continue                    # essai du Centre de contrôle : il reste sur ce PC, jamais publié
            pub = os.path.join(PUBLICATION, os.path.relpath(f, RACINE))
            ancien = open(pub, encoding="utf-8", errors="ignore").read() if os.path.isfile(pub) else ""
            if texte.replace("\r\n", "\n") == ancien.replace("\r\n", "\n"):
                continue
            nouveaux = set(m.lower() for m in mots.findall(texte)) - set(m.lower() for m in mots.findall(ancien))
            if nouveaux:
                trouves.append(os.path.relpath(f, RACINE) + " : " + ", ".join(sorted(nouveaux)))
        if trouves:
            r.update(bon=False, echecs=trouves[:8], bilan=f"{len(trouves)} fichier(s) avec une information personnelle nouvelle")
    except Exception as erreur:
        r.update(bon=None, bilan=f"non vérifié ({erreur})")
    return r


def compte_rendu(resultats, texte, mauvais):
    """Court : le verdict, seulement ce qui rate, et les essais les plus lents."""
    lignes = texte.splitlines()[:3 if not any("repris" in r.get("sorte", "") for r in resultats) else 4]
    for r in mauvais:
        lignes.append(f"  À REGARDER  {r['nom']} : {r['bilan']}")
        lignes += ["      " + e for e in (r.get("echecs") or [])[:4]]
    lents = sorted((r for r in resultats if r.get("s")), key=lambda r: -r["s"])[:5]
    if lents:
        lignes.append("Les plus lents : " + " ; ".join(f"{r['nom']} {r['s']} s" for r in lents))
    return "\n".join(lignes)


def retirer_ancienne_preuve(emp):
    """Un passage complet commence : l'ancienne preuve ne vaut plus. Avant, un passage interrompu, en erreur, ou dont le
    résultat n'avait pas pu être écrit laissait en place un ancien « bon » pour le même code. Une erreur arrête la suite."""
    if RAPIDE or MODIF:
        return
    dossiers = [RACINE]
    if (os.path.isdir(os.path.join(RACINE, "createur")) and os.path.isdir(os.path.join(RACINE, ".git"))
            and os.path.normcase(os.path.abspath(RACINE)) != os.path.normcase(os.path.abspath(PUBLICATION))
            and os.path.isdir(os.path.join(PUBLICATION, "outils")) and empreinte_code(PUBLICATION) == emp):
        dossiers.append(PUBLICATION)
    for d in dossiers:
        if os.path.isdir(os.path.join(d, "outils")):
            with open(os.path.join(d, "outils", "suite.json"), "w", encoding="utf-8") as f:
                json.dump({"integrale": False, "bon": False, "en_cours": True, "empreinte_code": emp, "series": 0,
                           "a_regarder": ["passage commencé, pas encore fini"], "date": time.strftime("%d/%m/%Y %H:%M")},
                          f, ensure_ascii=False, indent=1)


def ecrire_resultat(resultats, texte, mauvais, emp_essayee=None, emp_essais=None):
    """La suite écrit elle-même son résultat (plus de copie à la main). Passage COMPLET : outils\\suite.txt et suite.json
    (date, version, empreinte du code essayé), aussi dans le dossier de publication quand son code est le même.
    Passage rapide : outils\\suite_rapide.txt seulement (il ne permet pas de publier)."""
    # Un passage de développement ne peut pas valider une publication.
    complet = not RAPIDE and not MODIF
    integrale = complet and not any("repris" in str(r.get("sorte", "")) or "repris_de" in r or "vert_le" in r
                                    or r.get("connu") for r in resultats)
    # 06/12/2026 : le résultat part sur GitHub avec le code ; le dossier Windows de l'utilisateur (son nom de compte) n'y
    # figure jamais : il devient %USERPROFILE% (nom long et nom court « XXXXXX~1 »)
    try:
        profil = os.path.expanduser("~")
        courts = {profil}
        try:
            import ctypes
            tampon_ = ctypes.create_unicode_buffer(520)
            if ctypes.windll.kernel32.GetShortPathNameW(profil, tampon_, 520):
                courts.add(tampon_.value)
        except Exception:
            pass
        for p in sorted(courts, key=len, reverse=True):
            if p and len(p) > 3:
                texte = re.sub(re.escape(p), "%USERPROFILE%", texte, flags=re.I)
    except Exception:
        pass
    try:
        os.makedirs(os.path.join(RACINE, "outils"), exist_ok=True)
        if not complet:
            open(os.path.join(RACINE, "outils", "suite_rapide.txt"), "w", encoding="utf-8").write(texte)
            return
        emp = emp_essayee or empreinte_code(RACINE)      # le code essayé, pas celui présent au moment d'écrire
        tampon = {"integrale": integrale, "quand": time.time(), "date": time.strftime("%d/%m/%Y %H:%M"), "empreinte_code": emp, "bon": not mauvais,
                  "series": sum(r["bon"] is not None for r in resultats), "a_regarder": [r["nom"] for r in mauvais],
                  "instables": [r["nom"] for r in instables(resultats)],
                  "empreinte_essais": emp_essais, "connus": [r["nom"] for r in resultats if r.get("connu")],
                  "non_lances": sorted(r["nom"] for r in resultats if r["bon"] is None)}      # 16/12/2026 : gardés
        dossiers = [RACINE]
        # 19/12/2026 (2.17, objectif 22) : seul le dossier de DÉVELOPPEMENT (celui qui a le Centre, « createur ») recopie
        # son résultat dans le dossier de publication. Avant, une copie propre du dépôt (essais « comme GitHub ») avait
        # la même empreinte et y avait écrit SON résultat à la place de celui de la suite officielle.
        # 20/12/2026 : et le vrai dépôt a un dossier .git ; une copie de travail peut avoir « createur » sans tous les essais.
        if (os.path.isdir(os.path.join(RACINE, "createur")) and os.path.isdir(os.path.join(RACINE, ".git"))
                and os.path.normcase(os.path.abspath(RACINE)) != os.path.normcase(os.path.abspath(PUBLICATION))
                and os.path.isdir(os.path.join(PUBLICATION, "outils"))):
            if empreinte_code(PUBLICATION) == emp:
                dossiers.append(PUBLICATION)
            else:
                print("(Le code du dossier de publication est différent de celui essayé : résultat non copié là-bas.)")
        for d in dossiers:
            open(os.path.join(d, "outils", "suite.txt"), "w", encoding="utf-8").write(texte)
            json.dump(tampon, open(os.path.join(d, "outils", "suite.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except OSError as erreur:
        print("(Résultat non écrit :", erreur, ")")


def fenetre(resultats):
    import tkinter as tk
    texte, mauvais, connus = resume(resultats)
    f = tk.Tk()
    f.title("Jarvis - tous les essais")
    f.geometry(f"{min(1050, f.winfo_screenwidth() - 80)}x{min(760, f.winfo_screenheight() - 120)}+40+40")
    f.minsize(480, 320)
    haut = tk.Frame(f)
    haut.pack(fill="x", padx=8, pady=6)
    couleur = "#2e7d32" if not mauvais else "#c62828"
    tk.Label(haut, text=texte.splitlines()[2], font=("Segoe UI", 12, "bold"), fg=couleur).pack(side="left")

    def copier():
        f.clipboard_clear()
        f.clipboard_append(texte)
        b.config(text="Copié ✓")

    b = tk.Button(haut, text="Copier", font=("Segoe UI", 11, "bold"), bg="#2e7d32", fg="white", command=copier)
    b.pack(side="right")
    zone = tk.Text(f, wrap="word", font=("Consolas", 10), padx=8, pady=6)
    barre = tk.Scrollbar(f, command=zone.yview)
    zone.configure(yscrollcommand=barre.set)
    barre.pack(side="right", fill="y")
    zone.pack(fill="both", expand=True, padx=(8, 0), pady=(0, 8))
    zone.tag_configure("vert", background="#e3f4e5")
    zone.tag_configure("rouge", background="#fbdcdc")
    zone.tag_configure("orange", background="#fff0d0")
    zone.tag_configure("gris", foreground="#777777")
    zone.insert("end", "\n".join(texte.splitlines()[:3]) + "\n\n")
    for r in sorted(resultats, key=lambda r: (r["bon"] is None, r["bon"] is True, r["nom"])):
        etat, marque = (("BON ", "vert") if r["bon"] else ("non lancé", "gris") if r["bon"] is None
                        else ("connu", "orange") if r.get("connu") else ("À VOIR", "rouge"))
        zone.insert("end", f"{etat:<10}{r['nom']:<38}{r['bilan']}\n", marque)
        for e in ([r.get("connu")] if r.get("connu") else r["echecs"] if r["bon"] is False else []):
            zone.insert("end", f"{'':<10}  {e}\n", marque)
    zone.configure(state="disabled")
    f.mainloop()


if __name__ == "__main__":
    if "--verifier-inventaire" in sys.argv:
        try:
            verifier_inventaire()
        finally:
            shutil.rmtree(DOSSIER_DONNEES)
            shutil.rmtree(DOSSIER_ADRESSES)
        sys.exit(0)
    if "--montrer" in sys.argv:                    # rouvre la fenêtre sur les derniers résultats, sans rien relancer
        fenetre(json.load(open(os.path.join(ICI, "tous_les_essais.json"), encoding="utf-8")))
        sys.exit(0)
    _debut = time.time()
    prendre_verrou()                               # 16/12/2026 : jamais deux passages en même temps
    _ANCIEN_PASSAGE = ancienne_progression() if REPRENDRE else None
    # La cible explicite permet à l'Observatoire de garder chaque suite avec la bonne version.
    with open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8-sig") as source_jarvis:
        _cible = re.search(r'(?m)^VERSION\s*=\s*"([\d.]+)"', source_jarvis.read())
    progression(etat="en_cours", version_cible=_cible[1] if _cible else "", pid=os.getpid(), debut=_debut, debut_texte=time.strftime("%d/%m/%Y %H:%M:%S"),
                phase="préparation", total=0, faits=0, ok=0, non=0, en_cours={}, resultats={},
                options=[a for a in sys.argv[1:] if a.startswith("--")], en_meme_temps=EN_MEME_TEMPS,
                empreinte_code=empreinte_code(RACINE), code_sortie=None)
    _code_sortie = 3
    _EMP_ESSAIS = empreinte_essais(RACINE)
    _EMP_DEBUT, _FICHIERS_DEBUT = empreinte_code(RACINE), fichiers_du_code(RACINE)   # 2.14 : comparés à la fin
    try:
        retirer_ancienne_preuve(_EMP_DEBUT)
        res = tout()
        res.append(code_inchange(_EMP_DEBUT, _FICHIERS_DEBUT))
        if MODIF or RAPIDE or "--validation-integrale" in sys.argv:
            controle_prive = infos_personnelles()
            if "--validation-integrale" in sys.argv and controle_prive.get("bon") is None:
                controle_prive.update(bon=False, code=1, echecs=[controle_prive["bilan"]])
            res.append(controle_prive)
        texte, mauvais, connus = resume(res)
        _duree = f"Durée totale : {(time.time() - _debut) / 60:.1f} min (jusqu’à {EN_MEME_TEMPS} essais à la fois)."
        print("\n" + compte_rendu(res, texte, mauvais) + "\n" + _duree)
        ecrire_resultat(res, texte + "\n" + _duree + "\n", mauvais, _EMP_DEBUT, _EMP_ESSAIS)
        _code_sortie = 1 if mauvais else 0
        progression(etat="fini", phase="fini", code_sortie=_code_sortie, fin=time.time(), regulation=(REGULATEUR.bilan() if REGULATEUR else None),
                    fin_texte=time.strftime("%d/%m/%Y %H:%M:%S"), duree_min=round((time.time() - _debut) / 60, 1),
                    bilan=compte_rendu(res, texte, mauvais) + "\n" + _duree, a_regarder=[r["nom"] for r in mauvais],
                    instables=[r["nom"] for r in instables(res)])
    except SystemExit:
        raise
    except BaseException as _erreur:               # une erreur du lanceur : notée, jamais silencieuse
        progression(etat="erreur", phase="erreur", code_sortie=3, erreur=f"{type(_erreur).__name__}: {_erreur}"[:300],
                    fin_texte=time.strftime("%d/%m/%Y %H:%M:%S"))
        raise
    finally:
        rendre_verrou()
    if "--sans-fenetre" not in sys.argv:
        subprocess.Popen([PYTHON.replace("python.exe", "pythonw.exe"), os.path.abspath(__file__), "--montrer"], creationflags=0x08000000)
    sys.exit(_code_sortie)
