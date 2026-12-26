# -*- coding: utf-8 -*-
"""
Jarvis - vraie transparence de la fenêtre du réacteur (30/11/2026, Mode Holo).

Avant : un pixel de la fenêtre était soit tout à fait visible, soit invisible (une « couleur clé »). Pas de lueur
douce sur le bureau, pas de verre translucide.
Ici, chaque pixel a sa propre transparence (fonction UpdateLayeredWindow de Windows, gratuite et intégrée) :
  - le dessin habituel (réacteur, panneaux, discussion) reste net et opaque ;
  - la « lumière » (faisceaux, grille, anneaux du Mode Holo) est translucide : on voit le bureau à travers ;
  - un halo doux entoure tout, sur le bureau ;
  - le « verre » (la table) est une teinte sombre à demi transparente.
Si Windows refuse (très vieux PC, bureau à distance...), l'affichage revient tout seul à l'ancienne méthode.
"""
import ctypes
import ctypes.wintypes as w

import numpy as np
import pygame

user32 = ctypes.WinDLL("user32")
gdi32 = ctypes.WinDLL("gdi32")
user32.UpdateLayeredWindow.argtypes = [w.HWND, w.HDC, ctypes.c_void_p, ctypes.c_void_p, w.HDC, ctypes.c_void_p,
                                       w.DWORD, ctypes.c_void_p, w.DWORD]
user32.UpdateLayeredWindow.restype = w.BOOL
user32.GetDC.restype = w.HDC
user32.GetDC.argtypes = [w.HWND]
user32.ReleaseDC.argtypes = [w.HWND, w.HDC]
gdi32.CreateCompatibleDC.restype = w.HDC
gdi32.CreateCompatibleDC.argtypes = [w.HDC]
gdi32.CreateDIBSection.restype = w.HBITMAP
gdi32.CreateDIBSection.argtypes = [w.HDC, ctypes.c_void_p, w.UINT, ctypes.POINTER(ctypes.c_void_p), w.HANDLE, w.DWORD]
gdi32.SelectObject.restype = w.HGDIOBJ
gdi32.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
gdi32.DeleteObject.argtypes = [w.HGDIOBJ]
gdi32.DeleteDC.argtypes = [w.HDC]

SEUIL_CLIC = 10            # en dessous de cette opacité, le clic passe au travers (vers le bureau)


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG), ("biPlanes", w.WORD),
                ("biBitCount", w.WORD), ("biCompression", w.DWORD), ("biSizeImage", w.DWORD),
                ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG), ("biClrUsed", w.DWORD),
                ("biClrImportant", w.DWORD)]


class _BLEND(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte), ("SourceConstantAlpha", ctypes.c_ubyte),
                ("AlphaFormat", ctypes.c_ubyte)]


class Composeur:
    """Assemble l'image (dessin net + lumière + verre + halo) et l'envoie à Windows avec sa transparence."""

    def __init__(self, hwnd, cle):
        self.hwnd = hwnd
        self.cle = cle
        self.taille = None
        self.dc = self.bmp = self.ancien = None
        self.bits = ctypes.c_void_p()
        self.actif = True
        self.halo = 0.62           # force du halo doux autour du dessin
        self.noir = None
        self._alpha = self._m = None
        self.frange = self.lignes = None
        self.zones_lisibles = None
        self.fonds_lisibles = None      # 2.23 (n° 259) : cadrans, étiquettes et pastilles : presque opaques là où ils sont dessinés
        self._seuil = np.where(np.arange(256) >= SEUIL_CLIC, np.arange(256), 0).astype(np.uint8)
        self._table_verre = (None, None)

    def _preparer(self, taille):
        self.liberer()
        largeur, hauteur = taille
        ecran = user32.GetDC(None)
        self.dc = gdi32.CreateCompatibleDC(ecran)
        user32.ReleaseDC(None, ecran)
        info = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), largeur, -hauteur, 1, 32, 0, 0, 0, 0, 0, 0)
        self.bmp = gdi32.CreateDIBSection(self.dc, ctypes.byref(info), 0, ctypes.byref(self.bits), None, 0)
        if not self.bmp:
            raise OSError("CreateDIBSection")
        self.ancien = gdi32.SelectObject(self.dc, self.bmp)
        self.taille = taille
        self.noir = pygame.Surface(taille)
        self.tampon = pygame.Surface(taille)
        self.final = pygame.Surface(taille, pygame.SRCALPHA, 32)
        self.cle_px = pygame.Surface((1, 1)).map_rgb(self.cle)
        # copie directe de la mémoire si l'image est déjà rangée comme Windows l'attend (bleu, vert, rouge, opacité)
        self.direct = (self.final.get_masks() == (0xFF0000, 0xFF00, 0xFF, 0xFF000000)
                       and self.final.get_pitch() == largeur * 4 and hasattr(self.final, "_pixels_address"))

    def liberer(self):
        if self.dc:
            if self.ancien:
                gdi32.SelectObject(self.dc, self.ancien)
            if self.bmp:
                gdi32.DeleteObject(self.bmp)
            gdi32.DeleteDC(self.dc)
        self.dc = self.bmp = self.ancien = None
        self.taille = None

    def afficher(self, surf, lumiere=None, verre=None, couleur_verre=(6, 14, 24), verre_opaque=None, holo=None):
        """surf : le dessin habituel (la couleur clé = transparent). lumiere : surface noire où la lumière est
        ajoutée (translucide). verre : surface dont le rouge donne l'opacité du verre (0 à 255).
        Renvoie False si Windows refuse (on revient alors à l'ancienne méthode)."""
        try:
            taille = surf.get_size()
            if taille != self.taille:
                self._preparer(taille)
            largeur, hauteur = taille
            # la lumière (translucide) et le halo doux, sur fond noir
            sortie = self.noir
            sortie.fill((0, 0, 0))
            if lumiere is not None:
                sortie.blit(lumiere, (0, 0))
            surf.set_colorkey(self.cle)
            if self.halo > 0:                               # halo : le tout réduit puis agrandi (flou), ajouté
                # il bouge lentement (c'est un flou) : recalculé une image sur deux, la même sinon
                self.compte = getattr(self, "compte", 0) + 1
                halo = getattr(self, "halo_surface", None)
                if halo is None or halo.get_size() != taille or self.compte % 2:
                    self.tampon.fill((0, 0, 0))
                    self.tampon.blit(sortie, (0, 0))
                    self.tampon.blit(surf, (0, 0))
                    petit = pygame.transform.smoothscale(self.tampon, (max(1, largeur // 8), max(1, hauteur // 8)))
                    f = int(255 * self.halo)
                    petit.fill((f, f, f), special_flags=pygame.BLEND_MULT)
                    halo = self.halo_surface = pygame.transform.smoothscale(petit, taille)
                    # pas de halo à l'intérieur des fenêtres de texte : les lettres restent nettes (le bord garde sa lueur)
                    for x0, y0, x1, y1 in (self.zones_lisibles or ()):
                        marge = 8
                        if x1 - x0 > 2 * marge and y1 - y0 > 2 * marge:
                            halo.fill((0, 0, 0), (x0 + marge, y0 + marge, x1 - x0 - 2 * marge, y1 - y0 - 2 * marge))
                sortie.blit(halo, (0, 0), special_flags=pygame.BLEND_ADD)
            if verre is not None:                           # la teinte du verre, déjà « prémultipliée »
                self.tampon.blit(verre, (0, 0))
                self.tampon.fill((max(1, couleur_verre[0]), max(1, couleur_verre[1]), max(1, couleur_verre[2])),
                                 special_flags=pygame.BLEND_MULT)
                sortie.blit(self.tampon, (0, 0), special_flags=pygame.BLEND_ADD)
            # opacité de la lumière = sa luminosité (avant de poser le dessin net par-dessus)
            px = pygame.surfarray.pixels3d(sortie)
            alpha = np.maximum(np.maximum(px[:, :, 0], px[:, :, 1]), px[:, :, 2])
            del px
            if verre is not None:
                v = pygame.surfarray.pixels_red(verre)
                np.maximum(alpha, v, out=alpha)
                del v
            alpha[alpha < SEUIL_CLIC] = 0                   # trop faible : le clic passe au travers
            # le dessin habituel, net et opaque, par-dessus (la couleur clé reste transparente)
            sortie.blit(surf, (0, 0))
            surf.set_colorkey(None)
            brut = pygame.surfarray.pixels2d(surf)
            opaque = brut != surf.map_rgb(self.cle)
            del brut
            if verre_opaque is None:
                np.maximum(alpha, opaque.view(np.uint8) * np.uint8(255), out=alpha)
            else:
                # hologramme : le dessin sombre (disque du réacteur, fond des panneaux) devient du verre teinté ;
                # plus un point est lumineux, plus il est opaque (filaments et textes restent nets)
                px = pygame.surfarray.pixels3d(surf)
                m = np.maximum(np.maximum(px[:, :, 0], px[:, :, 1]), px[:, :, 2])
                del px
                np.minimum(m, (255 - verre_opaque) // 2, out=m)        # (pas de dépassement : m * 2 + base <= 255)
                m *= 2
                m += np.uint8(verre_opaque)
                np.copyto(alpha, m, where=opaque)
                for x0, y0, x1, y1 in (self.zones_lisibles or ()):   # fenêtres : au moins 80 % opaques (lisibles)
                    x0, y0 = max(0, x0), max(0, y0)
                    bloc = alpha[x0:x1, y0:y1]
                    np.maximum(bloc, opaque[x0:x1, y0:y1].view(np.uint8) * np.uint8(205), out=bloc)
                for x0, y0, x1, y1 in (self.fonds_lisibles or ()):
                    x0, y0 = max(0, x0), max(0, y0)
                    bloc = alpha[x0:x1, y0:y1]
                    np.maximum(bloc, opaque[x0:x1, y0:y1].view(np.uint8) * np.uint8(230), out=bloc)
            if holo is not None:
                decalage, pas, scintille = holo
                if self.lignes is None or self.lignes.get_size() != (largeur, hauteur + pas):
                    self.lignes = pygame.Surface((largeur, hauteur + pas))
                    self.lignes.fill((255, 255, 255))
                    for y in range(0, hauteur + pas, pas):
                        pygame.draw.line(self.lignes, (190, 190, 190), (0, y), (largeur, y))
                d = int(decalage) % pas
                sortie.blit(self.lignes, (0, d - pas), special_flags=pygame.BLEND_MULT)
                bandes = alpha[:, d::pas]                   # les mêmes lignes, un peu plus transparentes
                np.subtract(bandes, bandes >> 2, out=bandes)
                if scintille < 0.995:                       # scintillement : toute l'image pâlit un instant
                    k = int(255 * scintille)
                    sortie.fill((k, k, k), special_flags=pygame.BLEND_MULT)
                    alpha = (alpha.astype(np.uint16) * k >> 8).astype(np.uint8)
            self.final.blit(sortie, (0, 0))
            pa = pygame.surfarray.pixels_alpha(self.final)
            pa[:] = alpha
            del pa
            if self.direct:
                ctypes.memmove(self.bits, self.final._pixels_address, largeur * hauteur * 4)
            else:
                donnees = pygame.image.tobytes(self.final, "BGRA", premultiplied=False)
                ctypes.memmove(self.bits, donnees, len(donnees))
            self.derniere_surface = self.final
            taille_c = w.SIZE(largeur, hauteur)
            origine = w.POINT(0, 0)
            melange = _BLEND(0, 0, 255, 1)                    # AC_SRC_OVER, transparence par pixel
            ok = user32.UpdateLayeredWindow(self.hwnd, None, None, ctypes.byref(taille_c), self.dc,
                                            ctypes.byref(origine), 0, ctypes.byref(melange), 2)
            if not ok:
                raise OSError("UpdateLayeredWindow")
            return True
        except Exception as erreur:
            print("Transparence douce indisponible, retour à l'ancienne :", erreur)
            self.actif = False
            self.liberer()
            return False
