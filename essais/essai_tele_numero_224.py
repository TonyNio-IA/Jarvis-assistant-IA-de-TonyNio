# -*- coding: utf-8 -*-
"""2.24 : choisir une télé, une console ou un appareil par son numéro. Un numéro faux est expliqué et redemandé ; l'annulation n'est pas
une télé introuvable. Saisies fictives : aucun réseau, aucun appareil."""
import builtins, contextlib, getpass, io, os, sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_associer_tele as A, jarvis_associer_ps5 as P, jarvis_enfant, jarvis_extras, jarvis_maison as M, jarvis_mails, jarvis_tele as T, jarvis_tele_reseau as R
ok = []


def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK    " if cond else "NON   ", nom, "" if cond else f"| {str(detail)[:400]}", flush=True)


class Saisies:
    def __init__(self, *reponses): self.reste, self.demandes = list(reponses), []
    def __call__(self, question=""):
        self.demandes.append(question)
        if not self.reste: raise EOFError
        return self.reste.pop(0)


DEUX = [{"nom": "Télé du salon", "ip": "192.0.2.10"}, {"nom": "Télé de la chambre", "ip": "192.0.2.11"}]


def executer_simulation(coroutine):
    # L'association fictive ne fait aucune attente. La boucle Windows ouvrirait une
    # paire de connexions même sans appareil, ce que le bac interdit à juste titre.
    try:
        coroutine.send(None)
    except StopIteration as fin:
        return fin.value
    finally:
        coroutine.close()
    raise AssertionError("Une attente non simulée est apparue pendant l'association")


def outil(liste, *reponses, associe=True):
    """L'outil entier : (texte affiché, adresses associées, télé retenue, diagnostics, saisies)."""
    s, associees, gardees, codes, j = Saisies(*reponses), [], [], [], io.StringIO()

    async def associer(ip):
        associees.append(ip); return associe
    with patch.object(builtins, "input", s), patch.object(R, "chercher", lambda **k: list(liste)), patch.object(T, "_adresse_freebox", lambda **k: None), \
            patch.object(A, "associer", associer), patch.object(R, "garder", gardees.append), patch.object(M, "diagnostic", lambda f, c: codes.append(c)), \
            patch.object(sys, "argv", ["jarvis_associer_tele.py"]), contextlib.redirect_stdout(j):
        with patch("asyncio.run", executer_simulation):
            A.main()
    return j.getvalue(), associees, gardees, codes, s


t, a, g, c, s = outil(DEUX, "2", "")
v(a == ["192.0.2.11"] and g == ["Télé de la chambre"] and not c, "bon numéro du premier coup", (t, a, g, c))
for faux in ("9", "0", "abc", "²", "-1", "1 2", "99999"):
    t, a, g, c, s = outil(DEUX, faux, "2", "")
    v(a == ["192.0.2.11"] and g == ["Télé de la chambre"] and not c, f"« {faux} », puis 2 : redemandé, la bonne télé est associée", (t, a, c))
    v("de 1 à 2" in t and "ne trouve pas" not in t, "   l'erreur est expliquée, sans parler de télé introuvable", t)
for ecrit, ip in (("1.", "192.0.2.10"), (" 2 ", "192.0.2.11"), ("n°2", "192.0.2.11"), ("numéro 1", "192.0.2.10"), ("la 2", "192.0.2.11")):
    t, a, g, c, s = outil(DEUX, ecrit, "")
    v(a == [ip], f"« {ecrit} » est compris", (t, a))
for nom, rep in (("Entrée sans rien", ("", "")), ("cinq réponses fausses", ("9",) * 5 + ("",)), ("saisie fermée", ())):
    try:
        t, a, g, c, s = outil(DEUX, *rep)
    except EOFError:                                   # seul le « Appuie sur Entrée pour fermer » final peut encore la rencontrer
        t, a, g, c = "Aucune télé choisie", [], [], []
    v(not a and not g and not c and "Aucune télé choisie" in t and "ne trouve pas" not in t, f"{nom} : rien de changé, aucun diagnostic « injoignable »", (t, a, g, c))
t, a, g, c, s = outil([], "")
v(not a and c == ["tv_injoignable"] and "ne trouve pas" in t, "vraiment aucune télé : le message et le diagnostic d'avant", (t, c))
t, a, g, c, s = outil(DEUX[:1], "")
v(a == ["192.0.2.10"] and len(s.demandes) == 1, "une seule télé : aucun numéro demandé, comme avant", (t, a, s.demandes))
t, a, g, c, s = outil(DEUX, "", "")
t2, a2, g2, c2, s2 = outil([], "")
v(c2 == ["tv_injoignable"], "l'annulation précédente ne masque pas une vraie absence", (t2, c2))

s, j = Saisies("7", "x", "2"), io.StringIO()
with patch.object(P, "input", s, create=True), contextlib.redirect_stdout(j), patch.object(P, "_print", builtins.print):
    r = P.choisir([("Salon", "192.0.2.20"), ("Chambre", None)])
v(r == ("Chambre", None) and j.getvalue().count("n'est pas dans la liste") == 2, "PS5 : les numéros faux sont expliqués", (r, j.getvalue()))

etats = [{"entity_id": "light.a", "state": "off", "attributes": {}}, {"entity_id": "light.b", "state": "off", "attributes": {}}]
s, j = Saisies("https://maison.invalid:8123", "9", "deux", "2", "salon", "", "non"), io.StringIO()
with patch.object(builtins, "input", s), patch.object(getpass, "getpass", lambda *_: "fictif"), patch.object(M, "_verifier_contexte", lambda: None), patch.object(M, "appel", lambda cfg, c, d=None: etats), \
        patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: False), patch.object(jarvis_mails, "profil_actif", lambda: "fictif"), contextlib.redirect_stdout(j):
    M.associer()
v(j.getvalue().count("de 1 à 2") == 2 and "lumiere salon → light.b" in j.getvalue(), "Home Assistant : numéro faux expliqué, puis le bon appareil", j.getvalue())
v(not M.fichier("fictif").exists(), "   « non » à la fin : rien d'enregistré")
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés."); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
