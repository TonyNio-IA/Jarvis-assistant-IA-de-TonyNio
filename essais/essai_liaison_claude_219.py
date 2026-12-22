"""Vérification locale du guide Claude sans session, compte, ni appel réel."""
import sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jarvis_claude_reglages as guide

with patch.object(guide,'installe',return_value=True),patch.object(guide.subprocess,'Popen') as ouvrir, \
        patch.object(guide,'_lancer') as statut,patch.dict(guide._EN_CACHE):
    statut.return_value.stdout='{"loggedIn":false}'
    assert guide.etat()=='deconnecte'
    assert guide.connecter(lambda: True)[0] is False and not ouvrir.called
    ouvrir.side_effect=OSError(2,'chemin-confidentiel')
    ok,texte=guide.connecter()
    assert not ok and 'chemin-confidentiel' not in texte and 'Terminal Windows' in texte
    ouvrir.side_effect=None
    processus=ouvrir.return_value
    processus.poll.return_value=1
    ok,texte=guide.connecter()
    assert not ok and 'Aucun nouvel achat' in texte and 'code 1' in texte
    processus.poll.return_value=None
    with patch.object(guide,'DELAI_CONNEXION_S',0):
        ok,texte=guide.connecter()
        assert not ok and 'Délai' in texte
        processus.terminate.assert_called_once()
    processus.poll.return_value=0
    assert not guide.connecter()[0]
    statut.return_value.stdout='{"loggedIn":true}'
    principal=Mock(_compte={'quand':500})
    with patch.dict(sys.modules,jarvis_claude=principal):
        assert guide.connecter()[0]
        assert principal._compte['quand']==0 and guide.relie_en_cache()
    assert guide.etat()=='connecte'
print("OK • connexion simulée, refus, délai, annulation et cache")
