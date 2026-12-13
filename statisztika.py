import os
import re
import wx
from theme_manager import apply_theme_from_settings
from export_manager import export_statisztika_pdf
from config_manager import load_settings, save_settings
from help import sugo_megnyitasa
from gui_utils import bind_selection_arrow_behavior
from utils import (
    ertek_feldolgoz,
    egyedi_kitoltetlen_statisztika,
    kereszttabla_rendezesi_kulcs,
    kereszttabla_statisztika,
    konyv_mezo_rendezesi_kulcs,
    statisztikai_szures,
)

class StatisztikaDialog(wx.Dialog):
    """Állomány statisztikai összesítő dialógus, feltételek szerinti darabszám-számítással."""

    def __init__(self, parent, db, meglevo_rendezes="cim"):
        super().__init__(
            parent,
            title="Állománystatisztika",
            size=(700, 650),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self.db = db
        self.meglevo_rendezes = meglevo_rendezes
        self.statisztikai_mezok = [
            ("szerzo", "Összeállító"),
            ("kiado", "Kiadó"),
            ("hely", "Kiadás helye"),
            ("ev", "Kiadás éve"),
            ("evszazad", "Kiadási évszázad"),
            ("evtized", "Kiadási évtized"),
            ("kotes", "Kötés típusa"),
            ("bekerult", "Bekerülés éve"),
            ("forras", "Példány forrása"),
            ("status", "Példány státusza"),
        ]

        # A "Találatok rendezése" választó tartalma a jelentés típusától függ:
        # konkrét értéknél a kötetlista rendezése, összes érték szerinti
        # megoszlásnál a megoszlás sorrendje választható.
        self.lista_rendezesi_opciok = [
            ("szempont", "Szűrési szempont szerint"),
            ("cim", "Cím szerint"),
            ("aktualis", "Aktuális rendezés szerint"),
        ]
        self.megoszlas_rendezesi_opciok = [
            ("szempont", "Szűrési szempont szerint"),
            ("db_novekvo", "Darabszám szerint növekvő"),
            ("db_csokkeno", "Darabszám szerint csökkenő"),
        ]
        self.aktualis_rendezesi_opciok = self.lista_rendezesi_opciok
        self._aktualis_rendezesi_mod = None

        self.init_ui()
        self.CentreOnParent()

    def init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        # Cím felirat
        cim_label = wx.StaticText(self, label="Válassza ki a statisztika feltételét:")
        font = cim_label.GetFont()
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        cim_label.SetFont(font)
        main_sizer.Add(cim_label, 0, wx.ALL, 15)

        # Mező választó sizer
        grid_sizer = wx.FlexGridSizer(rows=6, cols=2, hgap=10, vgap=12)
        grid_sizer.AddGrowableCol(1, 1)

        lbl_mezo = wx.StaticText(self, label="Első szűrési szempont:")
        self.choice_mezo = wx.Choice(self, choices=[nev for _, nev in self.statisztikai_mezok])
        self.choice_mezo.SetSelection(0)
        self.choice_mezo.Bind(wx.EVT_CHOICE, self.on_mezo_changed)

        grid_sizer.Add(lbl_mezo, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 15)
        grid_sizer.Add(self.choice_mezo, 1, wx.EXPAND | wx.RIGHT, 15)

        lbl_ertek = wx.StaticText(self, label="Első feltétel értéke:")
        self.combo_ertek = wx.ComboBox(self, style=wx.CB_DROPDOWN)
        self.frissit_ertekek_listaja()

        grid_sizer.Add(lbl_ertek, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 15)
        grid_sizer.Add(self.combo_ertek, 1, wx.EXPAND | wx.RIGHT, 15)

        # 3. Két szempont összevetése (Checkbox)
        self.chk_masodik_mezo = wx.CheckBox(self, label="Második szempont hozzáadása (Összevetés)")
        self.chk_masodik_mezo.SetToolTip("Pipálja be, ha két tulajdonság kapcsolatát szeretné vizsgálni egy táblázatban vagy célzott szűrésben.")
        self.chk_masodik_mezo.Bind(wx.EVT_CHECKBOX, self.on_masodik_mezo_toggle)

        grid_sizer.Add(wx.StaticText(self, label=""), 0) # Üres cella az igazításhoz
        grid_sizer.Add(self.chk_masodik_mezo, 0, wx.EXPAND | wx.RIGHT, 15)

        # 4. Második szempont mezője (alapértelmezetten rejtve/letiltva)
        self.lbl_mezo2 = wx.StaticText(self, label="Második szempont:")
        self.lbl_mezo2.Disable()
        self.choice_mezo2 = wx.Choice(self, choices=[nev for _, nev in self.statisztikai_mezok])
        self.choice_mezo2.SetSelection(1 if len(self.statisztikai_mezok) > 1 else 0)
        self.choice_mezo2.Disable()
        self.choice_mezo2.Bind(wx.EVT_CHOICE, self.on_mezo2_changed)

        grid_sizer.Add(self.lbl_mezo2, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 15)
        grid_sizer.Add(self.choice_mezo2, 1, wx.EXPAND | wx.RIGHT, 15)

        # 5. Második szempont feltétel értéke (alapértelmezetten letiltva)
        self.lbl_ertek2 = wx.StaticText(self, label="Második feltétel értéke:")
        self.lbl_ertek2.Disable()
        self.combo_ertek2 = wx.ComboBox(self, style=wx.CB_DROPDOWN)
        self.combo_ertek2.SetToolTip("Válasszon konkrét értéket a célzott szűréshez, vagy hagyja az összes érték szerinti megoszláson.")
        self.combo_ertek2.Disable()
        self.frissit_ertekek_listaja2()

        for combo in (self.combo_ertek, self.combo_ertek2):
            combo.Bind(wx.EVT_COMBOBOX, self.on_ertek_valtozott)
            combo.Bind(wx.EVT_TEXT, self.on_ertek_valtozott)

        grid_sizer.Add(self.lbl_ertek2, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 15)
        grid_sizer.Add(self.combo_ertek2, 1, wx.EXPAND | wx.RIGHT, 15)

        lbl_rendezes = wx.StaticText(self, label="Találatok rendezése:")
        self.choice_rendezes = wx.Choice(self, choices=[nev for _, nev in self.lista_rendezesi_opciok])
        self.choice_rendezes.SetSelection(0)

        grid_sizer.Add(lbl_rendezes, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 15)
        grid_sizer.Add(self.choice_rendezes, 1, wx.EXPAND | wx.RIGHT, 15)

        main_sizer.Add(grid_sizer, 0, wx.EXPAND | wx.BOTTOM, 15)

        # Számolás gomb
        btn_szamol = wx.Button(self, label="Statisztika lekérdezése")
        btn_szamol.Bind(wx.EVT_BUTTON, self.on_szamol)
        main_sizer.Add(btn_szamol, 0, wx.ALIGN_CENTER | wx.BOTTOM, 15)

        # Eredmény megjelenítő doboz (NVDA barát olvasómező)
        self.eredmeny_ctrl = wx.TextCtrl(
            self,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.BORDER_SUNKEN
        )
        self.eredmeny_ctrl.SetMargins(15, 10)
        bind_selection_arrow_behavior(self.eredmeny_ctrl)
        self.eredmeny_ctrl.SetValue("Kérjük, válasszon szempontot és értéket, majd kattintson a 'Statisztika lekérdezése' gombra.")
        main_sizer.Add(self.eredmeny_ctrl, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        # Alsó gombok (Bezárás, Szűrés)
        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        
        btn_szures = wx.Button(self, wx.ID_OK, "Bezárás és lista szűrése")
        btn_szures.SetToolTip("Bezárja a statisztika ablakot, és a főlistát leszűri az aktuálisan kiválasztott statisztikai feltétel találataira.")
        btn_szures.Bind(wx.EVT_BUTTON, self.on_bezaras_es_szures)
        btn_sizer.Add(btn_szures, 0, wx.RIGHT, 10)

        btn_pdf = wx.Button(self, label="Jelentés exportálása")
        btn_pdf.SetToolTip("A generált statisztikai jelentés mentése PDF fájlba.")
        btn_pdf.Bind(wx.EVT_BUTTON, self.on_pdf_export)
        btn_sizer.Add(btn_pdf, 0, wx.RIGHT, 10)

        self.btn_sugo = wx.Button(self, label="Súgó")
        self.btn_sugo.Bind(wx.EVT_BUTTON, self.on_open_help)
        btn_sizer.Add(self.btn_sugo, 0, wx.RIGHT, 10)

        self.Bind(wx.EVT_MENU, self.on_open_help, id=self.btn_sugo.GetId())
        self.SetAcceleratorTable(wx.AcceleratorTable([
            (wx.ACCEL_NORMAL, wx.WXK_F1, self.btn_sugo.GetId()),
        ]))

        btn_bezaras = wx.Button(self, wx.ID_CANCEL, "Bezárás")
        btn_sizer.Add(btn_bezaras, 0)
        
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 15)

        self.SetSizer(main_sizer)

        self.frissit_rendezesi_opciok()

        # Téma alkalmazása
        apply_theme_from_settings(self)

    OSSZES_ERTEK = "(Összes érték szerinti megoszlás)"

    def on_ertek_valtozott(self, event):
        self.frissit_rendezesi_opciok()
        event.Skip()

    def _rendezes_mod(self):
        """A jelentés típusa: 'megoszlas' | 'lista' | 'kereszttabla' | 'nincs'."""
        ertek1 = self.combo_ertek.GetValue().strip()
        osszes1 = not ertek1 or ertek1 == self.OSSZES_ERTEK

        if not self.chk_masodik_mezo.IsChecked():
            if osszes1:
                return "megoszlas"
            if ertek1 == "Nincs kitöltve":
                return "nincs"
            return "lista"

        ertek2 = self.combo_ertek2.GetValue().strip()
        osszes2 = not ertek2 or ertek2 == self.OSSZES_ERTEK
        if not osszes1 and not osszes2:
            return "lista"
        return "kereszttabla"

    def frissit_rendezesi_opciok(self):
        """A rendezés választó tartalmát és engedélyezettségét a jelentés típusához igazítja."""
        if not hasattr(self, "choice_rendezes"):
            return
        mod = self._rendezes_mod()
        if mod == self._aktualis_rendezesi_mod:
            return  # nincs teendő (gépelés közben se ugráljon a kijelölés)

        regi_id = self.get_kivalasztott_rendezesi_azonosito()

        opciok = self.megoszlas_rendezesi_opciok if mod == "megoszlas" else self.lista_rendezesi_opciok
        if opciok is not self.aktualis_rendezesi_opciok:
            self.aktualis_rendezesi_opciok = opciok
            self.choice_rendezes.Set([nev for _, nev in opciok])
            azonositok = [az for az, _ in opciok]
            self.choice_rendezes.SetSelection(azonositok.index(regi_id) if regi_id in azonositok else 0)

        aktiv = mod in ("megoszlas", "lista")
        self.choice_rendezes.Enable(aktiv)
        if aktiv:
            self.choice_rendezes.UnsetToolTip()
        else:
            self.choice_rendezes.SetToolTip(
                "Ennél a jelentéstípusnál a sorrend rögzített, a rendezés nem választható."
            )
        self._aktualis_rendezesi_mod = mod

    def get_kivalasztott_rendezesi_azonosito(self):
        """A rendezés választó aktuális elemének azonosítója."""
        sel = self.choice_rendezes.GetSelection()
        if sel != wx.NOT_FOUND and sel < len(self.aktualis_rendezesi_opciok):
            return self.aktualis_rendezesi_opciok[sel][0]
        return "szempont"

    def get_aktualis_kulcs(self):
        sel = self.choice_mezo.GetSelection()
        if sel != wx.NOT_FOUND and sel < len(self.statisztikai_mezok):
            return self.statisztikai_mezok[sel][0]
        return "kotes"

    def on_mezo_changed(self, event):
        self.frissit_ertekek_listaja()

    def on_mezo2_changed(self, event):
        self.frissit_ertekek_listaja2()

    def get_masodik_kulcs(self):
        if not hasattr(self, 'choice_mezo2'):
            return None
        sel = self.choice_mezo2.GetSelection()
        if sel != wx.NOT_FOUND and sel < len(self.statisztikai_mezok):
            return self.statisztikai_mezok[sel][0]
        return None

    def get_szuresi_parameterek(self):
        """Visszaadja a szűréshez használandó paramétereket: (kulcs1, ertek1, kulcs2, ertek2).
        
        Ha a 2. szempont nincs bekapcsolva vagy '(Összes érték szerinti megoszlás)' van kiválasztva,
        akkor kulcs2 és ertek2 None.
        Ha az 1. szempontnál '(Összes érték...)' van, de a 2. szempontnál konkrét érték van,
        akkor a 2. szempont lép elő elsődleges szűrési feltétellé.
        """
        kulcs1 = self.get_aktualis_kulcs()
        ertek1 = self.combo_ertek.GetValue().strip()
        is_osszes_1 = not ertek1 or ertek1 == "(Összes érték szerinti megoszlás)"

        if not self.chk_masodik_mezo.IsChecked():
            return kulcs1, ertek1, None, None

        kulcs2 = self.get_masodik_kulcs()
        ertek2 = self.combo_ertek2.GetValue().strip()
        is_osszes_2 = not ertek2 or ertek2 == "(Összes érték szerinti megoszlás)"

        if not is_osszes_1 and not is_osszes_2:
            return kulcs1, ertek1, kulcs2, ertek2
        elif not is_osszes_1 and is_osszes_2:
            return kulcs1, ertek1, None, None
        elif is_osszes_1 and not is_osszes_2:
            return kulcs2, ertek2, None, None
        else:
            return kulcs1, ertek1, None, None

    def _szerez_rendezett_ertekek(self, kulcs):
        ertek_map = {}
        forras_kulcs = "ev" if kulcs in ["evszazad", "evtized"] else kulcs

        for konyv in getattr(self.db, "konyvek", []):
            raw_val = konyv.get(forras_kulcs, "")
            val = self.ertek_feldolgoz(kulcs, raw_val)
            if val:
                low = val.lower()
                if low not in ertek_map:
                    ertek_map[low] = val

        if kulcs == "evszazad":
            romai_sorrend = ["XV.", "XVI.", "XVII.", "XVIII.", "XIX.", "XX.", "XXI."]
            def evszazad_kulcs(s):
                for idx, r in enumerate(romai_sorrend):
                    if r in s:
                        return idx
                return 999
            return sorted(ertek_map.values(), key=evszazad_kulcs)
        elif kulcs == "evtized":
            def evtized_kulcs(s):
                match = re.search(r'\d+', s)
                return int(match.group(0)) if match else 0
            return sorted(ertek_map.values(), key=evtized_kulcs)
        else:
            return sorted(ertek_map.values(), key=lambda s: s.lower())

    def frissit_ertekek_listaja(self):
        kulcs = self.get_aktualis_kulcs()
        rendezett_ertekek = self._szerez_rendezett_ertekek(kulcs)
        self.combo_ertek.Clear()
        osszes_opciok = ["(Összes érték szerinti megoszlás)", "Nincs kitöltve"] + rendezett_ertekek
        self.combo_ertek.Set(osszes_opciok)
        self.combo_ertek.SetSelection(0)
        self.frissit_rendezesi_opciok()

    def frissit_ertekek_listaja2(self):
        kulcs = self.get_masodik_kulcs()
        if not kulcs:
            return
        rendezett_ertekek = self._szerez_rendezett_ertekek(kulcs)
        self.combo_ertek2.Clear()
        osszes_opciok = ["(Összes érték szerinti megoszlás)", "Nincs kitöltve"] + rendezett_ertekek
        self.combo_ertek2.Set(osszes_opciok)
        self.combo_ertek2.SetSelection(0)
        self.frissit_rendezesi_opciok()

    def on_masodik_mezo_toggle(self, event):
        aktiv = self.chk_masodik_mezo.IsChecked()
        self.lbl_mezo2.Enable(aktiv)
        self.choice_mezo2.Enable(aktiv)
        self.lbl_ertek2.Enable(aktiv)
        self.combo_ertek2.Enable(aktiv)
        if aktiv:
            self.frissit_ertekek_listaja2()
        self.frissit_rendezesi_opciok()

    def on_szamol(self, event):
        self.frissit_rendezesi_opciok()
        # Két szempont összevetése
        if self.chk_masodik_mezo.IsChecked():
            kulcs1 = self.get_aktualis_kulcs()
            kulcs2 = self.get_masodik_kulcs()
            if not kulcs2:
                return

            if kulcs1 == kulcs2:
                wx.MessageBox("Kérjük, válasszon két különböző szempontot az összevetéshez!", "Figyelmeztetés", wx.OK | wx.ICON_WARNING, self)
                return

            keresett_szurest_ertek1 = self.combo_ertek.GetValue().strip()
            keresett_szurest_ertek2 = self.combo_ertek2.GetValue().strip()

            is_osszes_1 = not keresett_szurest_ertek1 or keresett_szurest_ertek1 == "(Összes érték szerinti megoszlás)"
            is_osszes_2 = not keresett_szurest_ertek2 or keresett_szurest_ertek2 == "(Összes érték szerinti megoszlás)"

            # Ha mindkét szempontnál konkrét érték van megadva: célzott összevetés és kötetek listázása!
            if not is_osszes_1 and not is_osszes_2:
                osszes_konyv = getattr(self.db, "konyvek", [])
                osszes_szam = len(osszes_konyv)
                megjelenitett_nev1 = dict(self.statisztikai_mezok).get(kulcs1, kulcs1)
                megjelenitett_nev2 = dict(self.statisztikai_mezok).get(kulcs2, kulcs2)

                talalatok_1, _, _ = statisztikai_szures(osszes_konyv, kulcs1, keresett_szurest_ertek1)
                talalatok_mindketto, _, _ = statisztikai_szures(
                    osszes_konyv, kulcs1, keresett_szurest_ertek1, kulcs2, keresett_szurest_ertek2
                )

                szam_1 = len(talalatok_1)
                szam_mindketto = len(talalatok_mindketto)

                szazalek_1 = (szam_mindketto / szam_1 * 100) if szam_1 > 0 else 0
                szazalek_osszes = (szam_mindketto / osszes_szam * 100) if osszes_szam > 0 else 0

                szoveg = "ÁLLOMÁNYSTATISZTIKAI JELENTÉS – CÉLZOTT ÖSSZEVETÉS\n"
                szoveg += "─" * 44 + "\n"
                szoveg += f"Elsődleges szempont: {megjelenitett_nev1}\n"
                szoveg += f"Keresett érték: '{keresett_szurest_ertek1}'\n"
                szoveg += f"Másodlagos szempont: {megjelenitett_nev2}\n"
                szoveg += f"Keresett érték: '{keresett_szurest_ertek2}'\n\n"
                szoveg += f"Találatok száma: {szam_mindketto}\n"
                szoveg += f"Arány a(z) '{keresett_szurest_ertek1}' kötetek között: {szazalek_1:.1f}% (Összesen: {szam_1} db)\n"
                szoveg += f"Arány az állományban: {szazalek_osszes:.1f}% (Összes: {osszes_szam} db)\n\n"

                if szam_mindketto > 0:
                    rend_kulcs = self.get_kivalasztott_rendezesi_kulcs()

                    def riport_rendezes(konyv):
                        return konyv_mezo_rendezesi_kulcs(rend_kulcs, konyv.get(rend_kulcs, ""))

                    talalatok_mindketto.sort(key=riport_rendezes)

                    szoveg += "A talált kötetek listája:\n"
                    for i, k in enumerate(talalatok_mindketto, 1):
                        cim = k.get("cim", "Nincs cím")
                        szerzo = k.get("szerzo", "")
                        if szerzo:
                            szoveg += f"  {i}. {szerzo}: {cim}\n"
                        else:
                            szoveg += f"  {i}. {cim}\n"
                else:
                    szoveg += "Nincs a keresési feltételeknek megfelelő találat.\n"

                self.eredmeny_ctrl.SetValue(szoveg)
                self.eredmeny_ctrl.SetFocus()
                return

            # Ha legalább az egyik "(Összes érték szerinti megoszlás)", kereszttáblás jelentés
            szoveg = self.general_kereszttabla(kulcs1, kulcs2, keresett_szurest_ertek1, keresett_szurest_ertek2)
            self.eredmeny_ctrl.SetValue(szoveg)
            self.eredmeny_ctrl.SetFocus()
            return

        # Egyetlen szempont szerinti elemzések
        kulcs = self.get_aktualis_kulcs()
        megjelenitett_nev = dict(self.statisztikai_mezok).get(kulcs, kulcs)
        keresett_ertek = self.combo_ertek.GetValue().strip()

        if not keresett_ertek:
            wx.MessageBox("Kérjük, adjon meg vagy válasszon ki egy feltétel értéket!", "Figyelmeztetés", wx.OK | wx.ICON_WARNING, self)
            return

        osszes_konyv = getattr(self.db, "konyvek", [])
        osszes_szam = len(osszes_konyv)

        if keresett_ertek == "Nincs kitöltve":
            szoveg = self.general_egyedi_kitoltetlen_statisztika(kulcs, megjelenitett_nev)
        elif keresett_ertek == "(Összes érték szerinti megoszlás)":
            szoveg = "ÁLLOMÁNYSTATISZTIKAI JELENTÉS – TELJES MEGOSZLÁS\n"
            szoveg += "─" * 44 + "\n"
            szoveg += f"Szűrési szempont: {megjelenitett_nev}\n"
            szoveg += f"Állomány összesen: {osszes_szam} db\n\n"

            megoszlas = {}
            megoszlas_nev = {}
            ures_db = 0
            forras_kulcs = "ev" if kulcs in ["evszazad", "evtized"] else kulcs
            for konyv in osszes_konyv:
                val = self.ertek_feldolgoz(kulcs, konyv.get(forras_kulcs, ""))
                if val:
                    low = val.lower()
                    if low not in megoszlas_nev:
                        megoszlas_nev[low] = val
                    megoszlas[low] = megoszlas.get(low, 0) + 1
                else:
                    ures_db += 1

            def szempont_sorrend(item):
                """Az érték természetes sorrendje (időrend, számsorrend, ábécé)."""
                nev = megoszlas_nev[item[0]]
                if kulcs == "evszazad":
                    # Római számmal kezdődő évszázad-felirat kronologikus sorrendje
                    romai_ertekek = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
                    m = re.match(r"\s*([IVXLC]+)", nev.upper())
                    if not m:
                        return 9999
                    ossz, elozo = 0, 0
                    for ch in reversed(m.group(1)):
                        ertek = romai_ertekek[ch]
                        ossz += ertek if ertek >= elozo else -ertek
                        elozo = max(elozo, ertek)
                    return ossz
                if kulcs == "evtized":
                    m = re.search(r"\d+", nev)
                    return int(m.group(0)) if m else 0
                return kereszttabla_rendezesi_kulcs(kulcs, nev)

            rend = self.get_kivalasztott_rendezesi_azonosito()
            if rend == "db_csokkeno":
                rendezett_megoszlas = sorted(
                    megoszlas.items(), key=lambda it: (-it[1], szempont_sorrend(it))
                )
            elif rend == "db_novekvo":
                rendezett_megoszlas = sorted(
                    megoszlas.items(), key=lambda it: (it[1], szempont_sorrend(it))
                )
            else:
                rendezett_megoszlas = sorted(megoszlas.items(), key=szempont_sorrend)

            for low_val, count in rendezett_megoszlas:
                szazalek = (count / osszes_szam * 100) if osszes_szam > 0 else 0
                szoveg += f"{megoszlas_nev[low_val]}: {count} db ({szazalek:.1f}%)\n"
            
            if ures_db > 0:
                szazalek = (ures_db / osszes_szam * 100) if osszes_szam > 0 else 0
                szoveg += f"\nNincs kitöltve: {ures_db} db ({szazalek:.1f}%)\n"
        else:
            # A tényleges szűrést a data_manager.OnStatisztika (főablak) által
            # is használt közös utils.statisztikai_szures predikátum végzi -
            # korábban ez a loop itt, egymástól függetlenül, szó szerint
            # megegyező formában volt megírva.
            talalatok, _, _ = statisztikai_szures(osszes_konyv, kulcs, keresett_ertek)

            talalat_szam = len(talalatok)

            szazalek = (talalat_szam / osszes_szam * 100) if osszes_szam > 0 else 0

            szoveg = "ÁLLOMÁNYSTATISZTIKAI JELENTÉS\n"
            szoveg += "─" * 44 + "\n"
            szoveg += f"Szűrési szempont: {megjelenitett_nev}\n"
            szoveg += f"Keresett érték: '{keresett_ertek}'\n\n"
            szoveg += f"Találatok száma: {talalat_szam}\n"
            szoveg += f"Arány az állományban: {szazalek:.1f}% (Összes: {osszes_szam} db)\n\n"

            if talalat_szam > 0:
                rend_kulcs = self.get_kivalasztott_rendezesi_kulcs()

                def riport_rendezes(konyv):
                    """A jelentésben megjelenő lista rendezési kulcsa.

                    A rend_kulcs mezőtípusának megfelelő rendezést alkalmazza
                    (szám az évnél/oldalszámnál, méret a méreteknél, dátum a
                    bekerülésnél, magyar ábécé egyébként) - ugyanazt a közös
                    utils.konyv_mezo_rendezesi_kulcs függvényt hívja, amit a
                    főablak könyvlistája (konyv_lista.py) is használ, hogy ez
                    a logika ne legyen két helyen, egymástól függetlenül
                    karbantartva. Korábban ez a függvény itt helyben, szó
                    szerint megegyező formában volt megírva, és mindig
                    egyszerű kisbetűs szövegként hasonlította össze az
                    értékeket, ezért pl. a "Bekerülés éve" szerinti rendezés
                    valójában a hónapnevek betűrendje szerint történt
                    (augusztus, december, február, január, ...), nem
                    időrendben.
                    """
                    return konyv_mezo_rendezesi_kulcs(rend_kulcs, konyv.get(rend_kulcs, ""))

                talalatok.sort(key=riport_rendezes)

                szoveg += f"A talált kötetek listája:\n"
                for i, k in enumerate(talalatok, 1):
                    cim = k.get("cim", "Nincs cím")
                    szerzo = k.get("szerzo", "")
                    if szerzo:
                        szoveg += f"  {i}. {szerzo}: {cim}\n"
                    else:
                        szoveg += f"  {i}. {cim}\n"

        self.eredmeny_ctrl.SetValue(szoveg)
        self.eredmeny_ctrl.SetFocus()

    def on_bezaras_es_szures(self, event):
        sel = self.choice_mezo.GetSelection()
        keresett_ertek = self.combo_ertek.GetValue().strip()
        is_osszes_1 = (sel == wx.NOT_FOUND or not keresett_ertek or keresett_ertek == "(Összes érték szerinti megoszlás)")

        if self.chk_masodik_mezo.IsChecked():
            sel2 = self.choice_mezo2.GetSelection()
            keresett_ertek2 = self.combo_ertek2.GetValue().strip()
            is_osszes_2 = (sel2 == wx.NOT_FOUND or not keresett_ertek2 or keresett_ertek2 == "(Összes érték szerinti megoszlás)")

            if is_osszes_1 and is_osszes_2:
                wx.MessageBox("Kérjük, válasszon ki legalább egy konkrét statisztikai értéket a szűréshez!", "Figyelmeztetés", wx.OK | wx.ICON_WARNING, self)
                return
        else:
            if is_osszes_1:
                wx.MessageBox("Kérjük, válasszon ki egy konkrét statisztikai értéket a szűréshez!", "Figyelmeztetés", wx.OK | wx.ICON_WARNING, self)
                return

        self.EndModal(wx.ID_OK)

    def on_pdf_export(self, event):
        szoveg = self.eredmeny_ctrl.GetValue().strip()
        if not szoveg or szoveg.startswith("Kérjük, válasszon"):
            wx.MessageBox("Nincs exportálható statisztikai eredmény!", "Figyelmeztetés", wx.OK | wx.ICON_WARNING, self)
            return

        config = load_settings()
        default_dir = config.get("last_stat_pdf_dir") or config.get("last_pdf_dir", "")

        kulcs = self.get_aktualis_kulcs()
        megjelenitett_nev = dict(self.statisztikai_mezok).get(kulcs, kulcs)
        keresett_ertek = self.combo_ertek.GetValue().strip()

        if self.chk_masodik_mezo.IsChecked():
            kulcs2 = self.get_masodik_kulcs()
            megjelenitett_nev2 = dict(self.statisztikai_mezok).get(kulcs2, kulcs2) if kulcs2 else ""
            keresett_ertek2 = self.combo_ertek2.GetValue().strip()

            tag1 = keresett_ertek if (keresett_ertek and keresett_ertek != "(Összes érték szerinti megoszlás)") else "teljes"
            tag2 = keresett_ertek2 if (keresett_ertek2 and keresett_ertek2 != "(Összes érték szerinti megoszlás)") else "teljes"
            alap_fajlnev = f"statisztika_{megjelenitett_nev}_{tag1}_{megjelenitett_nev2}_{tag2}"
        else:
            alap_fajlnev = f"statisztika_{megjelenitett_nev}_{keresett_ertek}" if keresett_ertek and keresett_ertek != "(Összes érték szerinti megoszlás)" else f"statisztika_{megjelenitett_nev}_teljes"

        biztonsagos_fajlnev = "".join([c for c in alap_fajlnev.lower().replace(" ", "_") if c.isalnum() or c in ('_', '-')]).strip('_') + ".pdf"

        ment_dlg = wx.FileDialog(
            self, 
            "Statisztika mentése PDF-ként", 
            defaultDir=default_dir,
            defaultFile=biztonsagos_fajlnev, 
            wildcard="PDF fájl (*.pdf)|*.pdf", 
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if ment_dlg.ShowModal() == wx.ID_OK:
            fajlnev = ment_dlg.GetPath()
            try:
                export_statisztika_pdf(szoveg, fajlnev)
                config["last_stat_pdf_dir"] = os.path.dirname(fajlnev)
                save_settings(config)
                wx.MessageBox("A statisztikai jelentés sikeresen elmentve!", "Sikeres export", wx.OK | wx.ICON_INFORMATION, self)
            except Exception as e:
                wx.MessageBox(f"Hiba történt a PDF mentése során:\n{e}", "Hiba", wx.OK | wx.ICON_ERROR, self)
        ment_dlg.Destroy()

    def ertek_feldolgoz(self, kulcs, ertek_str):
        """Vékony hívó réteg az utils.ertek_feldolgoz köré - a tényleges
        számítás (évszázad/évtized-feliratozás, bekerülési év kiszűrése)
        GUI-független, ezért az utils.py-ban él."""
        return ertek_feldolgoz(kulcs, ertek_str)

    def get_kivalasztott_rendezesi_kulcs(self):
        """Visszaadja a kötetlista rendezési mezőkulcsát a kiválasztott opció szerint."""
        valasztott = self.get_kivalasztott_rendezesi_azonosito()
        if valasztott == "aktualis":
            return self.meglevo_rendezes
        if valasztott == "szempont":
            szempont = self.get_aktualis_kulcs()
            # Ha a szűrési szempont évtized vagy évszázad, a kiadási év ("ev") szerint rendez
            if szempont in ("evszazad", "evtized"):
                return "ev"
            return szempont
        if valasztott == "cim":
            return "cim"
        return "cim"

    def general_egyedi_kitoltetlen_statisztika(self, kulcs, megjelenitett_nev):
        """Kifejezetten az adott mező kitöltetlen sorait listázza ki.

        A tényleges (GUI-mentes) számítást az utils.egyedi_kitoltetlen_statisztika
        végzi; ez a metódus csak az adatbázis aktuális könyvlistáját adja át neki."""
        return egyedi_kitoltetlen_statisztika(
            getattr(self.db, "konyvek", []), kulcs, megjelenitett_nev
        )

    def general_kereszttabla(self, kulcs1, kulcs2, szures_kifejezes="", szures_kifejezes2=""):
        """Kétdimenziós megoszlás listázása név-normalizálással és pontos szűréssel.

        A tényleges (GUI-mentes) számítást az utils.kereszttabla_statisztika
        végzi; ez a metódus csak az adatbázis könyvlistáját és a mezőnevek
        szótárát adja át neki."""
        return kereszttabla_statisztika(
            getattr(self.db, "konyvek", []),
            dict(self.statisztikai_mezok),
            kulcs1,
            kulcs2,
            szures_kifejezes,
            szures_kifejezes2,
        )

    def on_open_help(self, event):
        sugo_megnyitasa(self, 3)
