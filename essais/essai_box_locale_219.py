# -*- coding: utf-8 -*-
"""2.19 : la box SFR, la Livebox et la Bbox lues et pilotées par Jarvis (état, appareils connectés, redémarrage après
« oui », guide du mot de passe). Boxes FICTIVES lancées sur ce PC (127.0.0.1), coffre de Windows simulé, mot de passe
fictif : aucune vraie box n'est jointe, rien n'est redémarré, données provisoires seulement."""
import hashlib
import hmac
import http.client
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_box_locale_219_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_box
import jarvis_box_locale as L
import jarvis_coffre
import jarvis_enfant
import jarvis_extras

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


MOT = "Cle-Fictive-1234"
JETON, CONTEXTE, TEMOIN, BTOKEN = "abcdef0123456789abcdef", "CtxFictif0123456789", "abc123/sessid=xyz", "jetonfictif12345"
box = {"wan": '<rsp stat="ok" version="1.0"><wan status="up" uptime="1000" ip_addr="203.0.113.7" infra="ftth"/></rsp>',
       "hotes": '<rsp stat="ok" version="1.0">'
                '<host type="pc" name="PC-Salon" ip="192.168.0.20" mac="00:00:5e:00:53:01" iface="lan1" status="online"/>'
                '<host type="pc" name="00:00:5e:00:53:02" ip="192.168.0.21" mac="00:00:5e:00:53:02" iface="wlan0" status="online"/>'
                '<host type="pc" name="Tablette" ip="192.168.0.22" mac="00:00:5e:00:53:03" iface="wlan0" status="offline"/></rsp>',
       "livebox": {"status": True, "data": {"LinkType": "gpon", "LinkState": "up", "ConnectionState": "Bound",
                                            "IPAddress": "203.0.113.8"}},
       "code": 200, "valide": False}
vus, redemarrages = [], []


def empreinte(valeur):          # écrit ici d'après la documentation de SFR, sans reprendre le code de Jarvis
    return hmac.new(JETON.encode(), hashlib.sha256(valeur.encode()).hexdigest().encode(), hashlib.sha256).hexdigest()


class Fausse(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _repondre(self, corps, genre="application/json", code=None, temoin=None):
        donnees = corps.encode("utf-8")
        self.send_response(code or box["code"])
        self.send_header("Content-Type", genre)
        self.send_header("Content-Length", str(len(donnees)))
        if temoin:
            self.send_header("Set-Cookie", temoin + "; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(donnees)

    def _sfr(self):
        q = parse_qs(urlsplit(self.path).query)
        methode = (q.get("method") or [""])[0]
        if methode == "wan.getInfo" and self.command == "GET":
            return self._repondre(box["wan"], "text/xml")
        if methode == "lan.getHostsList" and self.command == "GET":
            return self._repondre(box["hotes"], "text/xml")
        if methode == "auth.getToken" and self.command == "GET":
            box["valide"] = False
            return self._repondre(f'<rsp stat="ok" version="1.0"><auth token="{JETON}" method="all"/></rsp>', "text/xml")
        if methode == "auth.checkToken" and self.command == "GET":
            box["valide"] = q.get("token") == [JETON] and q.get("hash") == [empreinte("admin") + empreinte(MOT)]
            return self._repondre(f'<rsp stat="ok" version="1.0"><auth token="{JETON}"/></rsp>' if box["valide"] else
                                  '<rsp stat="fail" version="1.0"><err code="204" msg="Invalid login and/or password"/></rsp>', "text/xml")
        if methode == "system.reboot" and self.command == "POST" and box["valide"] and q.get("token") == [JETON]:
            redemarrages.append("sfr")
            return self._repondre('<rsp stat="ok" version="1.0"></rsp>', "text/xml")
        return self._repondre('<rsp stat="fail" version="1.0"><err code="115" msg="Authentication needed"/></rsp>', "text/xml")

    def _bbox(self, corps):
        chemin = self.path
        temoin_bon = "BBOX_ID=fictif123" in (self.headers.get("Cookie") or "")
        if chemin == "/api/v1/login" and self.command == "POST":
            if parse_qs(corps.decode()).get("password") == [MOT]:
                return self._repondre("", temoin="BBOX_ID=fictif123")
            return self._repondre("", code=401)
        if not temoin_bon:
            return self._repondre("", code=401)
        if chemin == "/api/v1/hosts" and self.command == "GET":
            return self._repondre(json.dumps([{"hosts": {"list": [{"hostname": "Console", "active": 1, "ipaddress": "192.168.0.30"},
                                                                  {"hostname": "Vieux-PC", "active": 0}]}}]))
        if chemin == "/api/v1/device/token" and self.command == "GET":
            return self._repondre(json.dumps([{"device": {"token": BTOKEN, "now": "x", "expires": "y"}}]))
        if chemin == "/api/v1/device/reboot?btoken=" + BTOKEN and self.command == "POST":
            redemarrages.append("bouygues")
            return self._repondre("")
        return self._repondre("", code=404)

    def _servir(self):
        corps = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        vus.append((self.command, self.path.split("&hash=")[0]))
        if self.path.startswith("/api/1.0/"):
            return self._sfr()
        if self.path.startswith("/api/v1/"):
            return self._bbox(corps)
        if self.path == "/ws" and self.command == "POST":
            d = json.loads(corps)
            appel = (d.get("service"), d.get("method"))
            if appel == ("NMC", "getWANStatus") and box["livebox"] is not None:
                return self._repondre(json.dumps(box["livebox"]))
            if appel == ("sah.Device.Information", "createContext") and self.headers.get("Authorization") == "X-Sah-Login":
                p = d.get("parameters") or {}
                if p.get("username") == "admin" and p.get("password") == MOT and p.get("applicationName"):
                    return self._repondre(json.dumps({"status": 0, "data": {"contextID": CONTEXTE, "groups": "http,admin"}}), temoin=TEMOIN)
                return self._repondre(json.dumps({"status": None, "errors": [{"error": 13, "description": "Permission denied"}]}))
            ouverte = (self.headers.get("X-Context") == CONTEXTE and self.headers.get("Authorization") == "X-Sah " + CONTEXTE
                       and TEMOIN in (self.headers.get("Cookie") or ""))
            if ouverte and appel == ("Devices", "get") and d.get("parameters") == {"expression": ".Active==true"}:
                return self._repondre(json.dumps({"status": [
                    {"Name": "Livebox", "Tags": "lan self hgw physical", "PhysAddress": "00:00:5e:00:53:10"},
                    {"Name": "eth0", "Tags": "interface eth"},
                    {"Name": "PC-Bureau", "Tags": "lan edev mac physical eth ipv4", "PhysAddress": "00:00:5e:00:53:11", "Active": True},
                    {"Name": "Téléphone", "Tags": "lan edev mac physical wifi", "PhysAddress": "00:00:5e:00:53:12", "Active": True}]}))
            if ouverte and appel == ("NMC", "reboot"):
                redemarrages.append("orange")
                return self._repondre(json.dumps({"status": True}))
            if appel != ("NMC", "getWANStatus"):
                return self._repondre(json.dumps({"status": None, "errors": [{"error": 13, "description": "Permission denied"}]}))
        self.send_error(404)

    do_GET = do_POST = _servir


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Fausse)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
ici = ("127.0.0.1", serveur.server_address[1])
coffre = {}
ETAT, APPAREILS, REDEMARRE = "quel est l'etat de la box", "combien d'appareils sont connectes", "redemarre la box"
attente, guides = [], []
confirmer = attente.append


def guide(cle):
    guides.append(cle)
    return True


try:
    with patch.object(L, "_adresse", return_value=ici), patch.object(jarvis_enfant, "actif", return_value=False), \
            patch.object(jarvis_extras, "invite", return_value=False), \
            patch.object(L, "_connexion_bbox", lambda: http.client.HTTPConnection(*ici, timeout=4)), \
            patch.object(jarvis_coffre, "lire", lambda cible: coffre.get(cible, "")), \
            patch.object(jarvis_coffre, "ranger", lambda cible, qui, secret: coffre.__setitem__(cible, secret) or True), \
            patch.object(jarvis_coffre, "retirer", lambda cible: coffre.pop(cible, None)):
        # ================= sans mot de passe =================
        r = L.commande(ETAT, "sfr")
        verifier(r == "D'après la box SFR, la connexion à Internet est active.", "SFR : connexion active", r)
        box["wan"] = box["wan"].replace('status="up"', 'status="down"')
        r = L.commande("est-ce que la box est connectee a internet", "sfr")
        verifier(r and "coupée" in r and "rien changé" in r, "SFR : connexion coupée, dite sans rien changer", r)
        r = L.commande(APPAREILS, "sfr")
        verifier(r == "D'après la box SFR, 2 appareils sont connectés : PC-Salon, et 1 autre.", "SFR : appareils en ligne", r)
        verifier("192.168" not in r and "00:00" not in r and "Tablette" not in r, "SFR : ni adresse ni appareil hors ligne dits", r)
        box["hotes"] = '<rsp stat="ok" version="1.0"></rsp>'
        verifier("aucun appareil" in (L.commande("qui est connecte au wifi", "sfr") or ""), "SFR : aucun appareil")
        for nom, valeur in (("réponse en échec", '<rsp stat="fail" version="1.0"><err code="115" msg="x"/></rsp>'),
                            ("état inconnu", '<rsp stat="ok"><wan status="bizarre"/></rsp>'),
                            ("document piégé", '<!DOCTYPE x [<!ENTITY a "b">]><rsp stat="ok"><wan status="up"/></rsp>'),
                            ("réponse illisible", "pas du xml"), ("réponse énorme", '<rsp stat="ok">' + " " * 700000 + "</rsp>")):
            box["wan"] = valeur
            verifier(L.commande(ETAT, "sfr") is None, f"SFR, {nom} : rien d'inventé")
        box["code"] = 500
        verifier(L.commande(ETAT, "sfr") is None and L.commande(APPAREILS, "sfr") is None, "SFR, erreur de la box : rien d'inventé")
        box["code"] = 200
        verifier(L.commande("active le wifi invite", "sfr") is None, "le Wi-Fi invité n'est pas pour ce module")
        r = L.commande(ETAT, "orange")
        verifier(r == "D'après la Livebox, la connexion à Internet est active." and "203.0.113" not in r, "Livebox : connexion active", r)
        box["livebox"] = {"result": {"status": True, "data": {"LinkState": "up", "ConnectionState": "Connected"}}}
        verifier("active" in (L.commande("donne-moi le statut de la connexion", "orange") or ""), "Livebox : ancienne forme de réponse")
        box["livebox"] = {"status": True, "data": {"WanState": "down", "LinkState": "down", "ConnectionState": "Disconnected"}}
        verifier("coupée" in (L.commande(ETAT, "orange") or ""), "Livebox : connexion coupée")
        for nom, valeur in (("état incomplet", {"status": True, "data": {"LinkState": "up"}}), ("refus", {"status": None, "errors": [{"error": 13}]}),
                            ("liste au lieu d'un objet", [1, 2]), ("pas de réponse", None)):
            box["livebox"] = valeur
            verifier(L.commande(ETAT, "orange") is None, f"Livebox, {nom} : rien d'inventé")
        verifier(L.commande(ETAT, "bouygues") is None and L.commande(ETAT, "free") is None and L.commande(ETAT, "") is None,
                 "état de la Bbox, Freebox, opérateur inconnu : pas ce module")
        # ---- sans mot de passe enregistré : Jarvis dit quoi faire, rien n'est tenté
        avant = len(vus)
        for cle in ("sfr", "orange", "bouygues"):
            r = L.commande(REDEMARRE, cle, confirmer, guide)
            verifier(r and "mot de passe" in r and "connecte-toi à la box" in r and not attente, f"{cle} : redémarrer sans mot de passe : la marche à suivre", r)
        for cle in ("orange", "bouygues"):
            r = L.commande(APPAREILS, cle, confirmer, guide)
            verifier(r and "mot de passe" in r and "connecte-toi à la box" in r, f"{cle} : appareils sans mot de passe : la marche à suivre", r)
        verifier(len(vus) == avant and not redemarrages, "sans mot de passe : la box n'est pas interrogée pour ces demandes")
        # ================= le guide =================
        for phrase in ("connecte-toi a la box", "relie la livebox", "configure ma box", "connecte toi a la bbox",
                       "je veux te donner le mot de passe de la box", "associe le routeur"):
            del guides[:]
            r = L.commande(phrase, "orange", confirmer, guide)
            verifier(r and "pas à pas" in r and guides == ["orange"], f"« {phrase} » : le guide s'ouvre", f"{guides} {r}")
        verifier(L.commande("connecte-toi a la box", "sfr", confirmer, lambda cle: False) is None, "guide impossible à ouvrir : aucune fausse annonce")
        for cle in ("sfr", "orange", "bouygues"):
            verifier(L.verifier(cle, "mauvais-mot") is False, f"{cle} : mauvais mot de passe refusé par la box")
            verifier(L.verifier(cle, MOT) is True, f"{cle} : bon mot de passe accepté par la box")
        verifier(L.verifier("free", MOT) is False and not coffre, "vérifier ne range rien et ignore les autres box")
        # ================= avec le mot de passe =================
        coffre[L.CIBLE] = MOT
        r = L.commande(APPAREILS, "orange", confirmer, guide)
        verifier(r == "D'après la Livebox, 2 appareils sont connectés : PC-Bureau, Téléphone.", "Livebox : appareils (ni la box, ni ses prises)", r)
        r = L.commande(APPAREILS, "bouygues", confirmer, guide)
        verifier(r == "D'après la Bbox, un appareil est connecté : Console.", "Bbox : appareils actifs seulement", r)
        for cle, nom in (("sfr", "la box SFR"), ("orange", "la Livebox"), ("bouygues", "la Bbox")):
            del attente[:], redemarrages[:]
            r = L.commande("redemarre la " + {"sfr": "box", "orange": "livebox", "bouygues": "bbox"}[cle], cle, confirmer, guide)
            verifier(r and "Dis oui" in r and nom in r and len(attente) == 1 and not redemarrages,
                     f"{cle} : le redémarrage attend un « oui » (rien n'est fait avant)", f"{redemarrages} {r}")
            r = attente[0]()
            verifier(redemarrages == [cle] and "redémarre" in r and nom in r, f"{cle} : après « oui », la box reçoit l'ordre de redémarrer", f"{redemarrages} {r}")
            verifier(L.commande(REDEMARRE, cle, None, guide) is None and redemarrages == [cle], f"{cle} : sans confirmation possible, rien n'est redémarré")
        coffre[L.CIBLE] = "ancien-mot-de-passe"
        for cle in ("sfr", "orange", "bouygues"):
            del attente[:], redemarrages[:]
            L.commande(REDEMARRE, cle, confirmer, guide)
            r = attente[0]()
            verifier(not redemarrages and "n'a pas accepté" in r and "rien changé" in r, f"{cle} : mot de passe changé : refus dit, rien de redémarré", r)
        verifier(L.commande(APPAREILS, "orange", confirmer, guide) is None and L.commande(APPAREILS, "bouygues", confirmer, guide) is None,
                 "mot de passe changé : pas de liste inventée")
        r = L.commande("oublie le mot de passe de la box", "sfr", confirmer, guide)
        verifier(r and "oublié" in r and L.CIBLE not in coffre, "« oublie le mot de passe de la box » : retiré du coffre", r)
        verifier("aucun mot de passe" in (L.commande("deconnecte-toi de la box", "sfr", confirmer, guide) or ""), "rien à oublier : dit")
        verifier(MOT not in " ".join(str(v) for v in vus), "le mot de passe n'apparaît dans aucune adresse demandée à la box")
        # ================= profils restreints =================
        coffre[L.CIBLE] = MOT
        avant = len(vus)
        for nom, cible in (("enfant", jarvis_enfant), ("invité", jarvis_extras)):
            with patch.object(cible, "actif" if nom == "enfant" else "invite", return_value=True):
                del attente[:], guides[:]
                r = L.commande(REDEMARRE, "sfr", confirmer, guide)
                verifier(r and "adultes" in r and not attente, f"profil {nom} : redémarrage refusé", r)
                verifier("adultes" in (L.commande("connecte-toi a la box", "sfr", confirmer, guide) or "") and not guides, f"profil {nom} : guide refusé")
                verifier(L.commande(ETAT, "sfr") is None and L.commande(APPAREILS, "sfr") is None, f"profil {nom} : rien n'est lu")
        verifier(len(vus) == avant and not redemarrages[1:], "profils restreints : la box n'est même pas interrogée")
        # ================= dans Jarvis =================
        del coffre[L.CIBLE]
        box["wan"] = '<rsp stat="ok"><wan status="up"/></rsp>'
        box["hotes"] = '<rsp stat="ok"><host name="Console" status="online"/><host name="PC-Bureau" status="online"/></rsp>'
        with patch.object(jarvis_box, "operateur", return_value="sfr"), patch.object(L, "ouvrir_guide", guide):
            r = jarvis_box.commande("quel est l'état de la box")
            verifier(r == "D'après la box SFR, la connexion à Internet est active.", "dans Jarvis : « quel est l'état de la box »", r)
            r = jarvis_box.commande("combien d'appareils sont connectés à la box")
            verifier(r and "2 appareils sont connectés : Console, PC-Bureau" in r, "dans Jarvis : « combien d'appareils sont connectés à la box »", r)
            r = jarvis_box.acces_local("affiche les appareils connectés", False)
            verifier(r and "Console, PC-Bureau" in r, "dans Jarvis : « affiche les appareils connectés »", r)
            verifier("adulte" in (jarvis_box.acces_local("affiche les appareils connectés", True) or ""), "profil restreint : refus d'avant gardé")
            del guides[:]
            r = jarvis_box.commande("connecte-toi à la box")
            verifier(r and "pas à pas" in r and guides == ["sfr"], "dans Jarvis : « connecte-toi à la box » ouvre le guide", f"{guides} {r}")
            r = jarvis_box.commande("redémarre la box", confirmer=confirmer)
            verifier(r and "mot de passe" in r, "dans Jarvis : « redémarre la box » sans mot de passe", r)
            coffre[L.CIBLE] = MOT
            del attente[:], redemarrages[:]
            r = jarvis_box.commande("redémarre la box", confirmer=confirmer)
            verifier(r and "Dis oui" in r and len(attente) == 1 and not redemarrages, "dans Jarvis : « redémarre la box » attend un « oui »", r)
            verifier("redémarre" in attente[0]() and redemarrages == ["sfr"], "dans Jarvis : après « oui », l'ordre part")
            box["code"] = 404
            r = jarvis_box.commande("quel est l'état de la box")
            verifier(r and "ne sais pas encore la piloter" in r, "box d'un autre modèle : la phrase d'avant", r)
            r = jarvis_box.acces_local("affiche les appareils connectés", False)
            verifier(r and "page du routeur" in r, "box d'un autre modèle : « ouvre la page du routeur »", r)
            box["code"] = 200
        for cle, mots in (("sfr", ("état de la connexion", "appareils connectés", "redémarrage")), ("orange", ("état de la connexion", "redémarrage")),
                          ("bouygues", ("appareils connectés", "redémarrage"))):
            verifier(all(m in jarvis_box.capacites(cle) for m in mots + ("connecte-toi à la box",)), f"capacités dites pour {cle}", jarvis_box.capacites(cle))
    # sans passerelle locale sûre (ou pendant les essais) : aucune connexion, le coffre n'est pas lu
    avant = len(vus)
    with patch.object(L, "_adresse", return_value=None), patch.object(jarvis_enfant, "actif", return_value=False), \
            patch.object(jarvis_extras, "invite", return_value=False), patch.object(jarvis_coffre, "lire", side_effect=AssertionError):
        verifier(all(L.commande(p, c, confirmer, guide) is None for p in (ETAT, APPAREILS, REDEMARRE, "connecte-toi a la box")
                     for c in ("sfr", "orange", "bouygues")) and len(vus) == avant and L.secret() == "",
                 "pas de passerelle locale sûre : aucune connexion, coffre non lu")
finally:
    serveur.shutdown()
    serveur.server_close()
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
