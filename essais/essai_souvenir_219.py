"""Souvenirs fictifs, aucune lecture des données du foyer."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_memoire as m
import jarvis_personnalite as p

with patch.object(m,'time',wraps=m.time) as horloge:
    horloge.time.return_value=1797843600
    assert m.retenir("mon chat s'appelle Milou")
    assert m.retenir("ma chienne s'appelle Lila")
    def lire():
        return [f['texte'] for f in m._charger()['faits']]
    avant=lire()
    with patch.object(m,'_enregistrer',return_value=False):
        assert m.commande("non, elle s'appelle Luna")[1]==m._ECRITURE_RATEE
        assert lire()==avant
    with patch.object(m,'_auteur',return_value='autre'):
        assert 'Précise' in m.commande("non, elle s'appelle Luna")[1]
        assert lire()==avant
    assert 'corrigé' in m.commande("non, elle s'appelle Luna")[1]
    assert "mon chat s'appelle Milou" in lire() and "ma chienne s'appelle Luna" in lire()
    assert "ma chienne s'appelle Lila" not in lire()
    reponse=m.commande("qu'est-ce que tu as retenu sur ma chienne")
    assert 'Luna' in str(reponse) and 'Lila' not in str(reponse),reponse
    horloge.time.return_value+=61
    assert 'Précise' in m.commande("non, elle s'appelle Lola")[1]
    assert "ma chienne s'appelle Luna" in lire()
with patch.object(p,'_regler') as enregistrer:
    r=b.c.commande_instantanee(["je m'appelle Command"])
    assert b.c._attente and '?' in str(r),r
    enregistrer.assert_not_called()
    b.c.commande_instantanee(['non'])
    enregistrer.assert_not_called()
print('OK • nom corrigé, relecture, refus et protection du profil')
