# -*- coding: utf-8 -*-
"""Essai du déplacement d'une fenêtre d'un écran à l'autre (1.81) avec deux faux écrans : aucune vraie fenêtre n'est touchée."""
import ctypes, ctypes.wintypes, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_fenetres as f


class FauxUser32:
    def __init__(self, ecran, zoomee, rect):
        self.ecran, self.zoomee, self.rect, self.actions = ecran, zoomee, rect, []
        self.MonitorFromWindow = type("F", (), {"restype": None, "argtypes": None})()
        self.MonitorFromWindow = self._mfw
        self.mfw_restype = None

    def _mfw(self, hwnd, mode):
        return self.ecran
    _mfw.restype = None
    _mfw.argtypes = None

    def IsZoomed(self, h):
        return self.zoomee

    def IsIconic(self, h):
        return 0

    def keybd_event(self, *a):
        pass

    def SetForegroundWindow(self, h):
        return 1

    def GetForegroundWindow(self):
        return 1

    def ShowWindow(self, h, mode):
        self.actions.append(("show", mode))

    def GetWindowRect(self, h, ref):
        r = ref._obj
        r.left, r.top, r.right, r.bottom = self.rect

    def SetWindowPos(self, h, a, x, y, w, hh, flags):
        self.actions.append(("pos", x, y, w, hh))


class Proxy:                      # laisse poser restype / argtypes sur la méthode sans erreur
    def __init__(self, faux):
        object.__setattr__(self, "_f", faux)

    def __getattr__(self, n):
        v = getattr(object.__getattribute__(self, "_f"), n)
        if n == "MonitorFromWindow":
            class M:
                restype = None
                argtypes = None
                def __call__(s, *a): return v(*a)
            return M()
        return v


ZONES = [(0, 0, 1920, 1040, 111), (1920, 0, 3840, 1040, 222)]
f.ecrans = lambda: ZONES
f.time.sleep = lambda s: None

def essai(ecran, zoomee, rect, sens):
    faux = FauxUser32(ecran, zoomee, rect)
    f.user32 = Proxy(faux)
    return f.vers_autre_ecran(5, sens), faux.actions

r, a = essai(111, False, (100, 100, 1100, 800), "autre")
print(r, a); assert r == "ok" and ("pos", 2020, 100, 1000, 700) in a, a
r, a = essai(222, False, (2020, 100, 3020, 800), "autre")
print(r, a); assert r == "ok" and ("pos", 100, 100, 1000, 700) in a, a            # en boucle
r, a = essai(111, True, (0, 0, 1920, 1040), "droite")
print(r, a); assert r == "ok" and ("show", 3) in a and ("show", 9) in a, a       # agrandie : elle le reste
r, a = essai(222, False, (2020, 100, 3020, 800), "droite")
print(r, a); assert r == "deja"
r, a = essai(111, False, (100, 100, 1100, 800), "gauche")
print(r, a); assert r == "deja"
f.ecrans = lambda: ZONES[:1]
r, a = essai(111, False, (100, 100, 1100, 800), "autre")
assert r == "un_seul"
print("OK : déplacement entre écrans")
