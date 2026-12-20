"""Une exécution isolée hors suite ne doit contacter aucun vrai dépôt, y compris pour un accusé."""
import os, sys, tempfile, urllib.request, socket
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as dossier:
    os.environ["JARVIS_DONNEES_ESSAI"]=dossier
    os.environ.pop("JARVIS_JOURNAL_ESSAI",None)
    os.environ.pop("JARVIS_CHAT_RELAIS",None)
    import jarvis_chat as c, jarvis_rapports as r
    verifs=[]
    with patch.object(socket,"getaddrinfo",side_effect=AssertionError) as dns, patch.object(socket.socket,"connect",side_effect=AssertionError) as reseau, patch.object(urllib.request,"urlopen",side_effect=OSError) as ouvrir, patch.object(c,"_mon_id",return_value="a"*32),patch.object(r,"ESSAIS",1):
        verifs.append(r.DEPOT=="http://0.0.0.0:1/essai")
        verifs.append(not c.signaler_vu(attendre=True))
        verifs.append(not r._envoyer({"genre":"signal"}))
        for url in ("https://example.invalid/","http://127.0.0.1:1234@example.invalid/","http://127.0.0.1.invalid:8080/"):
            os.environ["JARVIS_CHAT_RELAIS"]=url
            with patch.object(r,"DEPOT",url):
                verifs.append(not c.signaler_vu(attendre=True))
                verifs.append(not r._envoyer({"genre":"signal"}))
        verifs.append(not ouvrir.called and not dns.called and not reseau.called)
        with patch.object(urllib.request.OpenerDirector,"open") as local:
            local.return_value.__enter__.return_value.read.return_value=b'{"ok":true}'
            os.environ["JARVIS_CHAT_RELAIS"]="http://127.0.0.1:8766/"
            verifs.append(c.signaler_vu(attendre=True))
            with patch.object(r,"DEPOT","http://127.0.0.1:8766/"):
                verifs.append(r._envoyer({"genre":"signal"}))
            verifs.append(local.call_count==2)
    print(sum(verifs),"/",len(verifs))
    sys.exit(0 if all(verifs) else 1)
