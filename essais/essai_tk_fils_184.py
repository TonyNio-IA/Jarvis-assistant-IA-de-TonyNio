# -*- coding: utf-8 -*-
"""1.84 : une fenêtre Tk ouverte puis fermée dans un fil ne doit jamais être libérée depuis le fil principal
(rapport d'un PC en 1.83 : « the Tcl interpreter is leaked... », puis arrêt de Jarvis).
Partie 1 : sans protection, on reproduit l'avertissement. Partie 2 : avec jarvis_tk_sur, plus rien."""
import gc, os, subprocess, sys, textwrap

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = textwrap.dedent(r'''
    import gc, sys, threading, warnings, tkinter as tk, tkinter.font as tkf
    warnings.simplefilter("always")
    warnings.showwarning = lambda m, *a, **k: print("AVERTISSEMENT", m, flush=True)   # dans l'ordre, sur la sortie
    sys.path.insert(0, %r)
    if %r:
        import jarvis_tk_sur
    gardes = []
    def fenetre():
        r = tk.Tk(); r.withdraw()
        v = tk.StringVar(r, "x"); p = tkf.Font(r, family="Arial", size=12)
        img = tk.PhotoImage(master=r, width=4, height=4)
        lab = tk.Label(r, textvariable=v, font=p, image=img); lab.pack()
        r.after(50, r.destroy); r.mainloop()
        gardes.append((r, v, p, img, lab))       # comme une fermeture gardée ailleurs : libérée plus tard par un autre fil
    for _ in range(3):
        t = threading.Thread(target=fenetre); t.start(); t.join()
    gardes.clear(); gc.collect()
    print("FIN OK")
''')
ok = True
for proteger in (False, True):
    p = subprocess.run([sys.executable, "-X", "utf8", "-c", CODE % (ICI, proteger)], capture_output=True, text=True, timeout=60, encoding="utf-8")
    sortie = p.stdout + p.stderr
    pendant = p.stdout.split("FIN OK")[0]            # ce qui arrive pendant que Jarvis tourne (pas à sa fermeture)
    fuite = "leaked" in pendant or "main thread is not in main loop" in pendant
    print(("avec" if proteger else "sans"), "protection : code", p.returncode, "| avertissement Tk :", fuite)
    if proteger:
        ok &= p.returncode == 0 and not fuite and "FIN OK" in sortie
        if not ok:
            print(sortie[-1500:])
    else:
        print("   (reproduit le problème du rapport :", "oui" if fuite or p.returncode else "non", ")")
print("RÉSULTAT :", "OK" if ok else "ÉCHEC")
sys.exit(0 if ok else 1)
