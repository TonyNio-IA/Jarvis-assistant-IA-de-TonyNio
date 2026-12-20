"""Le QR du réseau et celui de Jarvis ne donnent pas les mêmes accès."""
import sys, os
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_tablette as t, jarvis_enfant as e, jarvis_extras as x, jarvis_freebox as box
import jarvis_demandes175 as d

resultats = []
def verifier(ok, libelle):
    resultats.append(bool(ok))
    print("OK" if ok else "NON", libelle)

with patch.object(t, "actif", return_value=True), patch.object(t, "_lire", return_value={"actif": True, "cle": "fictive"}), \
     patch.object(t, "demarrer", return_value=False) as service, patch.object(t, "_ecrire") as ecrire, \
     patch.object(box, "_wifi_invite", return_value="réseau fictif") as wifi, patch.object(box, "commande_autoriser", return_value=None):
    for enfant, invite in [(False, False), (True, False), (False, True)]:
        restreint = enfant or invite
        with patch.object(e, "actif", return_value=enfant), patch.object(x, "invite", return_value=invite):
            for phrase in ("montre le QR code du Wi-Fi invité", "redonne le QR code du réseau invité"):
                service.reset_mock()
                wifi.reset_mock()
                b.c._attente = None
                r = b.c.commande_instantanee([phrase])
                verifier(not service.called, "aucun accès tablette pour " + phrase)
                verifier(not wifi.called if restreint else wifi.call_count == 1 and wifi.call_args.args[1] == "montrer", "réseau et profil respectés")
            for phrase in ("redonne le QR code", "montre le qr code de la tablette", "affiche le cuir code",
                           "donne-moi le QR code pour pouvoir te mettre sur un téléphone portable Android",
                           "redonne-moi le QR code que tu m'as donné pour t'installer sur un Android",
                           "montre le QR code pour installer Jarvis sur ma tablette"):
                service.reset_mock()
                r = d.commande(phrase)
                verifier(("adulte" in str(r) and not service.called) if restreint else service.call_count == 1, "profil transmis pour " + phrase)
            service.reset_mock()
            r = d.commande("rode-moi le QR code que tu m'as donné pour pouvoir t'installer sur un Android")
            verifier("QR code" in str(r) and not service.called, "verbe incompris, reformulation sans afficher la clé")
            for phrase in ("cache-moi le QR code pour installer Jarvis sur mon téléphone", "le QR code de mon billet", "donne le QR code de cette facture", "ne montre pas le QR code", "comment lire un QR code",
                           "montre le QR code du restaurant pour installer Jarvis sur ma tablette",
                           "donne-moi le QR code pour installer une appli sur mon téléphone",
                           "ne montre pas le QR code pour t'installer sur mon téléphone"):
                service.reset_mock()
                d.commande(phrase)
                verifier(not service.called, "aucun lien de connexion pour " + phrase)
    verifier(not ecrire.called, "aucune écriture de clé")
print(f"{sum(resultats)} réussis, {len(resultats)-sum(resultats)} ratés.")
sys.exit(0 if all(resultats) else 1)
