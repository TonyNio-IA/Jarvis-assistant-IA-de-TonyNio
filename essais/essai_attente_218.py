"""Diagnostic de mise à jour sans lancer de téléchargement."""
import queue
from unittest.mock import Mock
import bac_a_sable
import jarvis_maj

horloge = Mock()
journal = Mock()
jeu = Mock(return_value=False)
d = vars(jarvis_maj)
d.update(time=horloge, disponible=True, forcee=True, _forcee_lancee=False,
         _dernier_motif=("", 0), _noter=journal, _repousse_jusqua=0, _preavis_le=0,
         _activite_tablette=0, CALME_TABLETTE=30, PREAVIS_S=60, calme_requis=lambda: 20)
q = queue.Queue()


def controle(t, motif, activite=0):
    horloge.time.return_value = t
    d["suivre_attente"](activite, q, q, jeu)
    journal.assert_called_with("Mise à jour forcée :", motif)


controle(100, "activité récente", 98)
controle(130, "activité récente", 124)
assert journal.call_count == 1
controle(432, "activité récente", 431)
assert journal.call_count == 2
q.put(1)
controle(445, "demande en attente")
q.get()
jeu.return_value = True
controle(457, "mode jeu")
jeu.return_value = False
d["_repousse_jusqua"] = 480
controle(470, "report demandé")
d["_activite_tablette"] = 475
controle(485, "activité tablette")
d["_preavis_le"] = 510
controle(520, "préavis en cours")
controle(580, "conditions réunies")
d["_forcee_lancee"] = True
journal.reset_mock()
d["suivre_attente"](0, q, q, jeu)
journal.assert_not_called()
print("OK - attente, temporisation et arrêt du diagnostic")
