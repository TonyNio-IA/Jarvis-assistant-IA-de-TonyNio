# -*- coding: utf-8 -*-
"""1.82 : quand Gemini répond qu'il n'a pas Internet, Jarvis propose la recherche Google (sur « oui ») ;
la consigne de Gemini lui fait donner de mémoire ce qui ne change pas (note d'un film ancien...)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_local as l, jarvis_enfant, jarvis_extras, jarvis_assistants as a
jarvis_enfant.actif = lambda: False
jarvis_extras.invite = lambda: False
ok = ko = 0


def v(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    print(("  ok   " if cond else "  NON  ") + nom + ("" if cond else f" | {detail}"))


attente, ouvertes = [], []
Q = "Quelle est la note du film Street Fighter de 2006 ?"
for vous in (False, True):
    l._vous = lambda v_=vous: v_
    for rep in ("Je n'ai pas accès à Internet pour vérifier les notes des films. Tu pourras trouver cette information "
                "facilement sur un site spécialisé.",
                "Je ne peux pas vérifier cela sur Internet pour le moment.",
                "Je n'ai pas d'accès aux informations en temps réel.",
                "Je ne peux pas consulter les sites de cinéma."):
        attente.clear(); ouvertes.clear()
        r = l.proposer_google_apres_ia("Jarvis, " + Q, rep, attente.append, ouvertes.append)
        fin = "Voulez-vous que je la cherche sur Google ? Dites oui." if vous else "Veux-tu que je la cherche sur Google ? Dis oui."
        v(f"{'vous' if vous else 'tu'} : proposition après « {rep[:45]}… »", r.startswith(rep.rstrip()) and r.endswith(fin)
          and len(attente) == 1 and not ouvertes, r)
        if attente:
            dit = attente[0]()
            v("  sur « oui » : recherche Google de la question", dit == "Je lance la recherche." and ouvertes
              and ouvertes[0].startswith("https://www.google.com/search?q=Quelle+est+la+note+du+film+Street+Fighter")
              and "Jarvis" not in ouvertes[0], ouvertes)
l._vous = lambda: False
for rep in ("D'après mes connaissances, le film a une note d'environ 3 sur 10.", "Il fait beau à Toulouse.",
            "Ce n'est pas possible pour le moment.", "Jarvis n'a pas compris la demande : dis plutôt « mets ma musique »."):
    attente.clear()
    r = l.proposer_google_apres_ia(Q, rep, attente.append, ouvertes.append)
    v(f"pas de proposition : « {rep[:45]} »", r == rep and not attente, r)
jarvis_enfant.actif = lambda: True
attente.clear()
r = l.proposer_google_apres_ia(Q, "Je n'ai pas accès à Internet.", attente.append, ouvertes.append)
v("mode enfant : pas de proposition", r == "Je n'ai pas accès à Internet." and not attente)
jarvis_enfant.actif = lambda: False
import inspect
src = inspect.getsource(a)
v("consigne Gemini : l'information qui ne change pas se donne de mémoire", "réponds avec ce que tu sais" in src
  and "jeu déjà sorti et sa note" in src)
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
