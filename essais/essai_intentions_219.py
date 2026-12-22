"""Vérifie les effets, les confirmations et la confidentialité avec des profils fictifs."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_extras as extras
import jarvis_demandes as demandes
import jarvis_demandes218 as fermeture
import jarvis_enfant as enfant
import jarvis_liste_dictee as liste
import jarvis_pratique as pratique

for initial in (False,True):
    extras._invite['actif']=initial
    for p in ("En mode invité, je ne change pas ce réglage.", "Mode invité : la mémoire n’est pas affichée.",
              "Note désactive le mode invité", "dis « active le mode invité »", "ne quitte pas le mode invité"):
        assert extras.commande_invite(p) is None
        assert extras.invite()==initial
    assert extras.commande_invite('es-tu en mode invité ?')
    assert extras.invite()==initial

extras.commande_invite('active le mode invité')
assert extras.invite()
with patch.object(fermeture,'_a_fermer',side_effect=AssertionError):
    assert 'invité' in fermeture._fermer_en_cours(None)
    extras.commande_invite('désactive le mode invité')
    assert not extras.invite()
    with patch.object(enfant,'actif',return_value=True):
        assert 'adulte' in fermeture._fermer_en_cours(None)
    with patch.object(enfant,'actif',side_effect=OSError):
        assert 'vérifier' in fermeture._fermer_en_cours(None)

with patch.object(demandes,'_choix_leger') as choix:
    for phrase in ('note active le mode leger','je passe en mode leger','ne desactive pas le mode leger',
                   'comment activer le mode leger','repete desactive le mode leger'):
        demandes.energie(phrase)
    choix.assert_not_called()
    demandes.energie('active le mode leger')
    choix.assert_called_once_with('toujours')

with patch.object(liste,'time') as temps,patch.object(pratique,'commande_liste',return_value='OK') as ajout:
    temps.time.return_value=1000
    assert liste.commande('peux-tu me faire une liste de courses ?')
    for t in (1089,1090):
        temps.time.return_value=t
        assert 'article' in liste.commande('une')
        ajout.assert_not_called()
    temps.time.return_value=1091
    assert liste.commande('une') is None
    assert not liste.etat['dictee']
    ajout.assert_not_called()
    liste.commande('peux-tu me faire une liste de courses ?')
    liste.commande('une pomme')
    assert 'une pomme' in ajout.call_args.args[0]
    liste.commande('annule')
    assert not liste.etat['dictee']
print('OK • invité, fermeture, mode léger et dictée')

import jarvis_contexte
from unittest.mock import Mock
avec_accord=Mock()
with patch.object(enfant,'actif',return_value=False), \
        patch.object(fermeture,'_a_fermer',return_value=[(123,'test')]), \
        patch.object(fermeture,'_fermeture_confirmee') as executer, \
        patch.object(jarvis_contexte,'profil_actuel',return_value='adulte') as profil:
    assert 'oui' in fermeture._fermer_en_cours(avec_accord).lower()
    avec_accord.assert_called_once()
    executer.assert_not_called()
    profil.return_value='autre'
    assert 'changé' in avec_accord.call_args.args[0]()
    executer.assert_not_called()

c=bac.c
with patch.object(c,'time',wraps=c.time) as horloge:
    horloge.time.return_value=1797843600
    assert c._commande_minuteur('lance un minuteur de 20 secondes',None)
    for t in (19,20,21):
        horloge.time.return_value=1797843600+t
        rappel=c.prochain_rappel()
        if t==19:
            assert rappel and rappel[0]==1797843620
        else:
            assert rappel is None
print('OK • confirmation adulte, changement de profil et minuteur à 19, 20 et 21 secondes')

for initial in (False,True):
    for fin in ('fin mode invité','fin du mode invité','fin mode visiteur'):
        extras._invite['actif']=initial
        assert extras.commande_invite(fin)
        assert not extras.invite()

import jarvis_proche as proche
for texte in ("active la tablette","activ le bluetooth","désactive la tablette","active le wifi mais pas maintenant"):
    action=__import__("unittest.mock").mock.Mock()
    proche._retenir_choix("active le wifi","désactive le wifi",action)
    assert proche.suite(texte) is None and not proche._choix["options"]
    action.assert_not_called()

for options,choix,attendu in [
    (("active le wifi","désactive le wifi"),"non, désactive",1),
    (("active le wifi","désactive le wifi"),"plutôt désactive",1),
    (("active le wifi","désactive le wifi"),"oui, désactive",1),
    (("monte le son","baisse le son"),"baisse un peu",1),
    (("monte le son","baisse le son"),"vas-y, monte",0),
    (("musique suivante","musique précédente"),"la suivante",0)]:
    action=__import__("unittest.mock").mock.Mock()
    proche._retenir_choix(*options,action)
    proche.suite(choix)
    action.assert_called_once_with([options[attendu]])

# L'aiguillage entier distingue les deux citations ambiguës des vrais ordres.
extras._invite['actif']=False
with patch.object(demandes,'_choix_leger') as choix:
    for phrase in ('« désactive le mode léger » : jamais', '« active le mode cinéma », « active le mode invité »'):
        bac.c.commande_instantanee([phrase])
        assert not extras.invite()
        choix.assert_not_called()
    assert bac.c.commande_instantanee(['désactive le mode léger'])
    choix.assert_called_once_with('jamais')
    assert bac.c.commande_instantanee(['active le mode invité'])
    assert extras.invite()
    assert bac.c.commande_instantanee(['désactive le mode invité'])
    assert not extras.invite()
print("OK citations 06 et 14 et trois ordres directs")
