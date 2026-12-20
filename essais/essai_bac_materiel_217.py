"""Les diagnostics du bac ne doivent interroger ni le vrai micro ni les applications du PC."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import psutil, sounddevice
appels = []
def interdit(*a, **k):
    appels.append(1)
    raise AssertionError("lecture de la machine")
psutil.process_iter = sounddevice.query_devices = sounddevice.query_hostapis = interdit
import bac_a_sable as b
import jarvis_commandes_base as C
assert C._nom_du_micro() == "Audio fictif"
assert not list(psutil.process_iter(["name"]))
assert sounddevice.query_devices()[0]["name"] == "Audio fictif"
assert sounddevice.query_hostapis(0)["name"] == "Audio fictif"
b.essayer("quel micro tu utilises")
b.essayer("est-ce que le pc est chargé")
assert not appels
print("OK matériel et programmes isolés")

# Aucun port ne doit être ouvert par cette vérification, même en cas de régression.
for hote in ("0.0.0.0", "::", "192.0.2.1", "::ffff:192.0.2.1", "", "localhost"):
    avant = len(b.bloque)
    try:
        sys.audit("socket.bind", None, (hote, 47826))
    except PermissionError:
        assert len(b.bloque) == avant + 1 and "écoute hors boucle locale" in b.bloque[-1]
    else:
        raise AssertionError("écoute autorisée hors boucle locale")
for hote in ("127.0.0.1", "::1"):
    sys.audit("socket.bind", None, (hote, 0))
print("OK écoute du réseau interdite et boucle locale préservée")
