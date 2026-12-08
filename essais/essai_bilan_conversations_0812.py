# -*- coding: utf-8 -*-
"""Bilan des conversations du 07/12/2026, corrigé le 08/12/2026 : chaque phrase vue chez un utilisateur devient un essai.
Tout passe par le bac à sable (rien n'est lancé sur le PC, pas d'Internet) ; la météo et les villes sont simulées."""
import datetime, os, sys
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bac_a_sable as B          # copie de Jarvis à part, réseau, programmes, clavier et son bloqués
c = B.c

ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


def dit(phrase):
    _traitee, r, actions = B.essayer(phrase)
    return str(r or ""), actions


# ---------- 1. la musique ne se lance plus pour n'importe quoi ----------
for p in ("mets la vidéo", "mets une vidéo", "mets moi une vidéo"):
    r, actions = dit(p)
    verifier(f"« {p} » demande laquelle, sans rien lancer", "Quelle vidéo" in r and not any("ouvre" in a for a in actions))
for p in ("mets les couleurs de Vice City", "Mais les couleurs de Vice City", "mets le thème Vice City"):
    r, actions = dit(p)
    verifier(f"« {p} » change le thème", "Vice City" in r and not any("youtube" in a for a in actions))
for p in ("Peux-tu me mettre les impôts", "Mais moi je vais comment pour regarder la vidéo", "mets tout en standby"):
    r, actions = dit(p)
    verifier(f"« {p} » ne lance aucune vidéo", not any("youtube" in a.lower() for a in actions))

# ---------- 2. les actualités ----------
for p in ("quelles sont les actualités", "c'est quoi les infos aujourd'hui", "donne-moi les news", "quoi de neuf dans le monde",
          "résume-moi l'actualité", "les gros titres", "mets les infos", "les dernières nouvelles"):
    r, _a = dit(p)
    verifier(f"« {p} » -> les infos du jour (pas l'IA, pas les nouveautés de Jarvis)",
             "actualités" in r and "version" not in r)
for p in ("les actualités sportives", "actualités de Niort", "faits divers dans les Deux-Sèvres",
          "quelles sont les actualités locales"):
    r, _a = dit(p)
    verifier(f"« {p} » -> recherche d'actualités sur le sujet", "actualités" in r or "Internet" in r)
r, _a = dit("quoi de neuf")
verifier("« quoi de neuf » seul reste les nouveautés de Jarvis", "actualités" not in r)

# ---------- 3. commandes mal comprises ----------
attendus = {
    "qu'est ce que tu sais faire": "Je réponds tout de suite",
    "qu'est ce que tu sais faire ?": "Je réponds tout de suite",
    "la voix est trop basse": "Volume",
    "ta voix est trop forte": "Volume",
    "monte ta voix": "Volume",
    "quel modèle ?": "Je suis Jarvis",
    "arrête ma musique": "pause",
    "mets-toi en pause et je peux manger": "veille",
    "Coupe la musique": "pause",
    "ouvre les paramètres de Windows": "paramètres de Windows",
    "change mon nom": "appelle-moi",
    "comment te désinstaller": "Désinstaller Jarvis",
    "Tu fonctionnes hors ligne ?": "Sans Internet",
    "salem": "Je parle français",
    "Merhaba": "Je parle français",
}
for p, attendu in attendus.items():
    r, _a = dit(p)
    verifier(f"« {p} » compris sans IA", attendu.lower() in r.lower())
r, _a = dit("la liste des mangas 2026")
verifier("« la liste des mangas 2026 » n'est pas la liste de courses", "courses" not in r.lower())
for p in ("caca", "Philips Philips"):
    r, _a = dit(p)
    verifier(f"« {p} » sans IA : réponse courte, pas le long message sur Claude",
             "pas bien compris" in r and "Claude" not in r)

# ---------- 4. météo et ville (réseau simulé) ----------
import jarvis_commandes as J
vrai_lieu, vrai_json = J._lieu, J._json
J._lieu = lambda nom: (nom or "Niort", 46.3, -0.46)
J._json = lambda url: {"current": {"temperature_2m": 8, "apparent_temperature": 6, "weather_code": 3, "wind_speed_10m": 10, "wind_gusts_10m": 20},
                       "daily": {"weather_code": [3] * 8, "temperature_2m_min": [2] * 8, "temperature_2m_max": [9] * 8,
                                 "precipitation_probability_max": [40] * 8, "precipitation_sum": [1] * 8,
                                 "snowfall_sum": [0] * 8, "wind_speed_10m_max": [15] * 8, "wind_gusts_10m_max": [30] * 8,
                                 "time": [(datetime.date.today() + datetime.timedelta(i)).isoformat() for i in range(8)]},
                       "hourly": {"time": [(datetime.datetime.combine(datetime.date.today(), datetime.time())
                                            + datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M") for h in range(192)],
                                  "temperature_2m": [7] * 192, "weather_code": [3] * 192,
                                  "precipitation_probability": [30] * 192}}
for p, attendu in (("quel temps fait-il à Lyon", "Lyon"), ("quelle météo demain à Marseille", "Demain à Marseille"),
                   ("quel temps ce week-end", "week-end"), ("quel temps cette semaine", "semaine")):
    r, _a = dit(p)
    verifier(f"« {p} » -> météo par Jarvis", attendu.lower() in r.lower())
jour = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"][(datetime.date.today().weekday() + 4) % 7]
r, _a = dit(f"quel temps fera-t-il {jour}")
verifier(f"« quel temps fera-t-il {jour} » -> ce jour-là", jour in r.lower())
J._lieu, J._json = vrai_lieu, vrai_json
for p in ("ma ville est La Maison", "ma ville est Ok", "ma ville est chez moi"):
    r, _a = dit(p)
    verifier(f"« {p} » refusé (ce n'est pas une ville)", "n'est pas une ville" in r)
vrai_chercher = J._chercher_ville
J._chercher_ville = lambda nom, indice="": {"name": "Port Moresby", "latitude": -9.4, "longitude": 147.1,
                                            "country_code": "PG", "country": "Papouasie-Nouvelle-Guinée"}
ecrit = []
vrai_enregistrer = J._enregistrer_ville
J._enregistrer_ville = lambda choix: ecrit.append(choix) or "noté"
r, _a = dit("ma ville est Port Moresby")
verifier("ville à l'étranger : confirmation demandée, rien d'enregistré", "Dis oui" in r or "Dites oui" in r and not ecrit)
J._chercher_ville = lambda nom, indice="": {"name": "Niort", "latitude": 46.3, "longitude": -0.46, "country_code": "FR",
                                            "country": "France", "admin1": "Nouvelle-Aquitaine"}
r, _a = dit("ma ville est Niort")
verifier("ville en France : enregistrée tout de suite", ecrit and ecrit[-1]["name"] == "Niort")
J._chercher_ville, J._enregistrer_ville = vrai_chercher, vrai_enregistrer

# ---------- 5, 6. ce que l'IA sait de Jarvis, et pas de fausses promesses ----------
import jarvis_actions_ia as A
import jarvis_appareils
consigne = A.consigne()
for morceau in ("actualités", "météo", "Désinstaller Jarvis", "configure ma clé API", "Ne promets jamais", "voix de femme"):
    verifier(f"consigne de l'IA : « {morceau} »", morceau in consigne)
import jarvis_claude_reglages  # noqa: F401  (déjà chargé par le bac à sable)
src = open(os.path.join(B.DOSSIER, "jarvis_claude.py"), encoding="utf-8").read()
verifier("Claude ne dit plus « l'amélioration sera faite dans une prochaine version »",
         "sera faite dans une prochaine version" not in src)
import jarvis_contenu_externe
verifier("une phrase de l'utilisateur n'est jamais un « contenu extérieur »",
         "n'est jamais un contenu extérieur" in jarvis_contenu_externe.consigne())
import jarvis_rapports
vrai_niveau = jarvis_rapports.niveau
jarvis_rapports.niveau = lambda: "aucun"
r = jarvis_appareils.commande("allume la Livebox") or jarvis_appareils.commande("allume la Philips Hue") or ""
verifier("appareil non géré, sans rapports : pas de « je le note »", "note" not in r.lower())
jarvis_rapports.niveau = vrai_niveau

# ---------- 7. réflexion d'une IA locale jamais lue ----------
import jarvis_assistants
verifier("réflexion en anglais avant la réponse : enlevée",
         jarvis_assistants.sans_reflexion("Let me parse this voice command carefully.\n\nIl est midi.") == "Il est midi.")
verifier("balise </think> seule : enlevée", jarvis_assistants.sans_reflexion("blabla</think>Bonjour !") == "Bonjour !")
verifier("réponse normale : intacte", jarvis_assistants.sans_reflexion("Bien sûr.\n\nVoilà.") == "Bien sûr.\n\nVoilà.")
verifier("FAIRERE: jamais lu", "FAIRE" not in A.retirer("D'accord.\nFAIRERE: mets le volume à 90"))

# ---------- 9, 10. installateur et certificats ----------
racine = os.path.dirname(ICI)
for nom in ("Installer-Jarvis.bat", "corps.ps1"):
    chemin = os.path.join(racine, "installateur", nom)
    if os.path.exists(chemin):
        verifier(f"{nom} parle de Parakeet", "Parakeet" in open(chemin, encoding="utf-8", errors="replace").read())
import ssl
import jarvis_config  # noqa: F401
verifier("les connexions sécurisées ajoutent les certificats de Mozilla (Windows neuf)",
         getattr(ssl, "_jarvis_certifi", False))

print(f"\n{ok} OK, {ko} RATÉ(S)")
B._menage()
sys.exit(1 if ko else 0)
