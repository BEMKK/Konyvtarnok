import wx
from constants import APP_VERSION
from theme_manager import apply_theme_from_settings

class UjdonsagokDialog(wx.Dialog):
    def __init__(self, parent=None):
        super().__init__(parent, title="Újdonságok", size=(480, 1), style=wx.DEFAULT_DIALOG_STYLE | wx.STAY_ON_TOP)
        
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        cim_label = wx.StaticText(self, label="A verzió főbb újdonságai:")
        font_cim = cim_label.GetFont()
        font_cim.SetWeight(wx.FONTWEIGHT_BOLD)
        font_cim.SetPointSize(12)
        cim_label.SetFont(font_cim)
        main_sizer.Add(cim_label, 0, wx.ALIGN_CENTER | wx.TOP, 15)
        
        verzio_label = wx.StaticText(self, label=F"{APP_VERSION}".strip())
        main_sizer.Add(verzio_label, 0, wx.ALIGN_CENTER | wx.TOP | wx.BOTTOM, 5)        

        main_sizer.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 15)
        
        ujdonsagok_lista = [
            "Újra elérhetővé vált a PDF könyvadatlapok importálása funkció.",
            "Hozzáadtuk az élő keresősáv funkciót a Dezideráta-kezelőhöz.",
            "Külön ablakot kapott a billentyűparancsok listája saját fülekkel a modulokhoz, mely mostantól bárhonnan elérhető.",
            "A súgó mostantól a Keresőből és a Statisztikából is megnyitható.",
            "Keresőablakok tab sorrendje javítva.",
            "Javítva a numerikus delete viselkedési hibája a keresősávban.",
            "Javítva az élő keresősáv címkéjének felolvasási hibája.",
            "Javítva a kijelölt szöveg elejére és végére ugrás többsoros szerkesztőmezőkben.",
            "Az esc billentyű a keresőmezőben aktiválja a szűrés törlése gombot.",
            "A JSON betöltés billentyűparancsa mostantól Ctrl + I, a mentésé Ctrl + S.",
            "A billentyűparancsok listája a Ctrl + Shift + B kombinációval nyitható meg.",
            "A Felvétel az állományba billentyűparancsa mindkét modulban Ctrl + Shift + F.",
            "A keresés a gyűjteményekben a Ctrl + Shift + S billentyűparanccsal nyitható meg."
        ]

        szoveg_box = wx.BoxSizer(wx.VERTICAL)
        bullet_cimkek = []
        for elem in ujdonsagok_lista:
            pont_sizer = wx.BoxSizer(wx.HORIZONTAL)
            bullet = wx.StaticText(self, label="• ")
            bullet_cimkek.append(bullet)
            
            txt = wx.StaticText(self, label=elem)
            txt.Wrap(400)
            
            pont_sizer.Add(bullet, 0, wx.TOP, 1)
            pont_sizer.Add(txt, 1, wx.EXPAND)
            szoveg_box.Add(pont_sizer, 0, wx.EXPAND | wx.BOTTOM, 8)

        main_sizer.Add(szoveg_box, 1, wx.EXPAND | wx.ALL, 20)

        # Gomb elhelyezése
        btn_sizer = wx.StdDialogButtonSizer()
        ok_gomb = wx.Button(self, id=wx.ID_OK, label="&OK")
        ok_gomb.SetDefault()
        btn_sizer.AddButton(ok_gomb)
        
        btn_sizer.Realize()
        
        main_sizer.Add(btn_sizer, 0, wx.ALIGN_CENTER | wx.BOTTOM, 15)
        
        self.SetSizer(main_sizer)

        # A témát az összes widget felépítése UTÁN, de a saját színezés ELŐTT
        # kell alkalmazni: az apply_theme minden StaticText előtérszínét
        # felülírja, így a korábban beállított egyedi színek hatástalanok voltak.
        apply_theme_from_settings(self)
        verzio_label.SetForegroundColour(wx.Colour(120, 120, 120))
        for bullet in bullet_cimkek:
            bullet.SetForegroundColour(wx.Colour(0, 120, 215))
        main_sizer.Fit(self)
        self.Centre()
