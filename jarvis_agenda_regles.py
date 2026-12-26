# -*- coding: utf-8 -*-
"""JARVIS 2.23 - agenda relié : fuseaux horaires et répétitions (problèmes n° 229 et 230).

« Le 2e mardi du mois », « du lundi au vendredi », « le dernier vendredi », une réunion à 9 h à New York : les mêmes dates et
heures que dans l'agenda. L'alarme d'un rendez-vous ne remplace plus son titre. Les règles d'heure d'été sont calculées ici :
Windows et Python n'ont pas toujours la liste des fuseaux."""
import calendar, datetime as D, re
H = D.timedelta
def _dim(a, m, k):                       # k-ieme dimanche du mois (k = -1 : le dernier)
    j = [d for d in range(1, calendar.monthrange(a, m)[1] + 1) if D.date(a, m, d).weekday() == 6]; return j[k if k < 0 else k - 1]
def _ue(u, base): a = u.year; return base + (D.datetime(a, 3, _dim(a, 3, -1), 1) <= u < D.datetime(a, 10, _dim(a, 10, -1), 1))
def _us(u, base): a = u.year; return base + (D.datetime(a, 3, _dim(a, 3, 2), 2) - H(hours=base) <= u < D.datetime(a, 11, _dim(a, 11, 1), 2) - H(hours=base + 1))
FIXE = lambda u, base: base
Z = {}
for r, b, noms in [(_ue, 1, "Europe/Paris Europe/Brussels Europe/Madrid Europe/Berlin Europe/Rome Europe/Zurich Europe/Amsterdam Europe/Luxembourg Europe/Vienna Europe/Prague Europe/Stockholm Europe/Oslo Europe/Copenhagen Europe/Warsaw Europe/Monaco Romance_Standard_Time W._Europe_Standard_Time Central_European_Standard_Time Central_Europe_Standard_Time"),
                   (_ue, 0, "Europe/London Europe/Lisbon Europe/Dublin GMT_Standard_Time"), (_ue, 2, "Europe/Athens Europe/Helsinki Europe/Bucharest Europe/Kiev Europe/Kyiv GTB_Standard_Time FLE_Standard_Time"),
                   (_us, -5, "America/New_York America/Toronto America/Montreal Eastern_Standard_Time"), (_us, -6, "America/Chicago Central_Standard_Time"), (_us, -7, "America/Denver Mountain_Standard_Time"), (_us, -8, "America/Los_Angeles America/Vancouver Pacific_Standard_Time"),
                   (FIXE, 0, "UTC Etc/UTC GMT Africa/Abidjan Africa/Dakar Greenwich_Standard_Time"), (FIXE, 1, "Africa/Tunis Africa/Algiers Africa/Lagos"), (FIXE, 3, "Europe/Moscow Europe/Istanbul Asia/Riyadh Indian/Mayotte"), (FIXE, 4, "Asia/Dubai Indian/Reunion Indian/Mauritius"),
                   (FIXE, 5.5, "Asia/Kolkata Asia/Calcutta India_Standard_Time"), (FIXE, 7, "Asia/Bangkok Asia/Ho_Chi_Minh"), (FIXE, 8, "Asia/Shanghai Asia/Hong_Kong Asia/Singapore China_Standard_Time"), (FIXE, 9, "Asia/Tokyo Asia/Seoul Tokyo_Standard_Time"), (FIXE, -4, "America/Martinique America/Guadeloupe"), (FIXE, -3, "America/Cayenne America/Sao_Paulo"), (FIXE, 11, "Pacific/Noumea"), (FIXE, -10, "Pacific/Tahiti")]:
    for n in noms.split(): Z[n.replace("_", " ").lower()] = (r, b)
INCONNUS = set()
def vers_ici(moment, tzid):
    """Heure de la-bas -> heure de ce PC. Fuseau inconnu : heure telle quelle, et on le retient pour dire « heure a verifier »."""
    c = tzid.strip().strip('"').replace("_", " ").lower(); c = c if c in Z else next((k for k in Z if "/" in k and c.endswith(k)), c)
    if c not in Z: INCONNUS.add(tzid); return moment
    r, b = Z[c]; u = moment - H(hours=b); u = moment - H(hours=r(u, b))
    return u.replace(tzinfo=D.timezone.utc).astimezone().replace(tzinfo=None)
JI = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
def _jours_du_mois(a, m, regle, depart):
    n = calendar.monthrange(a, m)[1]; bm = [int(x) for x in regle.get("BYMONTHDAY", "").split(",") if re.fullmatch(r"[+-]?\d+", x)]; bd = [x for x in regle.get("BYDAY", "").split(",") if x[-2:] in JI]
    if bd:
        s = set()
        for x in bd:
            t = [d for d in range(1, n + 1) if D.date(a, m, d).weekday() == JI.index(x[-2:])]; k = x[:-2]
            if not k: s.update(t)
            elif abs(int(k)) <= len(t): s.add(t[int(k) if int(k) < 0 else int(k) - 1])
        if bm: s &= {d if d > 0 else n + 1 + d for d in bm}
    else: s = {d if d > 0 else n + 1 + d for d in (bm or [depart.day])}
    s = sorted(d for d in s if 1 <= d <= n); p = [int(x) for x in regle.get("BYSETPOS", "").split(",") if re.fullmatch(r"[+-]?\d+", x)]
    return sorted({s[k if k < 0 else k - 1] for k in p if abs(k) <= len(s)}) if p else s
def suite(depart, regle):
    """Tous les debuts, dans l'ordre, sans fin."""
    f = regle.get("FREQ", ""); pas = max(1, int(regle.get("INTERVAL", "1") or 1)); bd = [JI.index(x[-2:]) for x in regle.get("BYDAY", "").split(",") if x[-2:] in JI]; mois = [int(x) for x in regle.get("BYMONTH", "").split(",") if x.isdigit()]; k = 0
    while depart.year + (k // 366 if f == "DAILY" else 0) < 2200 and k < 200000:
        if f == "DAILY":
            c = depart + H(days=k * pas)
            if (not bd or c.weekday() in bd) and (not mois or c.month in mois): yield c
        elif f == "WEEKLY":
            l = depart - H(days=depart.weekday()) + H(weeks=k * pas)
            for j in sorted(bd or [depart.weekday()]):
                if l + H(days=j) >= depart: yield l + H(days=j)
        elif f in ("MONTHLY", "YEARLY"):
            if f == "MONTHLY": x = depart.month - 1 + k * pas; lm = [(depart.year + x // 12, x % 12 + 1)]
            else: lm = [(depart.year + k * pas, m) for m in (mois or [depart.month])]
            for a, m in lm:
                if a > 2199: return
                for d in _jours_du_mois(a, m, regle, depart):
                    c = depart.replace(year=a, month=m, day=d)
                    if c >= depart: yield c
        else: yield depart; return
        k += 1
def brancher(A):
    """Remplace dans jarvis_agenda la lecture des dates, des répétitions et des événements."""
    va = A._date
    def date(v, p):
        m, j = va(v, p); t = re.search(r"TZID=([^;:]+|\"[^\"]+\")", p)
        return (vers_ici(m, t[1]), j) if t and not j and not v.strip().endswith("Z") else (m, j)
    def occurrences(ev, debut, fin):
        dep = ev["debut"]; duree = (ev.get("fin") or dep + (H(days=1) if ev.get("journee") else H(hours=1))) - dep; r = ev.get("regle")
        if not r: return [dep] if dep < fin and dep + duree > debut else []
        n = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None; j = None
        if r.get("UNTIL"): j = A._date(r["UNTIL"], "")[0] + (H(days=1) if len(r["UNTIL"]) == 8 else H())
        if n is None and r.get("FREQ") in ("DAILY", "WEEKLY") and debut > dep:         # partir pres de la date voulue
            u = 7 * max(1, int(r.get("INTERVAL", "1") or 1)) if r["FREQ"] == "WEEKLY" else max(1, int(r.get("INTERVAL", "1") or 1)); s = max(0, ((debut - duree - dep).days // u - 1)) * u
            dep2 = dep + H(days=s) if r["FREQ"] == "DAILY" else dep - H(days=dep.weekday()) + H(days=s) if s else dep
            if r["FREQ"] == "WEEKLY" and "BYDAY" not in r: r = dict(r, BYDAY=JI[dep.weekday()])
        else: dep2 = dep
        res = []
        for i, c in enumerate(suite(dep2, r)):
            if (j and c > j) or (n is not None and i >= n) or c >= fin: break
            if c >= dep and c.date() not in ev["exdates"] and c + duree > debut: res.append(c)
        return res
    vb = A._evenements_bruts
    def bruts(texte):
        l = A._lignes(texte); out = []; al = 0; deb = None
        for x in l:
            if x == "BEGIN:VALARM": al = 1
            elif x == "END:VALARM": al = 0
            elif not al:
                if x.startswith("DTSTART"): deb = x
                m = re.match(r"DURATION:P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?$", x)
                if m and deb:
                    cle, v = deb.split(":", 1); w, d, h, mi = (int(y or 0) for y in m.groups()); jour = "VALUE=DATE" in cle; b = D.datetime.strptime(v[:15], "%Y%m%dT%H%M%S") if not jour else D.datetime.strptime(v[:8], "%Y%m%d"); b += H(weeks=w, days=d, hours=h, minutes=mi)
                    x = "DTEND" + cle[7:] + ":" + (b.strftime("%Y%m%d") if jour else b.strftime("%Y%m%dT%H%M%S") + ("Z" if v.strip().endswith("Z") else ""))
                out.append(x)
        return vb("\r\n".join(out))
    A._date, A._occurrences, A._evenements_bruts = date, occurrences, bruts
