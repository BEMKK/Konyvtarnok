import wx
from gui_utils import bind_selection_arrow_behavior
from theme_manager import apply_theme_from_settings

class BillentyuparancsokNotebookDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(
            parent, 
            title="Billentyűparancsok", 
            size=(750, 550),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        
        self.init_ui()
        self.CentreOnParent()

    def init_ui(self):
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.notebook = wx.Notebook(self)

        pages_data = [
            (
                "Főablak",
                "A FŐABLAK BILLENTYŰPARANCSAI\n\n"
                "  Enter                 - Kijelölt könyv adatlapjának megnyitása\n"
                "  Ctrl + N              - Új könyv felvétele\n"
                "  Ctrl + A              - Összes elem kijelölése a listában\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Ctrl + C            - Kijelölt könyv vágólapra másolása a látható oszlopokkal\n"
                "  Ctrl + E              - Kijelölt könyv szerkesztése\n"
                "  Delete                - Kijelölt könyv(ek) törlése\n"
                "  Ctrl + I      - Állományjegyzék betöltése JSON fájlból\n"
                "  Ctrl + S          - Mentés (listában az állományjegyzéket, párbeszédablakban a módosításokat menti)\n"
                "  Ctrl + Shift + I      - Egy vagy több könyvadatlap importálása PDF fájlból\n"
                "  Ctrl + Shift + E      - Egy vagy több könyvadatlap exportálása PDF fájlba\n"
                "  Ctrl + K                - Katalóguslap mentése PDF fájlba\n"
                "  Ctrl + F              - Élő keresősáv fókuszba helyezése\n"
                "  Ctrl + Shift + S      - Keresés a gyűjteményekben párbeszédablak megnyitása\n"
                "  Ctrl + T              - Állománystatisztika megnyitása\n"
                "  Ctrl + D              - Dezideráta-kezelő megnyitása\n"
                "  Ctrl + Shift + K      - KönyvTárnok kereső megnyitása\n"
                "  Ctrl + B              - Beállítások ablak megnyitása\n"
                "  F1                    - Súgó megnyitása\n"
                "  Ctrl + Shift + B        - Billentyűparancsok megnyitása\n"
                "  ESC                   - Párbeszédablakok bezárása, élő keresősávban a mező ürítése és szűrés törlése\n"
                "  Ctrl + Z        - Utolsó művelet visszavonása.\n"
                "  Ctrl + Y        - Visszavont művelet ismételt végrehajtása.\n"
                "  Alt + C               - Rendezés cím szerint\n"
                "  Alt + S               - Rendezés összeállító szerint\n"
                "  Alt + K               - Rendezés kiadó szerint\n"
                "  Alt + E               - Rendezés a kiadás éve szerint\n"
                "  Alt + O               - Rendezés oldalszám szerint\n"
                "  Alt + M               - Rendezés méret szerint\n"
                "  Alt + D               - Rendezés bekerülés dátuma szerint\n"
                "  Alt + T               - Szűrés törlése\n"
                "  Ctrl + Shift + U      - Újdonságok megjelenítése\n"
                "  Ctrl + Shift + N      - Névjegy megjelenítése\n"
                "  Ctrl + U      - Frissítések keresése\n"
                "  Ctrl + W              - Ablak bezárása\n\n"
                ),
            (
                "Dezideráta-kezelő",
                "A DEZIDERÁTA-KEZELŐ BILLENTYŰPARANCSAI\n\n"
                "  Enter                 - Kijelölt tétel adatlapjának megnyitása\n"
                "  Ctrl + N              - Új tétel hozzáadása\n"
                "  Ctrl + A              - Összes elem kijelölése a listában\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Ctrl + C            - Kijelölt tétel vágólapra másolása a látható oszlopokkal\n"
                "  Ctrl + E              - Kijelölt tétel szerkesztése\n"
                "  Delete                - Kijelölt tétel(ek) törlése\n"
                "  Ctrl + Shift + F              - Kijelölt tétel(ek) felvétele a fő könyvállományba\n"
                "  Ctrl + K                - Katalóguslap mentése PDF fájlba\n"
                "  Ctrl + I      - Dezideráta-jegyzék betöltése JSON fájlból\n"
                "  Ctrl + F              - Élő keresősáv fókuszba helyezése\n"
                "  Ctrl + Shift + S      - Keresés a gyűjteményekben párbeszédablak megnyitása\n"
                "  Ctrl + Shift + K      - KönyvTárnok kereső megnyitása\n"
                "  Ctrl + B              - Beállítások ablak megnyitása\n"
                "  F1                    - Súgó megnyitása\n"
                "  Ctrl + Shift + B        - Billentyűparancsok megnyitása\n"
                "  ESC                   - Párbeszédablakok bezárása, élő keresősávban a mező ürítése és szűrés törlése\n"
                "  Ctrl + Z        - Utolsó művelet visszavonása.\n"
                "  Ctrl + Y        - Visszavont művelet ismételt végrehajtása.\n"
                "  Alt + C               - Rendezés cím szerint\n"
                "  Alt + S               - Rendezés összeállító szerint\n"
                "  Alt + K               - Rendezés kiadó szerint\n"
                "  Alt + E               - Rendezés a kiadás éve szerint\n"
                "  Alt + T               - Szűrés törlése\n"
                "  Ctrl + W              - Ablak bezárása\n\n"
                ),
            (
                "KönyvTárnok-kereső",
                "A KÖNYVTÁRNOK-KERESŐ BILLENTYŰPARANCSAI\n\n"
                "  Ctrl + O              - Adatbázis megnyitása\n"
                "  Enter a keresőmezőben - Találatok keresése és megjelenítése\n"
                "  Enter a találati listán - Helyi menü megnyitása\n"
                "  Ctrl + A              - Összes elem kijelölése a listában\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Ctrl + C            - Kijelölt találat vágólapra másolása a látható oszlopokkal\n"
                "  Ctrl + Shift + D              - Kijelölt találat(ok) felvétele a Dezideráta-jegyzékbe\n"
                "  Ctrl + Shift + F              - Kijelölt találat(ok) felvétele a fő könyvállományba\n"
                "  Alt + F               - Ugrás a keresendő kifejezés mezőjére\n"
                "  Alt + T               - Keresés törlése\n"
                "  Alt + R               - Keresés indítása\n"
                "  Alt + O               - Ugrás a Keresés ezekben az oszlopokban listára\n"
                "  Alt + A               - Csak teljes szó\n"
                "  Alt + L               - Ugrás a találatok listájára\n"
                "  Ctrl + D              - Dezideráta-kezelő megnyitása\n"
                "  Ctrl + B              - Beállítások ablak megnyitása\n"
                "  F1                    - Súgó megnyitása\n"
                "  Ctrl + Shift + B        - Billentyűparancsok megnyitása\n"
                "  ESC                   - Párbeszédablakok bezárása, élő keresősávban a mező ürítése és szűrés törlése\n"
                "  Ctrl + Z        - Utolsó művelet visszavonása.\n"
                "  Ctrl + Y        - Visszavont művelet ismételt végrehajtása.\n"
                "  Alt + C               - Rendezés cím szerint\n"
                "  Alt + S               - Rendezés összeállító szerint\n"
                "  Alt + K               - Rendezés kiadó szerint\n"
                "  Alt + E               - Rendezés a kiadás éve szerint\n"
                "  Ctrl + W              - Ablak bezárása\n\n"
                ),
            (
                "Kereső-dialog",
                "A KERESÉS A GYŰJTEMÉNYEKBEN DIALOG BILLENTYŰPARANCSAI\n\n"
                "  Enter a keresőmezőben - Keresés indítása\n"
                "  Enter a találati listán - Kijelölt tétel adatlapjának megnyitása\n"
                "  Delete a találati listán - Kijelölt tétel törlése\n"
                "  Alt + H               - Keresés helye (Mindenhol, Dezideráta, Állomány)\n"
                "  Alt + A               - Csak teljes szó\n"
                "  Alt + F               - Ugrás a keresett kifejezés mezőjére\n"
                "  Alt + T               - Keresés törlése\n"
                "  Alt + R               - Keresés indítása\n"
                "  Alt + O               - Ugrás a Keresés ezekben az oszlopokban listára\n"
                "  Alt + L               - Ugrás a találatok listájára\n"
            )
        ]

        self.text_ctrls = []

        for tab_title, content in pages_data:
            page = wx.Panel(self.notebook)
            sizer = wx.BoxSizer(wx.VERTICAL)
            txt = wx.TextCtrl(page, style=wx.TE_MULTILINE | wx.TE_READONLY)
            bind_selection_arrow_behavior(txt)
            txt.SetValue(content)
            self.text_ctrls.append(txt)
            sizer.Add(txt, 1, wx.EXPAND | wx.ALL, 5)
            page.SetSizer(sizer)
            self.notebook.AddPage(page, tab_title)

        main_sizer.Add(self.notebook, 1, wx.EXPAND | wx.ALL, 10)
        
        # --- Bezárás gomb (Escape támogatással) ---
        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        
        # A wx.ID_CANCEL azonosító automatikusan hozzárendeli az Escape gombot a dialog bezárásához
        btn_bezaras = wx.Button(self, wx.ID_CANCEL, label="Bezárás")
        btn_bezaras.SetDefault()
        btn_sizer.Add(btn_bezaras, 0)
        
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 10)
        
        # Téma beállítása
        apply_theme_from_settings(self)

        self.SetSizer(main_sizer)

    def fokusz_szovegmezore(self):
        idx = self.notebook.GetSelection()
        if 0 <= idx < len(self.text_ctrls):
            self.text_ctrls[idx].SetFocus()

def billentyuparancsok_megnyitasa(parent, ful=0):
    dlg = BillentyuparancsokNotebookDialog(parent)
    dlg.notebook.SetSelection(ful)
    wx.CallAfter(dlg.fokusz_szovegmezore)
    dlg.ShowModal()
    dlg.Destroy()
