import logging
import wx
from gui_utils import bind_selection_arrow_behavior
from theme_manager import apply_theme_from_settings
from utils import eroforras_utvonal

class LicencDialog(wx.Dialog):
    """Licencinformációk megjelenítése görgethető, csak olvasható mezőben."""
    def __init__(self, parent, szoveg):
        super().__init__(parent, title="Licencszerződés",
                         size=(600, 450),
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.STAY_ON_TOP)
        self.SetMinSize((420, 300))
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.szoveg_mezo = wx.TextCtrl(self, value=szoveg,
                                       style=wx.TE_MULTILINE | wx.TE_READONLY)
        bind_selection_arrow_behavior(self.szoveg_mezo)
        sizer.Add(self.szoveg_mezo, 1, wx.EXPAND | wx.ALL, 10)
        ok = wx.Button(self, wx.ID_OK, "&OK")
        ok.SetDefault()
        sizer.Add(ok, 0, wx.ALIGN_CENTER | wx.BOTTOM, 10)
        self.SetSizer(sizer)
        apply_theme_from_settings(self)
        self.CentreOnParent()
        self.szoveg_mezo.SetFocus()

def licenc_megjelenitese(parent):
    """Betölti a license.txt-t és megjeleníti a licencablakot.
    Névjegy gombból és menüből is ez hívandó."""
    licenc_ut = eroforras_utvonal("license.txt")
    szoveg = None
    if licenc_ut:
        try:
            with open(licenc_ut, "r", encoding="utf-8") as f:
                szoveg = f.read()
        except OSError as e:
            logging.error(f"Licencfájl nem olvasható: {e}")
    else:
        logging.warning("A license.txt nem található.")
    if not szoveg:
        szoveg = ("A licencfájl nem található.\n\n"
                  "A GNU Általános Nyilvános Licenc 3. verziójának teljes szövege itt olvasható:\n"
                  "https://www.gnu.org/licenses/gpl-3.0.html")
    with LicencDialog(parent, szoveg) as dlg:
        dlg.ShowModal()
