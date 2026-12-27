"""2.19 : Home Assistant en http sur le réseau local, de bout en bout sur un serveur fictif lancé sur ce PC (127.0.0.1).
Aucun vrai serveur, aucun fichier hors du dossier provisoire, aucune adresse extérieure jointe."""
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # lancé depuis tests ou essais : les modules de Jarvis
import jarvis_maison as maison
import jarvis_maison_ui as module


def refuse(action, erreur=ValueError):
    try:
        action()
    except erreur:
        return
    raise AssertionError("Refus attendu")


# ---------- adresses acceptées ou refusées, sans aucune connexion ----------
assert maison.origine("https://maison.invalid") == ("maison.invalid", 443)
assert maison.origine("http://192.168.0.20:8123") == ("192.168.0.20", 8123)
assert maison.origine("http://192.168.0.20") == ("192.168.0.20", 8123)
assert maison.origine("http://homeassistant.local:8123/") == ("homeassistant.local", 8123)
assert maison.origine("http://homeassistant:8123") == ("homeassistant", 8123)
assert maison.origine("http://10.0.0.5:8123") == ("10.0.0.5", 8123)
for adresse in ("http://8.8.8.8:8123", "http://exemple.invalid:8123", "http://maison.exemple.com", "ftp://192.168.0.2",
                "http://moi:secret@192.168.0.2:8123", "http://192.168.0.2:8123/api", "http://192.168.0.2:8123/?a=1"):
    refuse(lambda: maison.origine(adresse))
# Un nom d'allure locale qui mène en réalité hors du réseau local est refusé au moment de la connexion.
with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 8123))]):
    refuse(lambda: maison._connexion("http://homeassistant.local:8123"), OSError)

# ---------- serveur Home Assistant fictif ----------
JETON = "jeton-fictif-0123456789"
etats = {"light.salon": {"state": "off", "attributes": {"friendly_name": "Salon"}},
         "switch.prise_bureau": {"state": "on", "attributes": {"device_class": "outlet"}},
         "switch.radiateur_chambre": {"state": "off", "attributes": {}},
         "sensor.temperature_salon": {"state": "20.5", "attributes": {"device_class": "temperature", "unit_of_measurement": "°C"}}}
vus = []


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _repondre(self, code, corps):
        donnees = json.dumps(corps).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def _servir(self):
        if self.headers.get("Authorization") != "Bearer " + JETON:
            return self._repondre(401, {"message": "Unauthorized"})
        chemin = self.path
        if self.command == "GET" and chemin == "/api/states":
            return self._repondre(200, [dict(v, entity_id=k) for k, v in etats.items()])
        if self.command == "GET" and chemin.startswith("/api/states/") and chemin[12:] in etats:
            return self._repondre(200, dict(etats[chemin[12:]], entity_id=chemin[12:]))
        if self.command == "POST" and chemin.startswith("/api/services/"):
            corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            domaine, action = chemin[14:].split("/")
            ident = corps["entity_id"]
            vus.append((domaine, action, ident))
            if ident in etats and ident.split(".")[0] == domaine and action in ("turn_on", "turn_off"):
                etats[ident]["state"] = "on" if action == "turn_on" else "off"
                return self._repondre(200, [])
        return self._repondre(404, {"message": "Not found"})

    do_GET = do_POST = _servir


serveur = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
def communication_fictive(evenement, parametres):
    if evenement == "socket.connect" and parametres[1] != serveur.server_address:
        raise PermissionError("Seul le serveur fictif est accessible.")
sys.addaudithook(communication_fictive)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d" % serveur.server_address[1]
faux = dict(jarvis_profils=SimpleNamespace(actif=lambda: "adulte"),
            jarvis_enfant=SimpleNamespace(actif=lambda: False),
            jarvis_extras=SimpleNamespace(invite=lambda: False),
            jarvis_mails=SimpleNamespace(profil_actif=lambda: "adulte"),
            jarvis_assistants=SimpleNamespace(chiffrer_cle=lambda s: s.encode().hex(),
                                              dechiffrer_cle=lambda s: bytes.fromhex(s).decode()))
try:
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp, patch.dict(sys.modules, faux), \
            patch.dict(os.environ, LOCALAPPDATA=tmp), patch.object(maison, "diagnostic"), \
            patch.object(maison, "os", SimpleNamespace(**vars(os))):
        # Contrôler d'abord le verrou normal des essais, puis l'association
        # ordinaire avec le seul serveur fictif autorisé et un dossier vide.
        os.environ["JARVIS_DONNEES_ESSAI"] = tmp
        refuse(module.Association, PermissionError)
        refuse(lambda: maison.appel({"url": url, "jeton": JETON}, "states"), PermissionError)
        assert not vus and maison.fichier("adulte").resolve().is_relative_to(Path(tmp).resolve())
        maison.os.environ = {k:v for k,v in os.environ.items() if k != "JARVIS_DONNEES_ESSAI"}
        assert module.os.environ["JARVIS_DONNEES_ESSAI"] == tmp and maison.os.environ["LOCALAPPDATA"] == tmp
        a = module.Association()
        refuse(lambda: a.tester(url, "mauvais-jeton"), OSError)          # jeton refusé par le serveur : rien d'enregistré
        a.tester(url, JETON)
        assert set(a.catalogue) == {"light.salon", "switch.prise_bureau", "sensor.temperature_salon"}   # pas le radiateur
        a.autoriser("light.salon", "Salon")
        a.autoriser("switch.prise_bureau", "Bureau")
        a.autoriser("sensor.temperature_salon", "Salon")
        refuse(lambda: a.autoriser("switch.radiateur_chambre", "Chambre"))
        a.enregistrer()
        assert JETON not in maison.fichier("adulte").read_text() and not vus      # aucun ordre pendant les réglages
        assert "La lumière du salon est allumée" in maison.commande("allume la lumière du salon")
        assert etats["light.salon"]["state"] == "on"
        assert "La prise du bureau est éteinte" in maison.commande("éteins la prise du bureau")
        assert etats["switch.prise_bureau"]["state"] == "off"
        assert vus == [("light", "turn_on", "light.salon"), ("switch", "turn_off", "switch.prise_bureau")]
        assert "pas associé" in maison.commande("allume la lampe de la cuisine")
        assert len(vus) == 2
        module.Association().deconnecter()
        assert not maison.fichier("adulte").exists()
finally:
    serveur.shutdown()
    serveur.server_close()
print("OK — adresses http locales, refus hors réseau local, serveur fictif : association, ordres confirmés, retrait.")
