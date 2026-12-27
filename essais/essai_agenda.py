# -*- coding: utf-8 -*-
"""Agenda iCloud : un agenda d'essai (jamais le vrai) passe par le calendrier familial et « c'est quand… »."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import datetime, os, re, sys, tempfile
sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
import jarvis_infos as _ji   # jamais le vrai infos.json (son cache est réécrit quand il est périmé)
_copie = os.path.join(tempfile.mkdtemp(), "infos.json")
_ji.FICHIER = _copie
if "--avec-services-reels" not in sys.argv:
    _ji._departement = lambda: "31"
    def vacances_fictives(url):
        assert url.startswith(_ji.URL_VACANCES)
        jour = datetime.date.today()
        return {"results":[{"description":"Vacances d'hiver","population":"Élèves",
                           "start_date":(jour+datetime.timedelta(days=6)).isoformat(),
                           "end_date":(jour+datetime.timedelta(days=22)).isoformat()}]}
    _ji._json = vacances_fictives
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import jarvis_agenda as a, jarvis_foyer as f, jarvis_commandes as c

f.FICHIER_CALENDRIER = os.path.join(tempfile.mkdtemp(), "calendrier.json") if hasattr(f, "FICHIER_CALENDRIER") else None
d = datetime.date.today() + datetime.timedelta(days=1)
dd = d.strftime("%Y%m%d")
jour_ics = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"][d.weekday()]
ICS = f"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:1
DTSTART;TZID=Europe/Paris:{dd}T170000
DTEND;TZID=Europe/Paris:{dd}T180000
SUMMARY:Piscine
RRULE:FREQ=WEEKLY;BYDAY={jour_ics};COUNT=4
END:VEVENT
BEGIN:VEVENT
UID:3
DTSTART;TZID=Europe/Paris:{(d + datetime.timedelta(days=9)).strftime('%Y%m%d')}T101500
DTEND;TZID=Europe/Paris:{(d + datetime.timedelta(days=9)).strftime('%Y%m%d')}T110000
SUMMARY:Dentiste
LOCATION:Cabinet du centre
END:VEVENT
END:VCALENDAR"""
a.lien = "essai"
import jarvis_agenda_regles as _reg
H = _reg.vers_ici(datetime.datetime(d.year, d.month, d.day, 17), "Europe/Paris").hour      # 17 en France
assert H == 17 or datetime.datetime.now().astimezone().utcoffset() != datetime.timedelta(hours=1), H
a._telecharger = lambda: ICS
erreurs = 0
for phrase, attendu in [("qu'est-ce qu'on a demain ?", rf"Demain : à {H} heures?, Piscine"),
                        ("c'est quand le dentiste ?", r"Dentiste \(lieu : Cabinet du centre\)"),
                        ("c'est quand la piscine ?", rf"demain à {H} h : Piscine"),
                        ("c'est quand les prochaines vacances ?", r"vacances")]:
    r = c.commande_instantanee([phrase])
    ok = bool(r and re.search(attendu, r))
    erreurs += 0 if ok else 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » -> {r}")
ok = (a.rendez_vous_de_demain() or "").startswith(f"Demain dans l'agenda : à {H} h : Piscine")
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + "rappel de la veille :", a.rendez_vous_de_demain())
ok = a.commande("c'est quand le match de foot ?") is None
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + "« c'est quand le match » : absent de l'agenda, laissé à Claude")
print(f"erreurs : {erreurs}")
if erreurs:
    raise SystemExit(1)
