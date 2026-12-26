# -*- coding: utf-8 -*-
"""Les couleurs de Jarvis pour les petites fenêtres (QR code du Wi-Fi invité, rappel confié à Windows, IA locale) :
le même thème que les Réglages (celui choisi pour le réacteur).
Jarvis 2 : les couleurs viennent de jarvis_theme ; avant, ce module chargeait toute la fenêtre des réglages pour les
connaître. Si quelque chose manque, repli sur la palette violette : une fenêtre ne s'ouvre jamais en erreur à cause du thème."""
import jarvis_theme

DEFAUT = dict(jarvis_theme.DEFAUT)


def couleurs():
    """Un dictionnaire FOND, PANNEAU, PANNEAU2, BORD, SURVOL, ASCENS, OFF, CREUX, ENCRE, ACCENT, TEXTE, DISCRET."""
    try:
        t = jarvis_theme.couleurs()
        if all(str(t.get(k, "")).startswith("#") for k in DEFAUT):
            return t
    except Exception:
        pass
    return dict(DEFAUT)


def appliquer(fenetre, t=None):
    """Fond et texte par défaut de la fenêtre : les éléments créés ensuite sans couleur sont lisibles."""
    t = t or couleurs()
    try:
        fenetre.configure(bg=t["FOND"])
        for classe, opts in {
            "Button": dict(background="PANNEAU2", foreground="TEXTE", activeBackground="SURVOL",
                           activeForeground="TEXTE", disabledForeground="DISCRET"),
            "Entry": dict(background="CREUX", foreground="TEXTE", insertBackground="ACCENT"),
            "Text": dict(background="CREUX", foreground="TEXTE", insertBackground="ACCENT"),
            "Checkbutton": dict(background="FOND", selectColor="CREUX", activeBackground="PANNEAU"),
        }.items():
            for option, cle in opts.items():
                fenetre.option_add("*"+classe+"."+option,t[cle])
        fenetre.option_add("*Button.relief","flat")
        fenetre.option_add("*Button.cursor","hand2")
        fenetre.option_add("*Button.font","{Segoe UI Semibold} 10")
        fenetre.option_add("*Button.highlightColor",t["ACCENT"])
        fenetre.option_add("*Entry.relief","flat")
        fenetre.option_add("*Entry.highlightThickness",1)
        fenetre.option_add("*Entry.highlightBackground",t["BORD"])
        fenetre.option_add("*Entry.highlightColor",t["ACCENT"])
        fenetre.option_add("*Foreground", t["TEXTE"])
        fenetre.option_add("*Label.Background", t["FOND"])
        fenetre.option_add("*Frame.Background", t["FOND"])
    except Exception:
        pass
    habiller(fenetre, t)
    return t


def _surveiller_erreurs(fenetre):
    # Tk délègue les erreurs de toutes les fenêtres filles à la racine.
    racine = fenetre._root()
    if getattr(racine, "_diagnostic_installe", False):
        return
    original = racine.report_callback_exception

    def signaler(classe, valeur, trace):
        try:
            import sys
            r = sys.modules.get("jarvis_rapports")
            if r and r._diagnostic_complet():
                r.diagnostic("interface", "exception")
                r.erreur("interface", valeur)
        except Exception:
            pass
        return original(classe, valeur, trace)

    racine.report_callback_exception = signaler
    racine._diagnostic_installe = True


def habiller(fenetre, t=None):
    """Jarvis 2 : l'icône de Jarvis (au lieu de la plume de Tk) et la barre de titre sombre de Windows 10/11, comme
    la fenêtre des réglages. Rien ne casse si Windows ou le fichier d'icône ne suivent pas."""
    try:
        _surveiller_erreurs(fenetre)
    except Exception:
        pass
    try:
        import jarvis_config
        icone = jarvis_config.chemin("installateur", "jarvis.ico")
        if hasattr(fenetre, "iconbitmap") and __import__("os").path.exists(icone):
            fenetre.iconbitmap(icone)
    except Exception:
        pass
    try:
        import ctypes
        fenetre.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(fenetre.winfo_id()) or fenetre.winfo_id()
        sombre = ctypes.c_int(1)
        palette = t or couleurs()
        for attr, cle in ((34,"BORD"),(35,"FOND"),(36,"TEXTE")):
            valeur = ctypes.c_uint32(int.from_bytes(bytes.fromhex(palette[cle][1:]),"little"))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,attr,ctypes.byref(valeur),4)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(sombre), ctypes.sizeof(sombre))
    except Exception:
        pass

def taille(fenetre, largeur, hauteur, marge=100):
    """2.23 (n° 220) : (largeur, hauteur) à l'échelle de Windows, sans jamais dépasser l'écran."""
    try:
        f = max(1.0, fenetre.winfo_fpixels("1i") / 96)
    except Exception:
        f = 1.0
    return min(round(largeur * f), fenetre.winfo_screenwidth() - 60), min(round(hauteur * f), fenetre.winfo_screenheight() - marge)


def titre_entier(titre, fenetre):
    """2.23 (n° 124, 200) : « JARVIS / JARVIS - SIGNALER UN PROBLÈM » : le titre coupé est repris entier, le nom n'est dit qu'une fois."""
    import re
    debut, barre, nom = str(titre).partition("    /    ")
    if not barre or "RAPPORT" in nom.upper():
        return titre
    entier = str(fenetre or "").upper()
    if len(nom) >= 20 and entier.startswith(nom.upper()):
        nom = entier
    nom = re.sub(r"^JARVIS\s*[-–—:•]\s*", "", nom, flags=re.I)
    return debut + barre + nom


def bandeau(parent, t, titre):
    """Petit en-tête commun, tracé une fois par changement de taille."""
    import tkinter as tk
    try:
        titre = titre_entier(titre, parent.winfo_toplevel().title())
    except Exception:
        pass
    f = max(1, parent.winfo_fpixels("1i")/96)
    h = int(32*f)
    c = tk.Canvas(parent,height=h,bg=t["FOND"],borderwidth=0,highlightthickness=0)
    c.pack(fill="x",side="top")
    def peindre(ev):
        c.delete("all")
        x,y = int(21*f),h//2
        for rayon,col in ((10,"BORD"),(7,"ACCENT"),(3,"TEXTE")):
            r=int(f*rayon)
            c.create_oval(x-r,y-r,x+r,y+r,outline=t[col],width=max(1,int(f)))
        texte = c.create_text(40*f,y,text=titre,anchor="w",fill=t["ACCENT"],font=("Segoe UI Semibold",9))
        try:                                          # 2.23 : pas la place : sans les lettres espacées, puis plus petit
            place = ev.width-85*f
            if c.bbox(texte)[2]-40*f > place:
                c.itemconfigure(texte,text=str(titre).replace("J A R V I S    /    ","JARVIS / "))
            if c.bbox(texte)[2]-40*f > place:
                c.itemconfigure(texte,font=("Segoe UI Semibold",8))
        except Exception:
            pass
        for i in range(3):
            a=ev.width-(17+i*6)*f
            c.create_line(a,y-4*f,a-4*f,y+4*f,fill=t["ACCENT" if i==2 else "BORD"],width=2)
        c.create_line(0,h-1,ev.width,h-1,fill=t["BORD"])
    c.bind("<Configure>",peindre)
    return c


def dialogue(natif):
    """Fenêtre modale liée au bon parent. Repli natif pour les options spécifiques."""
    import tkinter as tk
    class Dialogue:
        def __getattr__(self, nom):
            original = getattr(natif,nom)
            if getattr(original, "__module__", None) != "tkinter.messagebox":
                return original
            if nom not in ("askyesno","showwarning","showerror","showinfo"):
                return original
            def ouvrir(title=None,message=None,**options):
                parent=options.get("parent")
                if not isinstance(parent,tk.Misc) or not parent.winfo_viewable() or set(options)-{"parent"} or not message or len(str(message))>460:
                    return original(title,message,**options)
                question=nom=="askyesno"
                valeur=[False if question else "ok"]
                precedent=parent.grab_current()
                focus=parent.focus_get()
                f=tk.Toplevel(parent)
                try:
                    f.withdraw()
                    f.title(title or "Jarvis")
                    f.transient(parent.winfo_toplevel())
                    t=appliquer(f)
                    bandeau(f,t,"J A R V I S    /    "+dict(askyesno="CONFIRMATION",showwarning="ATTENTION",
                            showinfo="INFORMATION",showerror="ERREUR")[nom])
                    largeur=min(int(f.winfo_fpixels("1i")*4.8),int(.77*f.winfo_screenwidth()))
                    tk.Label(f,text=message,justify="left",wraplength=largeur,font=("Segoe UI",11)).pack(
                        anchor="w",padx=24,pady=20)
                    barre=tk.Frame(f)
                    barre.pack(fill="x",padx=20,pady=(0,18))
                    def valider():
                        valeur[0]=True if question else "ok"
                        f.destroy()
                    def action(libelle,cmd):
                        b=tk.Button(barre,text=libelle,width=10,pady=5,command=cmd,takefocus=1)
                        b.pack(side="right",padx=4)
                        b.bind("<Return>",lambda ev:b.invoke())
                        return b
                    if question:
                        action("Oui",valider)
                    principal=action("Non" if question else "OK",f.destroy)
                    principal.configure(bg=t["ACCENT"],fg=t["ENCRE"])
                    f.bind("<Escape>",lambda ev:f.destroy())
                    f.update_idletasks()
                    w,h=f.winfo_reqwidth(),f.winfo_reqheight()
                    if h>f.winfo_screenheight()-90 or w>f.winfo_screenwidth()-40:
                        f.destroy()
                        return original(title,message,**options)
                    x=max(0,min(f.winfo_screenwidth()-w,parent.winfo_rootx()+(parent.winfo_width()-w)//2))
                    y=max(35,min(f.winfo_screenheight()-h-65,parent.winfo_rooty()+(parent.winfo_height()-h)//2))
                    f.geometry(f"+{x}+{y}")
                    f.deiconify()
                    f.wait_visibility()
                    f.grab_set()
                    principal.focus_set()
                    parent.wait_window(f)
                    return valeur[0]
                finally:
                    try:
                        if f.winfo_exists(): f.destroy()
                        if precedent and precedent.winfo_exists(): precedent.grab_set()
                        if focus and focus.winfo_exists(): focus.focus_set()
                    except tk.TclError:
                        pass
            return ouvrir
    return Dialogue()


def corps_guide(f, T):
    """Le texte et ses actions défilent ensemble. Le pied reste accessible."""
    import tkinter as tk
    from jarvis_fenetre_adaptee import Defilant
    cadre = Defilant(f, T)
    cadre.pack(fill="both", expand=True, padx=(16, 5))
    page, vue = cadre.contenu, cadre.toile
    vue.configure(takefocus=True)
    def suivre(e):
        if str(e.widget).startswith(str(page) + ".") and vue.winfo_height() > 1:
            y = e.widget.winfo_rooty() - vue.winfo_rooty()
            if y < 0 or y + e.widget.winfo_height() > vue.winfo_height():
                vue.yview_moveto((e.widget.winfo_rooty() - page.winfo_rooty()) / max(1, page.winfo_height()))
    f.bind("<FocusIn>", suivre, add="+")
    return cadre
