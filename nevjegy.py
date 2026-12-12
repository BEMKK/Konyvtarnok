import logging
import logging
import wx
from constants import APP_NAME, APP_VERSION
from licencdialog import licenc_megjelenitese
from theme_manager import apply_theme_from_settings
from utils import eroforras_utvonal

class NevjegyDialog(wx.Dialog):
    """Saját Névjegy párbeszédablak wx.Dialog alapokon."""
    def __init__(self, parent=None):
        super().__init__(parent, title="Névjegy", size=(420, 320), style=wx.DEFAULT_DIALOG_STYLE | wx.STAY_ON_TOP)
        
        sizer = wx.BoxSizer(wx.VERTICAL)

        icon_path = eroforras_utvonal("ikon.ico")

        try:
            if icon_path:
                img = wx.Image(icon_path, wx.BITMAP_TYPE_ANY)
                if img.IsOk():
                    img = img.Scale(80, 80, wx.IMAGE_QUALITY_HIGH)
                    bitmap = wx.Bitmap(img)
                    
                    icon_bitmap = wx.StaticBitmap(self, bitmap=bitmap)
                    sizer.Add(icon_bitmap, 0, wx.ALIGN_CENTER | wx.TOP, 15)
            else:
                logging.warning("Névjegy ikon nem található: ikon.ico")
        except Exception as e:
            logging.error(f"Névjegy ikon hiba: {e}")

        cim_label = wx.StaticText(self, label=APP_NAME)
        font = cim_label.GetFont()
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        font.SetPointSize(11)
        cim_label.SetFont(font)
        sizer.Add(cim_label, 0, wx.ALIGN_CENTER | wx.TOP, 20)
        
        leiras_label = wx.StaticText(self, label="Akadálymentes könyvkatalógus-kezelő magángyűjtemények számára.")
        sizer.Add(leiras_label, 0, wx.ALIGN_CENTER | wx.ALL, 15)

        verzio_label = wx.StaticText(self, label=f"Verzió: {APP_VERSION}".strip())
        sizer.Add(verzio_label, 0, wx.ALIGN_CENTER | wx.TOP, 15)
                
        fejleszto_label = wx.StaticText(self, label="© 2026 Bemkk")
        sizer.Add(fejleszto_label, 0, wx.ALIGN_CENTER | wx.BOTTOM, 4)
        
        licenc_label = wx.StaticText(
            self,
            label=("A KönyvTárnok nyílt forráskódú szoftver, a Free Software Foundation által "
                   "közzétett GNU General Public License 3.0 feltételei "
                   "szerint terjeszthető és módosítható. A program szavatosság nélkül "
                   "kerül terjesztésre.")
        )
        licenc_label.Wrap(380)
        sizer.Add(licenc_label, 0, wx.ALIGN_CENTER | wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        ok_gomb = wx.Button(self, id=wx.ID_OK, label="&OK")
        ok_gomb.SetDefault()
        licenc_gomb = wx.Button(self, label="&Licencszerződés")
        licenc_gomb.Bind(wx.EVT_BUTTON, self.on_licenc)

        gomb_sizer = wx.BoxSizer(wx.HORIZONTAL)
        gomb_sizer.Add(ok_gomb, 0, wx.RIGHT, 8)
        gomb_sizer.Add(licenc_gomb, 0)
        sizer.Add(gomb_sizer, 0, wx.ALIGN_CENTER | wx.BOTTOM, 20)

        # Téma alkalmazása a widgetek felépítése után, de megjelenítés előtt
        apply_theme_from_settings(self)

        self.SetSizerAndFit(sizer)
        self.Centre()

    def on_licenc(self, event):
        licenc_megjelenitese(self)

