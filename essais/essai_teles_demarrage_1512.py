# -*- coding: utf-8 -*-
"""15/12/2026 - la préparation des télés au démarrage de Jarvis.
Une fausse Freebox et de fausses télés (aucune vraie connexion) : chaque télé est préparée à part et en même temps,
une télé éteinte n'est pas attendue, la cause est dite en clair une seule fois, la préparation se met en pause après
3 démarrages ratés, et une adresse périmée est corrigée au moment d'une demande. Le vrai dossier « tele » n'est pas touché."""
import asyncio, contextlib, io, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_freebox
import jarvis_tele as T

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


D = tempfile.mkdtemp(prefix="essai_teles_")
T.DOSSIER_CERT = D
T.FICHIER_PREPARATION = os.path.join(D, "preparation.json")
T.CERT = os.path.join(D, "cert.pem")
T.CLE = os.path.join(D, "key.pem")
for f in (T.CERT, T.CLE):
    open(f, "w").close()

HOTES = []
jarvis_freebox._lire = lambda chemin, *a, **k: list(HOTES)


def hote(nom, ip, joignable=True, player=False):
    h = {"primary_name": nom, "l3connectivities": [{"af": "ipv4", "addr": ip, "active": True, "reachable": joignable}]}
    if player:
        h["host_type"] = "freebox_pop"
    return h


COMPORTEMENT = {}        # ip -> "ok" | "lent" | "refus"
CONNEXIONS = []


class FausseTele:
    is_on = True

    def send_key_command(self, k):
        pass

    def send_launch_app_command(self, a):
        pass

    def disconnect(self):
        pass


async def fausse_connexion(ip):
    CONNEXIONS.append(ip)
    c = COMPORTEMENT.get(ip, "lent")
    if c == "lent":
        await asyncio.wait_for(asyncio.sleep(30), timeout=2)          # comme une télé qui ne répond pas
    if c == "refus":
        raise ConnectionRefusedError(10061, "refus")
    return FausseTele()


T._connexion = fausse_connexion
T.teles = lambda: [{"nom": "de la chambre", "appareil": "TeleSalon", "associee": True}]


def reinit():
    T._memo.update(ip=None, quand=0.0)
    T._memos.clear()
    CONNEXIONS.clear()


def demarrer():
    """Un démarrage de Jarvis : prépare toutes les télés et attend la fin. Renvoie (durée, ce qui est écrit)."""
    reinit()
    sortie = io.StringIO()
    debut = time.time()
    with contextlib.redirect_stdout(sortie):
        for fil in T.prechauffer():
            fil.join(20)
    return time.time() - debut, sortie.getvalue()


# --- 1. une télé muette ne fait plus attendre l'autre (préparées en même temps)
HOTES[:] = [hote("Freebox Player POP", "10.0.0.2", player=True), hote("TeleSalon", "10.0.0.3")]
COMPORTEMENT.update({"10.0.0.2": "lent", "10.0.0.3": "ok"})
debut = time.time()
fin_tele = {}
vrai = T.preparer_une


def mesure(appareil=None, delai=15):
    r = vrai(appareil, delai)
    fin_tele[appareil or "player"] = time.time() - debut
    return r


T.preparer_une = mesure
duree, texte = demarrer()
T.preparer_une = vrai
verifier(fin_tele.get("TeleSalon", 99) < 1.0, f"la TeleSalon est prête en {fin_tele.get('TeleSalon', 99):.2f} s sans attendre le Player muet")
verifier(texte.count("Télé (préparation)") == 1 and "Player : elle ne répond pas" in texte,
         "la cause est dite en clair : " + texte.strip().splitlines()[0])

# --- 2. la Freebox dit la télé éteinte : pas d'essai de connexion du tout
HOTES[:] = [hote("Freebox Player POP", "10.0.0.2", player=True), hote("TeleSalon", "10.0.0.3", joignable=False)]
os.remove(T.FICHIER_PREPARATION)
COMPORTEMENT.update({"10.0.0.2": "ok"})
duree, texte = demarrer()
verifier("10.0.0.3" not in CONNEXIONS, "télé injoignable d'après la Freebox : aucune connexion essayée")
verifier("TeleSalon : éteinte ou en veille profonde" in texte, "dit : éteinte ou en veille profonde")
verifier(duree < 1.0, f"démarrage sans attente ({duree:.2f} s)")

# --- 3. même cause au démarrage suivant : rien de plus dans le journal ; pause après 3 ; silence en pause
duree, texte2 = demarrer()
verifier("TeleSalon" not in texte2, "2e démarrage, même cause : rien de répété dans le journal")
duree, texte3 = demarrer()
verifier("24 heures" in texte3, "3e démarrage raté : la préparation se met en pause (dit une fois)")
HOTES[:] = [hote("Freebox Player POP", "10.0.0.2", player=True), hote("TeleSalon", "10.0.0.3", joignable=True)]
COMPORTEMENT["10.0.0.3"] = "lent"
duree, texte4 = demarrer()
verifier("10.0.0.3" not in CONNEXIONS and "TeleSalon" not in texte4, "en pause : ni essai, ni ligne dans le journal")

# --- 4. une demande réussie remet tout à zéro
COMPORTEMENT["10.0.0.3"] = "ok"
reinit()
reussi, message = T.executer([("touche", "KEYCODE_HOME")], {"nom": "de la chambre", "appareil": "TeleSalon", "associee": True})
verifier(reussi and "TeleSalon" not in T._etat_preparation(), "une demande réussie : la préparation reprend au prochain démarrage")
duree, texte5 = demarrer()
verifier("10.0.0.3" in CONNEXIONS, "elle est de nouveau préparée au démarrage")

# --- 5. une cause qui change est redite ; le retour à la normale est dit
COMPORTEMENT["10.0.0.3"] = "refus"
duree, texte6 = demarrer()
verifier("refuse la connexion" in texte6, "nouvelle cause (refus) : dite")
COMPORTEMENT["10.0.0.3"] = "ok"
duree, texte7 = demarrer()
verifier("TeleSalon : de nouveau joignable" in texte7, "elle répond de nouveau : c'est dit une fois")

# --- 6. une adresse périmée est corrigée pendant une demande
reinit()
T._memos["TeleSalon"] = ("10.0.0.9", time.time())             # l'ancienne adresse, encore gardée
COMPORTEMENT.update({"10.0.0.9": "refus", "10.0.0.3": "ok"})
sortie = io.StringIO()
with contextlib.redirect_stdout(sortie):
    reussi, message = T.executer([("touche", "KEYCODE_HOME")], {"nom": "de la chambre", "appareil": "TeleSalon", "associee": True})
verifier(reussi and CONNEXIONS[-1] == "10.0.0.3", "adresse changée : nouvel essai à la bonne adresse, réussi")
verifier("changé d'adresse" in sortie.getvalue(), "c'est noté dans le journal")
reinit()
COMPORTEMENT["10.0.0.3"] = "refus"
with contextlib.redirect_stdout(io.StringIO()):
    reussi, message = T.executer([("touche", "KEYCODE_HOME")], {"nom": "de la chambre", "appareil": "TeleSalon", "associee": True})
verifier(not reussi and "ne répond pas" in message, "même adresse et toujours en panne : message habituel")

# --- 6 bis. la connexion tombe au milieu d'une série de touches : on reprend APRÈS ce qui est parti
class TeleQuiTombe(FausseTele):
    def __init__(self, tomber_apres):
        self.envoyees, self.tomber_apres = ENVOYEES, tomber_apres

    def send_key_command(self, k):
        if len(self.envoyees) == self.tomber_apres:
            self.tomber_apres = -1
            raise ConnectionResetError("connexion perdue")
        self.envoyees.append(k)


ENVOYEES = []
SUITE = []


async def connexion_qui_tombe(ip):
    t = TeleQuiTombe(SUITE.pop(0) if SUITE else -1)
    return t


T._connexion = connexion_qui_tombe
reinit()
T._memos["TeleSalon"] = ("10.0.0.3", time.time())
SUITE[:] = [3]                                  # la 4e touche fait tomber la connexion
with contextlib.redirect_stdout(io.StringIO()):
    reussi, _ = T.executer([("touche", "VOLUME_UP")] * 5, {"nom": "de la chambre", "appareil": "TeleSalon", "associee": True})
verifier(reussi and ENVOYEES == ["VOLUME_UP"] * 5, f"« monte le son de 5 » avec une coupure : 5 touches, pas 8 ({len(ENVOYEES)})")


class TeleEteinte(FausseTele):
    is_on = False
    appuis = 0

    def send_key_command(self, k):
        TeleEteinte.appuis += 1
        raise ConnectionResetError("coupée juste après l'appui")      # l'appui est parti, la connexion tombe


async def connexion_eteinte(ip):
    return TeleEteinte() if not TeleEteinte.appuis else FausseTele()


T._connexion = connexion_eteinte
reinit()
T._memos["TeleSalon"] = ("10.0.0.3", time.time())
with contextlib.redirect_stdout(io.StringIO()):
    T.executer([("allumer", True)], {"nom": "de la chambre", "appareil": "TeleSalon", "associee": True})
verifier(TeleEteinte.appuis == 1, f"« allume » : le bouton marche n'est jamais rappuyé ({TeleEteinte.appuis} appui)")
T._connexion = fausse_connexion

# --- 7. les causes en clair
verifier("association" in T.cause_lisible(type("InvalidAuth", (Exception,), {})()), "InvalidAuth : association à refaire")
verifier("pare-feu" in T.cause_lisible(PermissionError(13, "x")), "PermissionError : pare-feu ou antivirus")
verifier("Freebox refuse" in T.cause_lisible(Exception("HTTP Error 403: Forbidden")), "403 : autorisation sur la Freebox")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)          # la boucle des télés tourne dans un fil « daemon » : elle ne retient pas
