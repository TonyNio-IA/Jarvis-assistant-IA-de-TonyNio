# -*- coding: utf-8 -*-
"""2.17 : diagnostic des échecs d'association (télé, Apple TV, Home Assistant) et des commandes de la maison réellement
relues. Codes fixes seulement, jamais de donnée libre ; aucun diagnostic ne change une action ; un outil lancé dans sa
propre fenêtre (sous-processus) ne note rien sans l'accord transmis par Jarvis et ne crée aucune préférence.
Logement, télé et Apple TV FICTIFS, faux serveur en mémoire : aucun réseau, aucun appareil, aucun coffre, aucune saisie
réelle ; données et journal dans un dossier provisoire."""
import builtins, contextlib, io, os, sys, tempfile, types
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tests"))
sys.path.insert(0, str(RACINE))
os.environ.setdefault("JARVIS_STYLE_ESSAI", "naturel")
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_maison as h
import jarvis_rapports as R

ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""))
    sys.stdout.flush()

notes = []
casse = [False]
def temoin(*arguments, **options):
    notes.append((arguments, options))
    if casse[0]:
        raise RuntimeError("diagnostic en panne")
vrai_diagnostic = R.diagnostic
R.diagnostic = temoin
def codes():
    return [a for a, _ in notes]

# ------------------------------------------------------------------ 1. commandes de la maison relues sur l'appareil
etat, actions, panne, sourd, mouvement = {}, [], [None], [False], [False]
def remise():
    etat.clear()
    etat.update({"light.salon": {"entity_id": "light.salon", "state": "off", "attributes": {"brightness": 0}},
                 "media_player.salon": {"entity_id": "media_player.salon", "state": "on", "attributes": {"volume_level": 0.2}},
                 "cover.salon": {"entity_id": "cover.salon", "state": "closed", "attributes": {"current_position": 0, "supported_features": 15}},
                 "vacuum.robot": {"entity_id": "vacuum.robot", "state": "docked", "attributes": {"supported_features": 8192 | 16 | 8 | 4}}})
    del actions[:], notes[:]
    panne[0], sourd[0], mouvement[0], casse[0] = None, False, False, False
def appel(cfg, chemin, donnees=None):
    if panne[0]:
        raise panne[0]
    if donnees is None:
        return etat[chemin.split("/")[-1]]
    service = chemin.split("/")[-1]
    actions.append(service)
    e = etat[donnees["entity_id"]]
    if sourd[0]:
        return []
    if service == "turn_on":
        e["state"] = "on"
        if "brightness_pct" in donnees:
            e["attributes"]["brightness"] = donnees["brightness_pct"] * 255 / 100
    elif service == "turn_off":
        e["state"] = "off"
    elif service == "volume_set":
        e["attributes"]["volume_level"] = donnees["volume_level"]
    elif service == "open_cover":
        e["state"] = "opening" if mouvement[0] else "open"
    elif service == "close_cover":
        e["state"] = "closed"
    elif service == "start":
        e["state"] = "cleaning"
    return []
h.appel = appel
CFG = {"appareils": {}}
N = h._Niveau

def essai(nom, faire, attendu, **reglages):
    remise()
    panne[0], sourd[0], mouvement[0] = reglages.get("panne"), reglages.get("sourd", False), reglages.get("mouvement", False)
    if "avant" in reglages:
        reglages["avant"]()
    try:
        resultat = faire()
    except Exception as erreur:
        resultat = type(erreur).__name__
    verifier(codes() == attendu and all(not o for _, o in notes), f"{nom} : diagnostic {attendu or 'aucun'}", f"{codes()} {resultat}")
    return resultat

C, NC, E = ("maison", "confirme"), ("maison", "non_confirme"), ("maison", "erreur")
essai("lumière allumée, relue allumée", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True), [C])
essai("lumière réglée à 40 %, relue", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True, N(("", "40", "%"))), [C])
essai("volume réglé, relu", lambda: h._agir(CFG, "tele salon", "media_player.salon", "media_player", True, N(("", "30", "%")), True), [C])
essai("ordre envoyé, appareil inchangé", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True), [NC], sourd=True)
essai("niveau envoyé, non relu", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True, N(("", "40", "%"))), [NC], sourd=True)
essai("serveur en panne", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True), [E], panne=OSError("refusé https://maison.fictive jeton-secret"))
essai("réglage non pris en charge (aucun ordre)", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", False, N(("", "40", "%"))), [])
essai("volet ouvert, relu ouvert", lambda: h._volet(CFG, "volet salon", "cover.salon", "open_cover"), [C])
essai("volet en cours d'ouverture (fin non attendue)", lambda: h._volet(CFG, "volet salon", "cover.salon", "open_cover"), [], mouvement=True)
essai("volet déjà fermé (aucun ordre)", lambda: h._volet(CFG, "volet salon", "cover.salon", "close_cover"), [])
essai("volet sourd", lambda: h._volet(CFG, "volet salon", "cover.salon", "open_cover"), [NC], sourd=True)
essai("volet : serveur en panne", lambda: h._volet(CFG, "volet salon", "cover.salon", "open_cover"), [E], panne=OSError("x"))
essai("aspirateur lancé, relu en marche", lambda: h._aspirateur(CFG, "aspirateur maison", "vacuum.robot", "start"), [C])
essai("aspirateur sourd", lambda: h._aspirateur(CFG, "aspirateur maison", "vacuum.robot", "start"), [NC], sourd=True)
essai("aspirateur déjà à sa base (aucun ordre)", lambda: h._aspirateur(CFG, "aspirateur maison", "vacuum.robot", "return_to_base"), [])
essai("variation « baisse » relue", lambda: h._varier(CFG, "lumiere salon", "light.salon", True, False), [C])

# le diagnostic ne gêne jamais l'action : mêmes ordres, mêmes réponses, même s'il tombe en panne
for nom, faire in (("allumage", lambda: h._agir(CFG, "lumiere salon", "light.salon", "light", True)),
                   ("volet", lambda: h._volet(CFG, "volet salon", "cover.salon", "open_cover")),
                   ("aspirateur", lambda: h._aspirateur(CFG, "aspirateur maison", "vacuum.robot", "start"))):
    remise(); sain, ordres = faire(), list(actions)
    remise(); casse[0] = True
    try:
        malgre = faire()
    except Exception as erreur:
        malgre = erreur
    verifier(malgre == sain and actions == ordres and len(notes) == 1, f"{nom} : diagnostic en panne, action et réponse identiques", f"{sain} / {malgre}")
remise(); panne[0] = OSError("origine"); casse[0] = True
try:
    h._agir(CFG, "lumiere salon", "light.salon", "light", True); leve = None
except Exception as erreur:
    leve = erreur
verifier(leve is panne[0], "erreur de la maison : c'est bien elle qui remonte, pas celle du diagnostic", repr(leve))
remise()
for famille, code in (("maison", "autre"), ("association", "tv_code; rm"), ("libre", "confirme"), ("maison", "https://maison.fictive"), ("association", None)):
    h.diagnostic(famille, code)
verifier(not notes, "un code inconnu ou une donnée libre n'est jamais transmis", codes())
h.diagnostic("association", "maison_erreur")
verifier(codes() == [("association", "maison_erreur")] and not notes[0][1], "un code connu est transmis seul, sans mesure ni texte", notes)

# ------------------------------------------------------------------ 2. association Home Assistant (jarvis_maison.associer)
import jarvis_enfant, jarvis_extras, jarvis_mails, jarvis_assistants, getpass
h._verifier_contexte = lambda: None                    # l'accès réel reste impossible : appel() est le faux serveur
jarvis_mails.profil_actif = lambda: "fictif"
jarvis_assistants.chiffrer_cle = lambda texte: "chiffre"
getpass.getpass = lambda *a: "jeton-fictif-secret"
adulte = {"enfant": False, "invite": False}
jarvis_enfant.actif = lambda: adulte["enfant"]
jarvis_extras.invite = lambda: adulte["invite"]
def associer(saisies, **reglages):
    remise()
    adulte.update(enfant=reglages.get("enfant", False), invite=reglages.get("invite", False))
    panne[0] = reglages.get("panne")
    etats = [{"entity_id": "light.salon", "state": "off"}]
    h.appel = (lambda cfg, chemin, donnees=None: etats) if not panne[0] else appel
    file = list(saisies)
    vraie = builtins.input
    builtins.input = lambda *a: file.pop(0)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            h.associer()
        return None
    except Exception as erreur:
        return erreur
    finally:
        builtins.input = vraie
        h.appel = appel
        adulte.update(enfant=False, invite=False)
A = ("association", "maison_erreur")
e = associer(["https://maison.fictive"], panne=OSError("refus https://maison.fictive jeton-fictif-secret"))
verifier(isinstance(e, OSError) and codes() == [A], "serveur injoignable pendant l'association : maison_erreur, erreur inchangée", f"{e!r} {codes()}")
e = associer(["http://maison.fictive/chemin"])
verifier(isinstance(e, ValueError) and codes() == [A], "adresse refusée : maison_erreur", f"{e!r} {codes()}")
e = associer(["https://maison.fictive", "1", "salon", "", "oui"])
verifier(e is None and not notes and (Path(b.DOSSIER) / "Jarvis" / "maison").is_dir(), "association réussie : aucun diagnostic", f"{e!r} {codes()}")
e = associer(["https://maison.fictive", "", ""])
verifier(e is None and not notes, "association abandonnée par la personne : aucun diagnostic", f"{e!r} {codes()}")
for mode in ("enfant", "invite"):
    e = associer(["https://maison.fictive"], **{mode: True})
    verifier(isinstance(e, ValueError) and not notes, f"mode {mode} : refus comme avant, aucun diagnostic", f"{e!r} {codes()}")
verifier(not any("fictif" in str(n) or "maison.fictive" in str(n) for n in notes), "aucun jeton ni adresse dans un diagnostic")

# ------------------------------------------------------------------ 3. association de la télé (script, faux Player)
class InvalidAuth(Exception): pass
class CannotConnect(Exception): pass
class ConnectionClosed(Exception): pass
scenario = {}
class FauxPlayer:
    def __init__(self, *a): self.associe = False
    async def async_generate_cert_if_missing(self): pass
    async def async_connect(self):
        if scenario.get("injoignable"): raise CannotConnect("192.168.0.99 refusé")
        if not self.associe: raise InvalidAuth()
    def disconnect(self): pass
    async def async_start_pairing(self): pass
    async def async_finish_pairing(self, code):
        suite = scenario["codes"].pop(0)
        if suite == "refus": raise InvalidAuth()
        if suite == "ferme": raise ConnectionClosed()
        self.associe = True
sys.modules["androidtvremote2"] = types.SimpleNamespace(AndroidTVRemote=FauxPlayer, InvalidAuth=InvalidAuth,
                                                        CannotConnect=CannotConnect, ConnectionClosed=ConnectionClosed)
def derouler(coroutine):
    """Le bac à sable interdit toute connexion, même celle de la boucle asyncio : la coroutine est déroulée à la main
    (tout ce qu'elle attend est fictif et répond tout de suite)."""
    try:
        coroutine.send(None)
    except StopIteration as fin:
        return fin.value
    raise RuntimeError("une attente réelle a été demandée")
async def _tout_de_suite(*a, **k):
    return None
async def _saisie(executeur, fonction, *arguments):
    return fonction(*arguments)
fausse_boucle = types.SimpleNamespace(run_in_executor=_saisie)
faux_asyncio = types.SimpleNamespace(run=derouler, sleep=_tout_de_suite, get_running_loop=lambda: fausse_boucle)
import jarvis_tele, jarvis_associer_tele as T
T.asyncio = faux_asyncio
T.os = types.SimpleNamespace(makedirs=lambda *a, **k: None, path=os.path)
def lancer(module, saisie="123456"):
    del notes[:]
    vraie = builtins.input
    builtins.input = lambda *a: saisie
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            module.main()
    finally:
        builtins.input = vraie
    return codes()
def tele(ip="192.168.0.99", **s):
    scenario.clear(); scenario.update(s)
    jarvis_tele.adresse = lambda appareil=None: ip
    jarvis_tele._adresse_freebox = lambda appareil=None: ip          # 2.23 : la Freebox d'abord, puis la recherche sur le réseau
    import jarvis_tele_reseau; jarvis_tele_reseau.chercher = lambda *a, **k: []
    return lancer(T)
verifier(tele(ip=None) == [("association", "tv_injoignable")], "télé introuvable sur le réseau : tv_injoignable", codes())
verifier(tele(injoignable=True) == [("association", "tv_injoignable")], "télé injoignable : tv_injoignable", codes())
verifier(tele(codes=["refus", "refus", "refus"]) == [("association", "tv_code")], "trois codes refusés : tv_code, une seule fois", codes())
verifier(tele(codes=["ferme", "ferme", "ferme"]) == [("association", "tv_fermee")], "fenêtre du code fermée par la télé : tv_fermee", codes())
verifier(tele(codes=["refus", "ferme", "refus"]) == [("association", "tv_code"), ("association", "tv_fermee")], "échecs mêlés : les deux codes", codes())
verifier(tele(codes=["refus", "bon"]) == [], "un code mal tapé puis l'association réussie : aucun diagnostic", codes())
verifier(tele(codes=["bon"]) == [], "association réussie : aucun diagnostic", codes())
casse[0] = True
tele(codes=["refus", "refus", "refus"])
verifier(len(notes) == 1, "diagnostic en panne : l'outil va au bout sans erreur")
casse[0] = False
verifier(not any("123456" in str(n) or "192.168" in str(n) for n in notes), "ni le code tapé ni l'adresse dans un diagnostic")

# ------------------------------------------------------------------ 4. association de l'Apple TV (script, fausse Apple TV)
class FausseAssociation:
    def __init__(self): self.has_paired = False; self.service = types.SimpleNamespace(credentials="cle-secrete-fictive")
    async def begin(self):
        if scenario["suite"][0] == "erreur": scenario["suite"].pop(0); raise OSError("10.0.0.9 cle-secrete-fictive")
    def pin(self, code): pass
    async def finish(self): self.has_paired = scenario["suite"].pop(0) == "bon"
    async def close(self): pass
async def faux_scan(loop, hosts=None, timeout=5):
    return [] if scenario.get("muette") else [types.SimpleNamespace(name="Apple TV fictive", get_service=lambda p: p == "Companion")]
async def faux_pair(conf, protocole, loop, name=""):
    return FausseAssociation()
pyatv = types.ModuleType("pyatv"); pyatv.scan, pyatv.pair = faux_scan, faux_pair
const = types.ModuleType("pyatv.const"); const.Protocol = types.SimpleNamespace(Companion="Companion", AirPlay="AirPlay")
sys.modules["pyatv"], sys.modules["pyatv.const"] = pyatv, const
import jarvis_appletv, jarvis_associer_appletv as P
ranges, traces = [], []
P.ranger = lambda *a: ranges.append(a) or True         # jamais le vrai coffre de Windows
P.lire = lambda cible: next((secret for nom, _, secret in ranges if cible == nom), "")
P._journal = lambda texte: traces.append(texte)        # jamais le vrai jarvis.log
P.asyncio = faux_asyncio
def apple(ip="10.0.0.9", **s):
    scenario.clear(); scenario.update(s); del ranges[:]
    jarvis_appletv.adresse = lambda: ip
    return lancer(P, "1234")
AC, AE = ("association", "apple_code"), ("association", "apple_erreur")
verifier(apple(ip=None) == [AE], "Apple TV introuvable : apple_erreur", codes())
verifier(apple(muette=True) == [AE], "Apple TV muette : apple_erreur", codes())
verifier(apple(suite=["refus", "refus", "refus"]) == [AC] and not ranges, "trois codes refusés : apple_code, rien de rangé", f"{codes()} {ranges}")
verifier(apple(suite=["erreur", "erreur", "erreur"]) == [AE], "erreurs de l'Apple TV : apple_erreur", codes())
verifier(apple(suite=["refus", "erreur", "refus"]) == [AC, AE], "échecs mêlés : les deux codes", codes())
verifier(apple(suite=["refus", "bon"]) == [] and len(ranges) == 1, "un code mal tapé puis l'association réussie : aucun diagnostic", f"{codes()} {ranges}")
verifier(not any("1234" in str(n) or "secrete" in str(n) or "10.0.0" in str(n) for n in notes), "ni code, ni clé, ni adresse dans un diagnostic")

verifier(not any("1234" in t or "secrete" in t or "10.0.0" in t for t in traces), "journal local sans code, sans clé ni adresse")
P.ranger = lambda *a: False
verifier(apple(suite=["bon"]) == [AE] and not ranges, "Windows refuse la sauvegarde, aucune réussite annoncée")
P.ranger = lambda *a: ranges.append(a) or True
P.lire = lambda cible: ""
verifier(apple(suite=["bon"]) == [AE] and len(ranges) == 1, "liaison illisible après écriture, sans nouvel essai du code")

# ------------------------------------------------------------------ 5. outil autonome : accord transmis, préférences
absent = os.path.join(tempfile.mkdtemp(prefix="essai_diag_"), "rapports.json")
vrai_fichier, vrai_autonome = h._preferences_rapports, h._outil_autonome
h._outil_autonome = lambda: True
os.environ.pop(h.MARQUE_ACCORD, None)
del notes[:]; h.diagnostic("association", "tv_code")
verifier(not notes, "outil autonome sans accord transmis : rien n'est noté")
os.environ[h.MARQUE_ACCORD] = "oui"
h.diagnostic("association", "tv_code")
verifier(not notes, "outil autonome, marque d'accord inexacte : rien n'est noté")
os.environ[h.MARQUE_ACCORD] = "complet"
os.environ["JARVIS_DIAGNOSTIC_SESSION"] = __file__
h._preferences_rapports = lambda: absent
h.diagnostic("association", "tv_code")
verifier(not notes and not os.path.exists(absent), "outil autonome, accord transmis mais aucune préférence sur ce PC : rien noté, rien créé")
import json
for contenu, quoi in (("", "illisibles"), (json.dumps({"niveau": "technique"}), "au niveau « technique »")):
    with open(absent, "w", encoding="utf-8") as f:
        f.write(contenu)
    h.diagnostic("association", "tv_code")
    verifier(not notes and open(absent, encoding="utf-8").read() == contenu, f"outil autonome, préférences {quoi} : rien noté, fichier intact")
with open(absent, "w", encoding="utf-8") as f:
    json.dump({"niveau": "complet"}, f)
h.diagnostic("association", "tv_code")
h._preferences_rapports = vrai_fichier
verifier(codes() == [("association", "tv_code")], "outil autonome, accord transmis et « complet » déjà écrit : le code est transmis", codes())
os.environ.pop(h.MARQUE_ACCORD, None)
h._outil_autonome = vrai_autonome
verifier(h._outil_autonome() is False, "un essai ou Jarvis lui-même n'est pas pris pour un outil autonome")

# Le vrai sous-processus est vérifié à part (essai_diagnostic_sous_processus_217.py) : le bac à sable les interdit.
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
