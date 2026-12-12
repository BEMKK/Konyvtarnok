import wx
import os
import re
import logging
from constants import APP_TITLE, MEZO_DEFINICIOK
from dialogs import (
    FajlutkozesDialog, exportal_egy_konyv, json_lista_betoltese, json_import_valasztas,
)
from kereso import KeresoDialog
from settings import BeallitasokDialog
from nevjegy import NevjegyDialog
from konyvdialogs import KonyvReszletekDialog, KonyvSzerkesztoDialog
from statisztika import StatisztikaDialog
from help import sugo_megnyitasa
from billentyuparancsok import billentyuparancsok_megnyitasa
from export_manager import tomeges_export_pdf, katalogus_mentese, FajlUtkozesValasz
from import_manager import elemez_pdf_import, alkalmaz_kivalasztott
from config_manager import load_settings, save_settings, beallitas_mentese
from theme_manager import apply_theme
from konyvtarnok_kereso import KonyvtarnokKeresoApp
from menu_bar import MenuBar
from konyv_lista import KonyvListaCtrl, lista_helyzet_megtartasa
from deziderata import Deziderata, DeziderataFajlTarolo
from ujdonsagok import UjdonsagokDialog
from data_manager import (
    szoveg_szuro_egyezik, szuresi_talalatok, MentesiHiba,
    elemez_json_import, allomany_szerkesztheto, undo_lepes,
)
from utils import statisztikai_szures, masolas_vagolapra_szoveg, eroforras_utvonal
from update import check_for_updates_async
from undo_manager import frissit_undo_menu, szovegmezo_visszavonas
from licencdialog import licenc_megjelenitese

class Konyvtarnok(wx.Frame):
    def __init__(self, adatbazis):
        super().__init__(parent=None, title=APP_TITLE, size=(1050, 600))
        self.db = adatbazis
        self.teljes_adatlista = [] 
        # Az aktuálisan megjelenített (szűrt) könyvlista referenciája.
        # None, ha nincs aktív szűrés/keresés. Ugyanazokra a db.konyvek
        # elemekre mutat, ezért szerkesztés után is naprakész marad,
        # anélkül hogy a szűrés feltételét bármiből ki kellene találni.
        self.aktiv_szurt_lista = None
        # Az aktív szűrés feltételét visszaadó függvény (konyv -> bool),
        # hogy egy újonnan felvett könyvről el tudjuk dönteni, illeszkedik-e
        # rá az éppen aktív szűrésre. None, ha nincs aktív szűrés.
        self.aktiv_szuro_predikatum = None
        self.deziderata_frame = None
        self.konyvtarnok_kereso_frame = None

        icon_path = eroforras_utvonal("ikon.ico")

        try:
            if icon_path:
                icon = wx.Icon(icon_path, wx.BITMAP_TYPE_ICO)
                self.SetIcon(icon)
            else:
                logging.warning("Az alkalmazás ikonja (ikon.ico) nem található.")
        except Exception as e:
            logging.error(f"Nem sikerült betölteni az alkalmazás ikonját: {e}")

        menusor = MenuBar()
        self.menusor = menusor
        self.SetMenuBar(menusor)

        self.statusbar = self.CreateStatusBar()
        
        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        gomb_sizer = wx.BoxSizer(wx.HORIZONTAL)
        
        bmp_uj = wx.ArtProvider.GetBitmap(wx.ART_NEW, wx.ART_BUTTON, wx.Size(16, 16))
        bmp_torol = wx.ArtProvider.GetBitmap(wx.ART_DELETE, wx.ART_BUTTON, wx.Size(16, 16))

        gomb_uj = wx.Button(panel, label="Új könyv")
        gomb_uj.SetBitmap(bmp_uj)

        gomb_szerk = wx.Button(panel, label="Szerkesztés")
        gomb_torol = wx.Button(panel, label="Törlés")
        gomb_torol.SetBitmap(bmp_torol)
        gomb_katalogus = wx.Button(panel, label="Katalógus export")

        # Élő keresősáv
        kereso_cimke = wx.StaticText(panel, label="Keresés")
        self.kereso_ctrl = wx.TextCtrl(panel, size=(220, -1), style=wx.TE_PROCESS_ENTER)
        self.kereso_ctrl.SetHint("Keresés az állományban")

        bmp_refresh = wx.ArtProvider.GetBitmap(wx.ART_UNDO, wx.ART_BUTTON, (16, 16))
        self.gomb_szuro_torles = wx.Button(panel, label="Szűrés &törlése")
        self.gomb_szuro_torles.SetBitmap(bmp_refresh)
        self.gomb_szuro_torles.Disable()

        gomb_sizer.Add(gomb_uj, 0, wx.RIGHT, 15)
        gomb_sizer.Add(gomb_szerk, 0, wx.RIGHT, 15)
        gomb_sizer.Add(gomb_torol, 0, wx.RIGHT, 15)
        gomb_sizer.Add(gomb_katalogus, 0, wx.RIGHT, 15)

        gomb_sizer.AddStretchSpacer(1) 

        gomb_sizer.Add(kereso_cimke, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        gomb_sizer.Add(self.kereso_ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 15)
                
        self.szuro_kijelzo = wx.StaticText(panel, label="")
        font = self.szuro_kijelzo.GetFont()
        font.MakeItalic()
        self.szuro_kijelzo.SetFont(font)

        gomb_sizer.Add(self.szuro_kijelzo, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 15)
        gomb_sizer.Add(self.gomb_szuro_torles, 0, wx.RIGHT, 10)
        
        sizer.Add(gomb_sizer, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.TOP, 15)

        # LISTA LÉTREHOZÁSA ÉS SIZERHEZ ADÁSA (Visszaállítva!)
        config = load_settings()
        self.lista = KonyvListaCtrl(panel, self.db)
        if "lathato_oszlopok" in config and hasattr(self.lista, 'SetAktivOszlopok'):
            self.lista.SetAktivOszlopok(config["lathato_oszlopok"])
            
        # Az utoljára, a Nézet > Rendezés menüből választott rendezés
        # megmarad a következő indításra is (alapértelmezés: cím). Ismeretlen
        # vagy sérült érték esetén a cím szerinti rendezésre esünk vissza.
        alap_rendezes = config.get("alapertelmezett_rendezes", "cim")
        if alap_rendezes not in menusor.rendezes_elemek:
            alap_rendezes = "cim"
        if hasattr(self.lista, 'Rendezes'):
            self.lista.Rendezes(alap_rendezes)
        menusor.RendezesJelolese(alap_rendezes)

        sizer.Add(self.lista, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)
        panel.SetSizer(sizer)

        # TÉMA ALKALMAZÁSA
        current_theme = config.get("tema", "vilagos")
        apply_theme(self, current_theme)
        self._aktualis_tema = current_theme

        # GYORSBILLENTYŰK (Visszaállítva!)
        id_kereso_fokusz = wx.NewIdRef()
        id_szuro_torles = wx.NewIdRef()

        # A Delete billentyűt NEM kötjük itt külön is a törléshez: a Fájl
        # menü 'Könyv(ek) eltávolítása' pontja (menusor.torles) már saját
        # \tDelete gyorsbillentyűvel rendelkezik, és ugyanerre a
        # OnKonyvTorles kezelőre mutat. Egy második, ide kötött Delete-
        # bejegyzés ugyanarra a billentyűre ugyanazt a kezelőt hívná meg
        # kétszer egyetlen billentyűlenyomásra (pl. a törlés-megerősítő
        # ablak kétszeri megjelenését okozva).
        accel_tbl = wx.AcceleratorTable([
            (wx.ACCEL_CTRL, ord('F'), id_kereso_fokusz),
            (wx.ACCEL_ALT, ord('T'), id_szuro_torles),
            (wx.ACCEL_ALT, ord('t'), id_szuro_torles),
        ])
        self.SetAcceleratorTable(accel_tbl)

        # MENÜ ESEMÉNYEK (Visszaállítva!)
        self.Bind(wx.EVT_MENU, self.OnUjKonyv, menusor.uj_konyv)
        self.Bind(wx.EVT_MENU, self.OnKilepes, menusor.kilepes)
        self.Bind(wx.EVT_MENU, lambda e: self.MegnyitReszletek(szerkesztesre=True), menusor.szerk)
        self.Bind(wx.EVT_MENU, self.OnKonyvTorles, menusor.torles)
        self.Bind(wx.EVT_MENU, self.OnExportalas, menusor.export_elem)
        self.Bind(wx.EVT_MENU, self.OnJsonImport, menusor.json_import)
        self.Bind(wx.EVT_MENU, self.OnJsonExport, menusor.json_export)
        self.Bind(wx.EVT_MENU, self.OnKatalogusExport, menusor.katalogus)
        self.Bind(wx.EVT_MENU, self.OnMasolas, menusor.copy)
        self.Bind(wx.EVT_MENU, self.OnPdfImport, menusor.PdfImport)
        self.Bind(wx.EVT_MENU, self.OnVisszavonas, menusor.undo)
        self.Bind(wx.EVT_MENU, self.OnMegis, menusor.redo)
        self.Bind(wx.EVT_MENU_OPEN, self.OnMenuNyitas)
        self.Bind(wx.EVT_MENU, self.OnMindentKijelol, menusor.select_all)
        self.Bind(wx.EVT_MENU, self.OnEgyikSemKijelol, menusor.select_none)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("cim"), menusor.cim)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("szerzo"), menusor.szerzo)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("kiado"), menusor.kiado)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("ev"), menusor.ev)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("oldalszam"), menusor.oldalszam)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("meretek"), menusor.meretek)
        self.Bind(wx.EVT_MENU, lambda e: self.OnRendezes("bekerult"), menusor.bekerult)
        self.Bind(wx.EVT_MENU, self.on_deziderata, menusor.deziderata)
        self.Bind(wx.EVT_MENU, self.on_kereses_dialógus_megnyitasa, menusor.find)
        self.Bind(wx.EVT_MENU, self.on_konyvtarnok_kereso, menusor.konyvtarnok_kereso_item)
        self.Bind(wx.EVT_MENU, self.OnStatisztika, menusor.statisztika)
        self.Bind(wx.EVT_MENU, self.OnBeallitasok, menusor.set)
        self.Bind(wx.EVT_MENU, self.on_open_help, menusor.help)
        self.Bind(wx.EVT_MENU, self.on_billentyuparancsok, menusor.billentyu)
        self.Bind(wx.EVT_MENU, self.OnAbout, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.OnUjdonsagok, menusor.Ujdonsagok)
        self.Bind(wx.EVT_MENU, self.OnLicenc, menusor.licenc)
        self.Bind(wx.EVT_MENU, self.OnFrissites, menusor.frissites)

        # Menüelemek tiltása
        self.Bind(wx.EVT_UPDATE_UI, self.OnUpdateUndoUI, id=self.menusor.undo.GetId())
        self.Bind(wx.EVT_UPDATE_UI, self.OnUpdateRedoUI, id=self.menusor.redo.GetId())

        self.Bind(wx.EVT_MENU, lambda e: self.kereso_ctrl.SetFocus(), id=id_kereso_fokusz)
        self.Bind(wx.EVT_MENU, self.OnAltTSzuroTorles, id=id_szuro_torles)

        # GOMB ÉS KERESŐ ESEMÉNYEK (Visszaállítva!)
        gomb_uj.Bind(wx.EVT_BUTTON, self.OnUjKonyv)
        gomb_szerk.Bind(wx.EVT_BUTTON, lambda e: self.MegnyitReszletek(szerkesztesre=True))
        gomb_torol.Bind(wx.EVT_BUTTON, self.OnKonyvTorles)
        gomb_katalogus.Bind(wx.EVT_BUTTON, self.OnKatalogusExport)
        self.gomb_szuro_torles.Bind(wx.EVT_BUTTON, lambda e: self.szuro_torlese())

        self.kereso_ctrl.Bind(wx.EVT_TEXT, self.OnKeresoValtozas)
        self.kereso_ctrl.Bind(wx.EVT_SEARCH, self.OnKeresoEnter)
        self.kereso_ctrl.Bind(wx.EVT_TEXT_ENTER, self.OnKeresoEnter)
        self.kereso_ctrl.Bind(wx.EVT_KEY_DOWN, self.OnKeresoKey)

        self.lista.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self.OnListaJobbKlikk)
        self.lista.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.OnListaDuplaKlikk)
        self.lista.Bind(wx.EVT_KEY_DOWN, self.OnListaEnter)

        # FÓKUSZ (kijelölés nélkül): indításkor az első tétel nincs kijelölve.
        self.lista.SetFocus()
            
        # Visszavonás/mégis: a könyvlista újrarajzolása akkor is, ha a
        # lépést a Dezideráta-ablakból vonták vissza; a dezideráta tárolója
        # pedig nyitott ablaknál az ablak, zártnál közvetlenül a fájl.
        self.db.nezet_frissito = self._nezet_frissitese_visszavonas_utan
        self.db.undo_regiszter.tarolo_regisztral("deziderata", self._deziderata_undo_tarolo)

        self.FrissitStatusBar()
        self.Show()
        wx.CallAfter(check_for_updates_async, parent=self, is_manual=False)

    # --- ESEMÉNYKEZELŐK ---

    def OnKeresoValtozas(self, event):
        keresett_szoveg = self.kereso_ctrl.GetValue().strip()
        if not keresett_szoveg:
            if self.gomb_szuro_torles.IsEnabled():
                self.szuro_torlese(torolje_a_mezoet=False)
        else:
            self.kereses_az_allomanyban(keresett_szoveg, pontos_egyezes=False)

    def OnKeresoEnter(self, event):
        self.lista.SetFocus()
        if self.lista.GetItemCount() > 0 and not self.lista.GetKijeloltIndexek():
            self.lista.Select(0)

    def OnKeresoKey(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE and self.kereso_ctrl.GetValue():
            self.szuro_torlese()
        else:
            event.Skip()

    def OnListaEnter(self, event):
        key_code = event.GetKeyCode()
        if key_code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.MegnyitReszletek(szerkesztesre=False)
        elif key_code == wx.WXK_SPACE:
            if hasattr(self.lista, "FeldolgozKarakter"):
                self.lista.FeldolgozKarakter(' ')
        elif key_code == wx.WXK_WINDOWS_MENU or (key_code == wx.WXK_F10 and event.ShiftDown()):
            self._MegjelenitPopUpMenut()
        else:
            event.Skip()

    def FrissitStatusBar(self):
        db_szam = self.lista.GetItemCount()
        if self.aktiv_szurt_lista is not None:
            # Aktív szűrésnél a lista csak az állomány egy részét mutatja,
            # ezért a felirat is külön jelzi a szűrt és az összes darabszámot.
            osszes = len(self.db.konyvek)
            self.statusbar.SetStatusText(
                f"Találatok száma: {db_szam} a {osszes} kötetből."
            )
        else:
            self.statusbar.SetStatusText(f"Állományban lévő kötetek száma: {db_szam}.")

        # Ha a "KönyvTárnok kereső" ablak épp nyitva van, az ottani
        # találati táblázat "Állományban" jelzése egy korábbi keresés
        # pillanatában lett kiszámolva. Mivel FrissitStatusBar minden
        # olyan művelet (törlés, szerkesztés, felvétel) után lefut, ami
        # megváltoztathatja az állományt, ez a legmegbízhatóbb pont arra,
        # hogy a kereső ablakot is naprakészen tartsuk - új keresés
        # indítása nélkül is.
        self.frissit_kereso_statuszokat()

    def frissit_kereso_statuszokat(self):
        """Ha a "KönyvTárnok kereső" ablak nyitva van, újraszámoltatja a
        találati táblázat 'Állományban' és 'Deziderátában' jelzéseit.

        Két helyről hívódik: a FrissitStatusBar-ból (az állomány
        változásakor) és a Dezideráta-kezelő mentéseiből (a dezideráta
        változásakor, lásd Deziderata.save_data) - utóbbiról azért, mert a
        dezideráta módosítása nem jár együtt a FrissitStatusBar hívásával."""
        if self.konyvtarnok_kereso_frame is not None:
            try:
                self.konyvtarnok_kereso_frame.frissit_statuszokat()
            except RuntimeError:
                # A wx ablakobjektum már megsemmisült (pl. bezárás közben
                # futott le ez a hívás) - jelöljük referenciamentesnek.
                self.konyvtarnok_kereso_frame = None

    def MegnyitReszletek(self, szerkesztesre=False):
        if szerkesztesre and not allomany_szerkesztheto(self.db, self):
            return
        indexek = self.lista.GetKijeloltIndexek()
        if not indexek:
            wx.MessageBox("Kérjük, válasszon ki egy könyvet a listából!", "Nincs kijelölés", wx.OK | wx.ICON_WARNING)
            return
        idx = indexek[0]

        konyv_adatok = self.lista.GetKonyvByRowIndex(idx)
        if not konyv_adatok:
            return
        szerkesztett_id = konyv_adatok.get("id")
        if szerkesztesre:
            dlg = KonyvSzerkesztoDialog(self, konyv_adatok=konyv_adatok, db=self.db, uj_konyv=False)
        else:
            dlg = KonyvReszletekDialog(self, konyv_adatok=konyv_adatok, db=self.db)

        # Ez a közvetlen (menü/gomb általi) szerkesztési útvonal: itt a dlg
        # maga ID_OK-val zár sikeres mentéskor, ezért itt tudjuk a szokásos
        # módon eldönteni, hogy valóban történt-e mentés. A KonyvReszletekDialog
        # "Szerkesztés" gombján keresztüli út más: ott a KonyvReszletekDialog
        # már ID_CANCEL-lel zár, mielőtt a beágyazott szerkesztő megnyílna,
        # ezért az az útvonal a lenti frissit_lista_szerkesztes_utan metódust
        # közvetlenül, önmaga hívja meg (lásd konyvdialogs.KonyvReszletekDialog
        # .on_szerkesztes) - hogy a két útvonal viselkedése ne térjen el.
        if dlg.ShowModal() == wx.ID_OK:
            self.frissit_lista_szerkesztes_utan(szerkesztett_id, eredeti_idx=idx)

        dlg.Destroy()
        self.lista.SetFocus()

    def frissit_lista_szerkesztes_utan(self, szerkesztett_id, eredeti_idx=None):
        """Frissíti a könyvlista nézetét (a rendezés és az esetlegesen aktív
        szűrés megőrzésével), a státuszsort, és a kijelölést egy könyv
        szerkesztése után.

        Ezt hívja meg mind a közvetlen szerkesztés (menü/gomb ->
        KonyvSzerkesztoDialog, lásd MegnyitReszletek), mind a "Könyv
        adatlapja" ablakban lévő "Szerkesztés" gombon keresztüli szerkesztés
        (KonyvReszletekDialog -> KonyvSzerkesztoDialog, lásd
        konyvdialogs.KonyvReszletekDialog.on_szerkesztes), hogy a két
        útvonal frissítési logikája ne térjen el egymástól.

        szerkesztett_id: a szerkesztett könyv adatbázis-beli azonosítója,
            amely alapján a listában lévő (esetlegesen rendezés miatt új
            helyre került) sorát megkeressük és újra kijelöljük.
        eredeti_idx: a szerkesztés előtti sorindex a listában (ha ismert),
            amit csak akkor használunk tartalék kijelölésként, ha az id
            alapú keresés nem járt sikerrel (pl. mert az aktív szűrés miatt
            a könyv már nem szerepel a látható listában).
        """
        self.teljes_adatlista = []
        # A korábban aktív szűrt listát jelenítjük meg újra (ha volt ilyen),
        # ahelyett hogy a szűrő-felirat szövegéből próbálnánk visszafejteni
        # a keresési feltételt. Mivel a szűrt lista ugyanazokra a könyv-
        # objektumokra mutat, mint az adatbázis, a szerkesztés hatása is
        # azonnal látszik rajta, a szűrés típusától (szöveges keresés vagy
        # statisztikai szűrés) függetlenül.
        if self.aktiv_szurt_lista is not None:
            # A szerkesztés megváltoztathatta, hogy a könyv megfelel-e a
            # szűrésnek: a feltételt újra kiértékeljük, így ami már nem
            # illik bele, eltűnik a listából.
            self._szurt_lista_ujraszamolasa()
            self.lista.FeltoltLista(self.aktiv_szurt_lista)
            self._frissit_szuro_cimke_darabszamot(len(self.aktiv_szurt_lista))
        else:
            self.lista.FeltoltLista(self.db.konyvek)
        self.FrissitStatusBar()

        uj_idx = -1
        if szerkesztett_id is not None:
            for k, v in self.lista.sor_id_terkep.items():
                if v == szerkesztett_id:
                    uj_idx = k
                    break
        if uj_idx == -1 and eredeti_idx is not None and 0 <= eredeti_idx < self.lista.GetItemCount():
            uj_idx = eredeti_idx

        if uj_idx != -1 and self.lista.GetItemCount() > 0:
            self.lista.Select(uj_idx)
            self.lista.Focus(uj_idx)
            self.lista.EnsureVisible(uj_idx)

    def OnKonyvTorles(self, event):
        fokusz = self.FindFocus()
        if isinstance(fokusz, (wx.TextCtrl, wx.SearchCtrl)):
            # A menü Delete gyorsbillentyűje a szövegmezőtől is elveheti a
            # billentyűt (pl. numerikus Delete), ezért itt a mező saját
            # karaktertörlését végezzük, nem a könyvtörlést.
            tol, ig = fokusz.GetSelection()
            if tol != ig:
                fokusz.Remove(tol, ig)
            else:
                pont = fokusz.GetInsertionPoint()
                if pont < fokusz.GetLastPosition():
                    fokusz.Remove(pont, pont + 1)
            return

        if not allomany_szerkesztheto(self.db, self):
            return
        indexek = self.lista.GetKijeloltIndexek()
        if not indexek:
            wx.MessageBox("Kérjük, válasszon ki legalább egy könyvet a törléshez!", "Nincs kijelölés", wx.OK | wx.ICON_WARNING)
            return

        darab = len(indexek)
        uzenet = f"Biztosan törölni szeretné a(z) '{self.lista.GetItemText(indexek[0])}' című könyvet?" if darab == 1 else f"Biztosan törölni szeretné a kijelölt {darab} db könyvet?"

        kerdes = wx.MessageDialog(self, uzenet, "Törlés megerősítése", wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION)
        
        if kerdes.ShowModal() == wx.ID_YES:
            cel_index = min(indexek)

            torlendo_id_k = []
            for idx in indexek:
                konyv = self.lista.GetKonyvByRowIndex(idx)
                if konyv and konyv.get("id"):
                    torlendo_id_k.append(konyv.get("id"))
                elif konyv:
                    logging.warning(f"A könyvnek nincs ID-je, nem törölhető: {konyv.get('cim', '?')}")

            # A db.konyv_torlese_by_id visszatérési értékét (illetve az
            # esetleges MentesiHiba kivételt) korábban itt egyáltalán nem
            # néztük meg: egy sikertelen lemezre mentés esetén a könyv
            # csendben, mindenféle hibaüzenet nélkül "eltűnt" volna a
            # listából, majd újraindítás után visszatért volna, mert
            # valójában sosem lett elmentve. Most megszakítjuk a törlést és
            # jelezzük a hibát, amint az első ilyen eset előfordul.
            try:
                undo_leiras = (f"{len(torlendo_id_k)} könyv törlése"
                               if len(torlendo_id_k) > 1 else "könyv törlése")
                with self.db.undo.muvelet(undo_leiras):
                    for konyv_id in torlendo_id_k:
                        self.db.konyv_torlese_by_id(konyv_id)
            except MentesiHiba as e:
                wx.MessageBox(
                    f"Hiba történt a törlés mentése közben:\n{e}\n\n"
                    "A törlés emiatt megszakadt, a további kijelölt könyvek "
                    "esetleg nem lettek törölve.",
                    "Mentési hiba",
                    wx.OK | wx.ICON_ERROR,
                    self,
                )

            self.frissit_lista_torles_utan(torlendo_id_k)

            osszesen = self.lista.GetItemCount()
            if osszesen > 0:
                uj_idx = min(cel_index, osszesen - 1)
                self.lista.Select(uj_idx)
                self.lista.Focus(uj_idx)
                self.lista.EnsureVisible(uj_idx)

            self.lista.SetFocus()

        kerdes.Destroy()

    def frissit_lista_torles_utan(self, torolt_idk):
        """A könyvlista és a státuszsor frissítése könyv(ek) törlése után, az
        esetleges aktív szűrés megőrzésével. Az OnKonyvTorles és a
        "Keresés a gyűjteményekben" ablak törlése is ezt hívja."""
        self.teljes_adatlista = []
        if self.aktiv_szurt_lista is not None:
            torolt_id_halmaz = set(torolt_idk)
            self.aktiv_szurt_lista = [
                konyv for konyv in self.aktiv_szurt_lista
                if konyv.get("id") not in torolt_id_halmaz
            ]
            self.lista.FeltoltLista(self.aktiv_szurt_lista)
            self._frissit_szuro_cimke_darabszamot(len(self.aktiv_szurt_lista))
        else:
            self.lista.FeltoltLista()
        self.FrissitStatusBar()

    def OnMasolas(self, event):
        """Szerkesztés > Másolás (Ctrl+C): a kijelölt könyvek a vágólapra.

        A menü Ctrl+C gyorsbillentyűje elveszi a billentyűt a beviteli
        mezőktől is, ezért ha a fókusz a kereső szövegmezőben van, a mező
        saját másolását végezzük el, nem a lista kijelölését.
        """
        fokusz = self.FindFocus()
        if isinstance(fokusz, (wx.TextCtrl, wx.SearchCtrl)):
            if fokusz.CanCopy():
                fokusz.Copy()
            return

        szoveg = self.lista.GetKijeloltSzoveg()
        if not szoveg:
            return
        if not masolas_vagolapra_szoveg(szoveg):
            wx.MessageBox("Nem sikerült megnyitni a vágólapot.", "Hiba", wx.OK | wx.ICON_ERROR)
            return
        darab = self.lista.GetSelectedItemCount()
        self.statusbar.SetStatusText(f"{darab} könyv a vágólapra másolva.")

    def OnMindentKijelol(self, event):
        # A menü Ctrl+A gyorsbillentyűje elveszi a billentyűt a kereső
        # szövegmezőtől is, ezért ott a mező saját kijelölését végezzük.
        fokusz = self.FindFocus()
        if isinstance(fokusz, (wx.TextCtrl, wx.SearchCtrl)):
            fokusz.SelectAll()
            return
        self.lista.SetFocus()
        for i in range(self.lista.GetItemCount()):
            self.lista.Select(i, True)

    def OnEgyikSemKijelol(self, event):
        """Szerkesztés > Kijelölés > Egyik sem (Ctrl+Shift+A).

        Kereső szövegmezőben a mező szövegkijelölését szünteti meg (a kurzor
        a helyén marad), egyébként a lista összes kijelölését.
        """
        fokusz = self.FindFocus()
        if isinstance(fokusz, (wx.TextCtrl, wx.SearchCtrl)):
            pont = fokusz.GetInsertionPoint()
            fokusz.SetSelection(pont, pont)
            return
        if not self.lista.GetKijeloltIndexek():
            self.statusbar.SetStatusText("Nincs kijelölt könyv.")
            return
        self.lista.SetFocus()
        self.lista.KijelolesMegszuntetese()
        self.statusbar.SetStatusText("Kijelölés megszüntetve.")

    # --- VISSZAVONÁS / MÉGIS ---

    def _deziderata_undo_tarolo(self):
        """A dezideráta undo-tárolója: nyitott ablaknál az ablak (memória),
        zártnál közvetlenül a deziderata.json (így a Dezideráta-kezelőből
        indult átemelés a főablakból akkor is visszavonható, ha az ablakot
        közben bezárták)."""
        frame = self.deziderata_frame
        if frame is not None:
            try:
                if bool(frame):
                    return frame.undo_tarolo
            except RuntimeError:
                pass
        return DeziderataFajlTarolo(frissito=self.frissit_kereso_statuszokat)

    def OnMenuNyitas(self, event):
        """Menü megnyitásakor a Visszavonás/Mégis tételek feliratába beírja a
        soron következő lépés leírását."""
        frissit_undo_menu(self.menusor.undo, self.menusor.redo,
                          self.db.undo, self.FindFocus())
        # A Nézet > Rendezés rádióelemei mindig az aktuális rendezést mutassák
        # (pl. statisztikai szűrés után is).
        self.menusor.RendezesJelolese(self.lista.rendezes_kulcs)
        event.Skip()

    def OnVisszavonas(self, event):
        self._visszavonas_vagy_megis(ismet=False)

    def OnMegis(self, event):
        self._visszavonas_vagy_megis(ismet=True)

    def _visszavonas_vagy_megis(self, ismet):
        # A menü Ctrl+Z / Ctrl+Y gyorsbillentyűje elveszi a billentyűt a
        # beviteli mezőktől is: a kereső mezőben a mező saját szövegét vonjuk
        # vissza, nem az állományt (lásd OnMasolas is).
        if szovegmezo_visszavonas(self.FindFocus(), ismet):
            return

        undo_lepes(self.db.undo, ismet, self, self.statusbar.SetStatusText)

    # Visszavonás/mégis után a lista a korábbi helyén marad (fókusz, kijelölés,
    # görgetés). True esetén ehelyett a visszavont/újraalkalmazott könyvek
    # kerülnek kijelölésre és fókuszba (a korábbi viselkedés).
    UNDO_UTAN_ERINTETT_KIJELOLESE = False

    def _lista_helyzet_megtartasa(self, erintett_idk=None):
        """Context manager: a blokkban a lista újraépíthető (FeltoltLista),
        a fókusz, a kijelölés és a görgetés utána visszaáll, az újraépítés
        alatt pedig a lista le van fagyasztva (lásd
        konyv_lista.lista_helyzet_megtartasa)."""
        return lista_helyzet_megtartasa(
            self.lista, self.lista.sor_id_terkep, erintett_idk)

    def _szurt_lista_ujraszamolasa(self):
        """Az aktív szűrés újraszámolása az adatbázis jelenlegi állapotából.

        A szűrt lista ugyanazokra a könyvobjektumokra mutat, mint az
        adatbázis, ezért egy szerkesztés (vagy visszavonás) után a szűrő
        feltételét újra ki kell értékelni: aki már nem felel meg neki, kikerül
        a listából (és fordítva). Szűrés nélkül nem csinál semmit.
        """
        if self.aktiv_szurt_lista is None:
            return
        predikatum = self.aktiv_szuro_predikatum
        if predikatum is not None:
            def _illeszkedik(konyv):
                try:
                    return bool(predikatum(konyv))
                except Exception:
                    return False
            self.aktiv_szurt_lista = [k for k in self.db.konyvek if _illeszkedik(k)]
        else:
            korabbi_idk = {k.get("id") for k in self.aktiv_szurt_lista}
            self.aktiv_szurt_lista = [
                k for k in self.db.konyvek if k.get("id") in korabbi_idk
            ]

    def _nezet_frissitese_visszavonas_utan(self, kijelolendo_idk, kijelol=True):
        """Újraépíti a listát a visszaállított adatokból, megőrizve az aktív
        szűrést és a lista helyzetét (fókusz, kijelölés, görgetés). Ha az
        UNDO_UTAN_ERINTETT_KIJELOLESE be van kapcsolva, az érintett
        könyveket jelöli ki és ide viszi a fókuszt."""
        self.teljes_adatlista = []
        erintett = None
        if kijelol and self.UNDO_UTAN_ERINTETT_KIJELOLESE and kijelolendo_idk:
            erintett = list(kijelolendo_idk)

        with self._lista_helyzet_megtartasa(erintett):
            if self.aktiv_szurt_lista is not None:
                self._szurt_lista_ujraszamolasa()
                self.lista.FeltoltLista(self.aktiv_szurt_lista)
                self._frissit_szuro_cimke_darabszamot(len(self.aktiv_szurt_lista))
            else:
                self.lista.FeltoltLista()
        self.FrissitStatusBar()

    def OnListaDuplaKlikk(self, event):
        self.MegnyitReszletek(szerkesztesre=False)

    def _MegjelenitPopUpMenut(self):
        indexek = self.lista.GetKijeloltIndexek()
        if not indexek:
            return

        popup_menu = wx.Menu()
        megtekint_item = popup_menu.Append(wx.ID_ANY, "Könyvadatlap megtekintése")
        szerkeszt_item = popup_menu.Append(wx.ID_ANY, "Könyv szerkesztése")
        popup_menu.AppendSeparator()
        torol_item = popup_menu.Append(wx.ID_ANY, f"Kijelölt könyvek törlése ({len(indexek)} db)")
        export_item = popup_menu.Append(wx.ID_ANY, f"Kijelöltek exportálása ({len(indexek)} db)")

        self.Bind(wx.EVT_MENU, lambda e: self.MegnyitReszletek(szerkesztesre=False), megtekint_item)
        self.Bind(wx.EVT_MENU, lambda e: self.MegnyitReszletek(szerkesztesre=True), szerkeszt_item)
        self.Bind(wx.EVT_MENU, self.OnKonyvTorles, torol_item)
        self.Bind(wx.EVT_MENU, self.OnExportalas, export_item)

        self.PopupMenu(popup_menu)
        popup_menu.Destroy()

    def OnListaJobbKlikk(self, event):
        idx = event.GetIndex()
        if idx not in self.lista.GetKijeloltIndexek():
            self.lista.Select(idx)
        self._MegjelenitPopUpMenut()

    def _uj_konyvek_utani_frissites(self, uj_konyvek, fokusz_az_ujra=False):
        """Egy vagy több újonnan felvett könyv (kézi felvitel, PDF import vagy
        JSON import) után frissíti a lista nézetét úgy, hogy egy esetlegesen
        aktív szűrés megmaradjon: a predikátumra illeszkedő új tételek
        bekerülnek a szűrt listába, a többi rejtve marad, amíg a szűrést
        nem törlik.

        Ez a metódus kifejezetten ADDITÍV műveletekhez való (a könyv(ek) a
        meglévő adatbázishoz lettek hozzáadva, a duplikátumok kihagyásával).
        Egy esetleges jövőbeli, teljes adatbázis-cserét végző művelethez nem
        ez, hanem a szűrés teljes újraszámolása lenne a helyes megoldás, mert
        ott a régi szűrt lista elemei már nem is léteznének az új adatban.

        Ha a fokusz_az_ujra igaz (átemelés a Dezideráta-kezelőből vagy a
        KönyvTárnok-keresőből), a főlista kijelölése és fókusza a ténylegesen
        láthatóvá vált új tételekre kerül. A lista ablak-fókuszát nem
        vesszük át, így a művelet a másik ablakban folytatódhat.

        Visszaadja azokat az új könyveket, amelyek ténylegesen láthatóvá
        váltak (a szűrt vagy a teljes listában megjelentek).
        """
        self.teljes_adatlista = []

        # A lista helyzetét (fókusz, kijelölés, görgetés) megtartjuk: pl. a
        # Dezideráta-ablakból indított átemelés ne vigye el a főlista fókuszát.
        with self._lista_helyzet_megtartasa():
            if self.aktiv_szurt_lista is None:
                self.lista.FeltoltLista()
                lathato_uj_konyvek = list(uj_konyvek)
            else:
                lathato_uj_konyvek = []
                for konyv in uj_konyvek:
                    illeszkedik = True
                    if self.aktiv_szuro_predikatum is not None:
                        try:
                            illeszkedik = bool(self.aktiv_szuro_predikatum(konyv))
                        except Exception:
                            illeszkedik = False
                    if illeszkedik:
                        self.aktiv_szurt_lista.append(konyv)
                        lathato_uj_konyvek.append(konyv)

                if lathato_uj_konyvek:
                    self._frissit_szuro_cimke_darabszamot(len(self.aktiv_szurt_lista))

                self.lista.FeltoltLista(self.aktiv_szurt_lista)

        if fokusz_az_ujra and lathato_uj_konyvek:
            self._fokusz_az_uj_konyvekre(lathato_uj_konyvek)

        self.FrissitStatusBar()
        return lathato_uj_konyvek

    def _kiegeszites_utani_frissites(self, ujraepites_kell):
        """Meglévő könyvek hiányzó mezőinek pótlása (JSON import) után a nézet
        frissítése: aktív szűrésnél a szűrés újraszámolása (a már kitöltött
        könyvek kikerülhetnek egy "Nincs kitöltve" szűrésből), egyetlen
        újraépítéssel, a fókusz/kijelölés/görgetés megőrzésével.

        ujraepites_kell: szűrés nélkül csak akkor építi újra a listát, ha ezt
        előbb még nem tette meg az új könyvek utáni frissítés."""
        with self._lista_helyzet_megtartasa():
            if self.aktiv_szurt_lista is not None:
                self._szurt_lista_ujraszamolasa()
                self.lista.FeltoltLista(self.aktiv_szurt_lista)
            elif ujraepites_kell:
                self.lista.FeltoltLista()
        if self.aktiv_szurt_lista is not None:
            self._frissit_szuro_cimke_darabszamot(len(self.aktiv_szurt_lista))
        self.FrissitStatusBar()

    def _fokusz_az_uj_konyvekre(self, uj_konyvek):
        """A főlistában az új könyvek kijelölése, az első (a lista szerinti
        sorrendben) fókuszba és a látható tartományba hozása. Az ablak-
        fókuszt nem módosítja (nem hívja a SetFocus-t)."""
        lista = self.lista
        uj_idk = {k.get("id") for k in uj_konyvek} - {None}
        uj_objektumok = {id(k) for k in uj_konyvek}
        indexek = [
            i for i, k in enumerate(lista.jelenlegi_adatok)
            if k.get("id") in uj_idk or id(k) in uj_objektumok
        ]
        if not indexek:
            return
        lista.KijelolesMegszuntetese()
        for i in indexek:
            lista.Select(i)
        lista.Focus(indexek[0])
        lista.EnsureVisible(indexek[0])

    def OnUjKonyv(self, event):
        if not allomany_szerkesztheto(self.db, self):
            return
        # Az új könyv űrlapjának üres adatai: a mezőregiszter (constants.MEZO_DEFINICIOK)
        # kulcsai, a korábbi viselkedésnek megfelelően a "bekerult" nélkül.
        ures_adatok = {k: "" for k, _ in MEZO_DEFINICIOK if k != "bekerult"}
        dlg = KonyvSzerkesztoDialog(self, ures_adatok, self.db, uj_konyv=True)
    
        res = dlg.ShowModal()
    
        if res == wx.ID_OK:
            friss_adatok = {
                kulcs: ctrl.GetValue().strip()
                for kulcs, ctrl in dlg.controls.items()
            }
            dlg.Destroy()

            uj_cim = friss_adatok.get("cim")

            # Megkeressük a ténylegesen felvett könyv objektumát az
            # adatbázisban (a végén hozzáadva), hogy aktív szűrés esetén el
            # tudjuk dönteni, illeszkedik-e rá.
            uj_konyv_obj = None
            for konyv in reversed(self.db.konyvek):
                if konyv.get("cim") == uj_cim:
                    uj_konyv_obj = konyv
                    break

            lathato_uj_konyvek = self._uj_konyvek_utani_frissites(
                [uj_konyv_obj] if uj_konyv_obj is not None else []
            )

            uj_idx = -1

            if uj_cim:
                for idx in range(self.lista.GetItemCount() - 1, -1, -1):
                    konyv = self.lista.GetKonyvByRowIndex(idx)
                    if konyv and konyv.get("cim") == uj_cim:
                        uj_idx = idx
                        break

            if uj_idx != -1:
                def kijeloles_beallitasa(target_idx):
                    for selected_idx in self.lista.GetKijeloltIndexek():
                        self.lista.Select(selected_idx, False)

                    self.lista.SetFocus()
                    self.lista.EnsureVisible(target_idx)
                    self.lista.Focus(target_idx)
                    self.lista.Select(target_idx, True)

                wx.CallAfter(kijeloles_beallitasa, uj_idx)
            else:
                if self.aktiv_szurt_lista is not None and uj_konyv_obj is not None and not lathato_uj_konyvek:
                    wx.MessageBox(
                        "A könyv sikeresen felvételre került, de az aktív szűrésnek "
                        "nem felel meg, ezért egyelőre nem jelenik meg a listában.\n"
                        "A 'Szűrés törlése' gombbal láthatóvá teheti.",
                        "Szűrés aktív", wx.OK | wx.ICON_INFORMATION, self
                    )
                self.lista.SetFocus()
        else:
            dlg.Destroy()
            self.lista.SetFocus()

    def OnKilepes(self, event):
        self.Close()

    def kezel_fajlutkozes(self, fajlnev, hatralevo_utkozesek=1, osszes_utkozes=1):
        dlg = FajlutkozesDialog(
            self,
            fajlnev,
            hatralevo_utkozesek=hatralevo_utkozesek,
            osszes_utkozes=osszes_utkozes,
        )
        valasz = dlg.ShowModal()
        dlg.Destroy()

        if valasz == wx.ID_YES:
            return FajlUtkozesValasz.FELULIR
        elif valasz == wx.ID_YESTOALL:
            return FajlUtkozesValasz.MINDET_FELULIR
        elif valasz == wx.ID_NO:
            return FajlUtkozesValasz.KIHAGYAS
        elif valasz == wx.ID_NOTOALL:
            return FajlUtkozesValasz.MINDET_KIHAGY
        else: # X gomb, ESC vagy Mégse gomb (wx.ID_CANCEL)
            return FajlUtkozesValasz.MEGSE

    def OnExportalas(self, event):
        indexek = self.lista.GetKijeloltIndexek()
        if not indexek:
            wx.MessageBox("Kérjük, válasszon ki legalább egy könyvet az exportáláshoz!", "Nincs kijelölés", wx.OK | wx.ICON_WARNING)
            return

        config = load_settings()
        default_dir = config.get("last_pdf_dir", "")

        if len(indexek) == 1:
            konyv_adatok = self.lista.GetKonyvByRowIndex(indexek[0])
            if konyv_adatok:
                exportal_egy_konyv(self, konyv_adatok)

        else:
            # ITT TÖRTÉNT A JAVÍTÁS: defaultPath=default_dir beállítása
            mappa_dlg = wx.DirDialog(self, "Válassza ki a mappát...", defaultPath=default_dir, style=wx.DD_DEFAULT_STYLE)
            if mappa_dlg.ShowModal() != wx.ID_OK:
                mappa_dlg.Destroy()
                return
            
            mentesi_utvonal = mappa_dlg.GetPath()
            config["last_pdf_dir"] = mentesi_utvonal
            save_settings(config)
            mappa_dlg.Destroy()

            konyvek_listaja = [
                self.lista.GetKonyvByRowIndex(idx) 
                for idx in indexek 
                if self.lista.GetKonyvByRowIndex(idx) is not None
            ]            

            eredmeny = tomeges_export_pdf(
                konyvek_listaja, 
                mentesi_utvonal, 
                fajl_letezik_callback=self.kezel_fajlutkozes
            )

            if getattr(eredmeny, "megszakitva", False):
                uzenet = (
                    f"A tömeges exportálás meg lett szakítva!\n"
                    f"A megszakításig sikeresen mentve: {eredmeny.sikeres}/{len(indexek)} db PDF."
                )
            else:
                uzenet = (
                    f"Tömeges exportálás kész!\n"
                    f"Sikeresen mentve: {eredmeny.sikeres}/{len(indexek)} db PDF."
                )
            if eredmeny.kihagyott:
                uzenet += f"\nKihagyva: {eredmeny.kihagyott} db."
            if eredmeny.hibas:
                uzenet += f"\n\nHibás exportok ({eredmeny.hibas} db):"
                for cim, hiba in eredmeny.hibak[:10]:
                    uzenet += f"\n• {cim}: {hiba}"
                if eredmeny.hibas > 10:
                    uzenet += f"\n… és még {eredmeny.hibas - 10} további hiba (részletek a hibanaplóban)."

            wx.MessageBox(
                uzenet,
                "Exportálás eredménye",
                wx.OK | (wx.ICON_WARNING if (eredmeny.hibas or getattr(eredmeny, "megszakitva", False)) else wx.ICON_INFORMATION),
                self,
            )

    def OnJsonImport(self, event):
        if not allomany_szerkesztheto(self.db, self):
            return
        importalt_adatok = json_lista_betoltese(
            self, "last_allomany_dir", "Állományjegyzék importálása (JSON)")
        if importalt_adatok is None:
            return

        # Elemzés: új tételek, kiegészíthető duplikátumok és változatlan duplikátumok szétválogatása
        uj_tetelek, kiegeszitheto_tetelek, kihagyott_duplum_db, ervenytelen_db = elemez_json_import(
            importalt_adatok, self.db.konyvek
        )

        valasztas = json_import_valasztas(
            self, uj_tetelek, kiegeszitheto_tetelek, kihagyott_duplum_db,
            "A kiválasztott fájl nem tartalmaz importálható új könyvet vagy kiegészíthető adatot.",
        )
        if valasztas is None:
            return
        kivalasztott_ujak = valasztas.uj_tetelek
        kivalasztott_kiegeszitesek = valasztas.kiegeszitesek
        osszes_kihagyva = valasztas.osszes_kihagyva

        uj_konyv_objektumok = []
        hozzaadva = 0
        kiegeszitve = 0

        try:
            with self.db.undo.muvelet("JSON importálás"):
                with self.db.kotegelt_mentes():
                    # 1. Új könyvek hozzáadása
                    for ujkonyv in kivalasztott_ujak:
                        rekord = dict(ujkonyv)
                        # Új könyv esetén belső UUID generálódjon, ha külső ID volt
                        if "id" in rekord:
                            del rekord["id"]
                        if self.db.uj_konyv_hozzaadasa(rekord):
                            hozzaadva += 1
                            uj_konyv_objektumok.append(self.db.konyvek[-1])
                        else:
                            osszes_kihagyva += 1

                    # 2. Meglévő könyvek kiegészítése a hiányzó adatokkal
                    for elem in kivalasztott_kiegeszitesek:
                        meglevo = elem["meglevo"]
                        potolhato = elem["potolhato"]
                        konyv_id = meglevo.get("id")
                        if not konyv_id:
                            continue
                        modositott = dict(meglevo)
                        modositott.update(potolhato)
                        if self.db.konyv_mentese_by_id(konyv_id, modositott, engedelyez_duplikaciot=True):
                            kiegeszitve += 1
        except MentesiHiba as e:
            wx.MessageBox(
                f"Hiba történt az állományjegyzék mentése közben:\n{e}\n\n"
                "Az importált tételek jelenleg csak a program memóriájában "
                "szerepelnek, a lemezre NEM kerültek ki, ezért a program "
                "bezárásakor elvesznek. Hárítsa el a hiba okát (pl. "
                "írásvédelem, megtelt lemez), és ismételje meg az importálást "
                "vagy a mentést.",
                "Mentési hiba",
                wx.OK | wx.ICON_ERROR,
                self,
            )
            self._uj_konyvek_utani_frissites(uj_konyv_objektumok)
            if kiegeszitve > 0:
                self._kiegeszites_utani_frissites(not uj_konyv_objektumok)
            return
        except Exception as e:
            logging.error(f"Hiba történt az importálás közben: {e}", exc_info=True)
            wx.MessageBox(f"Hiba történt az importálás során:\n{e}", "Hiba", wx.OK | wx.ICON_ERROR, self)
            return

        lathato_uj_konyvek = self._uj_konyvek_utani_frissites(uj_konyv_objektumok)

        # A kiegészített könyvek értékei megváltoztak: az aktív szűrést újra ki
        # kell értékelni, a nézetet pedig a lista helyzetének megőrzésével
        # egyszer kell frissíteni.
        if kiegeszitve > 0:
            self._kiegeszites_utani_frissites(not uj_konyv_objektumok)

        uzenet_sorok = ["Importálás befejeződött!\n"]
        if hozzaadva > 0:
            uzenet_sorok.append(f"Hozzáadva: {hozzaadva} db")
        if kiegeszitve > 0:
            uzenet_sorok.append(f"Kiegészítve: {kiegeszitve} db")
        if osszes_kihagyva > 0:
            uzenet_sorok.append(f"Kihagyva: {osszes_kihagyva} db")

        uzenet = "\n".join(uzenet_sorok)

        if self.aktiv_szurt_lista is not None and uj_konyv_objektumok and not lathato_uj_konyvek:
            uzenet += "\n\nAz aktív szűrés miatt egyik újonnan felvett könyv sem látható jelenleg a listában."
        elif self.aktiv_szurt_lista is not None and len(lathato_uj_konyvek) < len(uj_konyv_objektumok):
            uzenet += f"\n\nAz aktív szűrés miatt csak {len(lathato_uj_konyvek)}/{len(uj_konyv_objektumok)} új könyv látható jelenleg a listában."

        wx.MessageBox(uzenet, "Siker", wx.OK | wx.ICON_INFORMATION, self)

    def OnJsonExport(self, event):
        # Betöltési hiba után a lista üres (a lemezen lévő adat nem), ezért
        # az exportált fájl félrevezető lenne: ilyenkor a tiltás üzenete jön.
        if not allomany_szerkesztheto(self.db, self):
            return
        if not self.db.konyvek:
            wx.MessageBox(
                "Az állományjegyzék üres, ezért nincs mit exportálni.",
                "Üres állományjegyzék",
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
            return
        config = load_settings()
        default_dir = config.get("last_allomany_dir", "")

        ment_dlg = wx.FileDialog(
            self, "Állományjegyzék mentése nyers JSON fájlba", 
            defaultDir=default_dir,
            defaultFile="allomanyjegyzek.json", 
            wildcard="JSON fájl (*.json)|*.json", 
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        if ment_dlg.ShowModal() == wx.ID_OK:
            kivalasztott_utvonal = ment_dlg.GetPath()
            config["last_allomany_dir"] = os.path.dirname(kivalasztott_utvonal)
            save_settings(config)

            try:
                if hasattr(self.db, 'save_to_json'):
                    sikeres = self.db.save_to_json(kivalasztott_utvonal)
                    if sikeres:
                        wx.MessageBox("A teljes adatbázis kimentve!", "Sikeres mentés", wx.OK | wx.ICON_INFORMATION)
    
                    else:
                        wx.MessageBox(
                            f"Nem sikerült elmenteni az állományjegyzéket a megadott fájlba:\n{kivalasztott_utvonal}",
                            "Mentési hiba",
                            wx.OK | wx.ICON_ERROR,
                        )


            except Exception as e:
                wx.MessageBox(f"Hiba történt a mentés során:\n{e}", "Hiba", wx.OK | wx.ICON_ERROR)
        ment_dlg.Destroy()

    def OnKatalogusExport(self, event):
        katalogus_mentese(self, list(self.lista.jelenlegi_adatok),
                          list(self.lista.aktiv_oszlopok))

    def on_kereses_dialógus_megnyitasa(self, event):
        dlg = KeresoDialog(self)
        dlg.ShowModal()
        dlg.Destroy()

    def _frissit_szuro_cimke_darabszamot(self, uj_darabszam):
        """Frissíti a szűrő-felirat végén szereplő találatszámot (pl. törlés
        vagy hozzáadás után), anélkül hogy a szűrés szövegét/típusát
        megváltoztatná."""
        label = self.szuro_kijelzo.GetLabel()
        if label:
            uj_label = re.sub(r'\(\d+ találat\)', f'({uj_darabszam} találat)', label)
            self.szuro_kijelzo.SetLabel(uj_label)
            self.szuro_kijelzo.GetParent().Layout()

    def kereses_az_allomanyban(self, keresett_szoveg, pontos_egyezes=False):
        if not self.teljes_adatlista:
            if hasattr(self.db, 'konyvek'):
                self.teljes_adatlista = self.db.konyvek
            elif hasattr(self.db, 'get_osszes_konyv'):
                self.teljes_adatlista = self.db.get_osszes_konyv()

        # A tényleges egyezés-vizsgálatot a data_manager.szuresi_talalatok /
        # szoveg_szuro_egyezik közös (GUI-mentes) függvényei végzik, hogy azt
        # más ablakok (pl. egy jövőbeli kereső ablak) vagy tesztek is
        # közvetlenül újra tudják használni.
        keresett = keresett_szoveg.lower().strip()
        leszurt_adatok = szuresi_talalatok(self.teljes_adatlista, keresett_szoveg, pontos_egyezes)

        self.aktiv_szuro_predikatum = lambda k, _ker=keresett, _pe=pontos_egyezes: szoveg_szuro_egyezik(k, _ker, _pe)

        if not leszurt_adatok:
            self.aktiv_szurt_lista = []
            self.lista.FeltoltLista([])
            self.FrissitStatusBar()
            self.szuro_kijelzo.SetLabel(f"Nincs találat: '{keresett_szoveg}'")
            self.gomb_szuro_torles.Enable()
            self.Layout()
            return

        self.aktiv_szurt_lista = leszurt_adatok
        self.lista.FeltoltLista(leszurt_adatok)
        talalatok_szama = len(leszurt_adatok)
        self.FrissitStatusBar()
        self.szuro_kijelzo.SetLabel(f"Találatok: '{keresett_szoveg}' ({talalatok_szama} találat)")
        self.gomb_szuro_torles.Enable()
        self.szuro_kijelzo.GetParent().Layout()  
        self.Layout()

    def szuro_torlese(self, torolje_a_mezoet=True):
        # A statisztikai szűrés átírja a lista rendezési kulcsát (lista.rendezes_kulcs),
        # de ezt a config-ba szándékosan nem menti (lásd OnStatisztika / OnRendezes).
        # Törléskor ezért a settings.json-ban tárolt, felhasználó által beállított
        # rendezést állítjuk vissza. Élő keresős szűrésnél ez noop, mert ott a
        # rendezes_kulcs nem változott meg.
        mentett_rendezes = load_settings().get("alapertelmezett_rendezes", "cim")
        if hasattr(self.lista, 'Rendezes'):
            self.lista.Rendezes(mentett_rendezes)
        if hasattr(self, 'menusor') and hasattr(self.menusor, 'RendezesJelolese'):
            self.menusor.RendezesJelolese(mentett_rendezes)

        if hasattr(self.lista, 'FeltoltLista'):
            self.lista.FeltoltLista()
        else:
            self.lista.DeleteAllItems()

        self.teljes_adatlista = []
        self.aktiv_szurt_lista = None
        self.aktiv_szuro_predikatum = None
        self.FrissitStatusBar()
        self.szuro_kijelzo.SetLabel("")
        self.gomb_szuro_torles.Disable()
        if torolje_a_mezoet and hasattr(self, 'kereso_ctrl') and self.kereso_ctrl.GetValue():
            self.kereso_ctrl.SetValue("")
        self.Layout()

    def OnAltTSzuroTorles(self, event=None):
        if hasattr(self, 'gomb_szuro_torles') and self.gomb_szuro_torles.IsEnabled():
            self.szuro_torlese()

    def on_konyvtarnok_kereso(self, event):
        if self.konyvtarnok_kereso_frame is None:
            self.konyvtarnok_kereso_frame = KonyvtarnokKeresoApp(parent=self)
            self.konyvtarnok_kereso_frame.Bind(wx.EVT_CLOSE, self.on_konyvtarnok_kereso_close)
        else:
            self.konyvtarnok_kereso_frame.Raise()

    def on_konyvtarnok_kereso_close(self, event):
        self.konyvtarnok_kereso_frame = None
        event.Skip()

    def OnBeallitasok(self, event):
        self.beallitasok_megnyitasa()

    def beallitasok_megnyitasa(self, ful=None, szulo=None):
        """Megnyitja a Beállítások ablakot. A `ful` a megnyitandó fül sorszáma
        (0-tól, lásd BeallitasokDialog.__init__); a `szulo` a hívó ablak: a
        gyermekablakok (kereső, Dezideráta) innen kérik a megnyitást, hogy a
        mentés és az alkalmazás egy helyen, a főablakban történjen, a bezárás
        után pedig a fókusz a hívó ablakba térjen vissza."""
        szulo = szulo or self
        config = load_settings()
        # A dialógus a kapott config-ból dolgozik, maga nem olvassa újra a
        # settings.json-t. Az oszlopoknál a lista jelenlegi állapota az irányadó
        # (ez eltérhet a fájltól, pl. ha egy korábbi mentés nem sikerült).
        config["lathato_oszlopok"] = list(self.lista.aktiv_oszlopok)
        # Ugyanez a Dezideráta-kezelőnél: ha nyitva van, a lista jelenlegi
        # oszlopai az irányadók; egyébként a settings.json értéke.
        if self.deziderata_frame:
            config["deziderata_lathato_oszlopok"] = list(self.deziderata_frame.lathato_kulcsok)
        dlg = BeallitasokDialog(szulo, config, kezdo_ful=ful)
        if dlg.ShowModal() == wx.ID_OK:
            uj_oszlopok = dlg.GetKivalasztottOszlopok()
            uj_dez_oszlopok = dlg.GetKivalasztottDeziderataOszlopok()
            uj_tema = dlg.GetKivalasztottTema()

            # Csak azt alkalmazzuk, ami ténylegesen változott: a téma
            # átváltása nem igényel listaújraépítést. A rendezést nem itt,
            # hanem a Nézet > Rendezés menü állítja és menti (lásd OnRendezes),
            # ezért a config["alapertelmezett_rendezes"] értékét érintetlenül
            # hagyjuk.
            oszlop_valtozott = set(uj_oszlopok) != set(config.get("lathato_oszlopok", []))
            tema_valtozott = uj_tema != self._aktualis_tema

            if oszlop_valtozott:
                with self._lista_helyzet_megtartasa():
                    # Aktív szűrésnél a szűrt listával töltjük újra, különben
                    # a lista visszaugrana a teljes, szűretlen adatbázisra.
                    self.lista.SetAktivOszlopok(uj_oszlopok, self.aktiv_szurt_lista)

            config["lathato_oszlopok"] = uj_oszlopok
            config["deziderata_lathato_oszlopok"] = uj_dez_oszlopok
            config["tema"] = uj_tema
            config["last_pdf_dir"] = dlg.GetKivalasztottPdfDir()
            config["last_stat_pdf_dir"] = dlg.GetKivalasztottStatPdfDir()
            config["last_katalogus_dir"] = dlg.GetKivalasztottKatalogusDir()
            config["last_allomany_dir"] = dlg.GetKivalasztottAllomanyDir()
            config["last_deziderata_dir"] = dlg.GetKivalasztottDeziderataDir()
            # A nyitott Dezideráta-kezelő listája azonnal az új oszlopokat
            # mutatja (a fókusz, a kijelölés és a görgetés megmarad; ha az
            # oszlopok nem változtak, a metódus nem csinál semmit).
            if self.deziderata_frame:
                self.deziderata_frame.oszlopok_ujraepitese(config)
            regi_kereso_utvonal = config.get("kereso_json_utvonal", "")
            config["kereso_json_utvonal"] = dlg.GetKeresoJsonUtvonal()
            config["kereso_inditasi_lista"] = dlg.GetKeresoInditasiLista()
            config["update_frequency"] = dlg.GetUpdateFrequency()

            # Nyitott keresőnél az új adatbázist MENTÉS ELŐTT megpróbáljuk
            # megnyitni: ha nem sikerül (sérült fájl, a felhasználó elveti), a
            # hibás útvonal nem kerül a settings.json-ba. A hibaüzenetet a
            # kereső maga jeleníti meg.
            if self.konyvtarnok_kereso_frame:
                if not self.konyvtarnok_kereso_frame.beallitasok_alkalmazasa(config):
                    config["kereso_json_utvonal"] = regi_kereso_utvonal
            mentve = save_settings(config)

            if tema_valtozott:
                self._aktualis_tema = uj_tema
                apply_theme(self, uj_tema)
                if self.deziderata_frame:
                    apply_theme(self.deziderata_frame, uj_tema)
                    self.deziderata_frame.current_theme = uj_tema
                if self.konyvtarnok_kereso_frame:
                    apply_theme(self.konyvtarnok_kereso_frame, uj_tema)
                    self.konyvtarnok_kereso_frame.current_theme = uj_tema

            if not mentve:
                wx.MessageBox(
                    "A beállításokat nem sikerült elmenteni a settings.json fájlba "
                    "Lehetséges, hogy a programnak nincs írási jogosultsága a mappában, vagy a lemez megtelt.\n\n"
                    "A módosítások csak a program bezárásáig érvényesek.",
                    "Mentési hiba", wx.OK | wx.ICON_ERROR, szulo,
                )
        dlg.Destroy()

    def OnAbout(self, event):
        dlg = NevjegyDialog(self)
        dlg.ShowModal()
        dlg.Destroy()

    def OnRendezes(self, mezo_kulcs):
        self.statusbar.SetStatusText(f"Rendezés {mezo_kulcs} szerint...")
        with self._lista_helyzet_megtartasa():
            if hasattr(self.lista, 'Rendezes'):
                self.lista.Rendezes(mezo_kulcs)
            elif hasattr(self.lista, 'FeltoltLista'):
                self.lista.FeltoltLista()
        self.FrissitStatusBar()

        # A választott rendezés megmarad a következő indításra is. Csak a
        # menüből történő rendezést mentjük: a statisztikai szűrés rendezése
        # (OnStatisztika) szándékosan ideiglenes marad.
        if not beallitas_mentese("alapertelmezett_rendezes", mezo_kulcs):
            if not getattr(self, "_rendezes_mentes_hiba_jelezve", False):
                self._rendezes_mentes_hiba_jelezve = True
                wx.MessageBox(
                    "A rendezés mentése nem sikerült, ezért a program újraindítás után "
                    "az előző rendezéssel nyílik meg.",
                    "Mentési hiba", wx.OK | wx.ICON_WARNING, self,
                )

    def on_deziderata(self, event):
        if self.deziderata_frame is None:
            self.deziderata_frame = Deziderata(parent=self)
            self.deziderata_frame.Bind(wx.EVT_CLOSE, self.on_deziderata_close)
        else:
            self.deziderata_frame.Raise()

    def on_deziderata_close(self, event):
        self.deziderata_frame = None
        event.Skip()

    def OnStatisztika(self, event):
        dlg = StatisztikaDialog(self, self.db, meglevo_rendezes=self.lista.rendezes_kulcs)
        if dlg.ShowModal() == wx.ID_OK:
            kulcs, keresett_ertek, kulcs2, keresett_ertek2 = dlg.get_szuresi_parameterek()
            megjelenitett_nev = dict(dlg.statisztikai_mezok).get(kulcs, kulcs)
            megjelenitett_nev2 = dict(dlg.statisztikai_mezok).get(kulcs2, kulcs2) if kulcs2 else None

            # Lekérjük a választott rendezési kulcsot (évszázad/évtized esetén automatikusan "ev")
            uj_rendezes = dlg.get_kivalasztott_rendezesi_kulcs()
    
            if not self.teljes_adatlista:
                if hasattr(self.db, 'konyvek'):
                    self.teljes_adatlista = self.db.konyvek
                elif hasattr(self.db, 'get_osszes_konyv'):
                    self.teljes_adatlista = self.db.get_osszes_konyv()

            leszurt_adatok, predikatum, is_hianyzo = statisztikai_szures(
                self.teljes_adatlista, kulcs, keresett_ertek, kulcs2, keresett_ertek2
            )

            if leszurt_adatok:
                # A kiválasztott/meghatározott rendezést érvényesítjük a listán
                self.lista.rendezes_kulcs = uj_rendezes
                self.lista.Rendezes(uj_rendezes)
                self.aktiv_szurt_lista = leszurt_adatok
                self.aktiv_szuro_predikatum = predikatum
                self.lista.FeltoltLista(leszurt_adatok)
        
                talalatok_szama = len(leszurt_adatok)
                self.FrissitStatusBar()
        
                label_val = "Hiányzó adatok" if keresett_ertek == "Nincs kitöltve" else f"'{keresett_ertek}'"
                if kulcs2 and keresett_ertek2:
                    label_val2 = "Hiányzó adatok" if keresett_ertek2 == "Nincs kitöltve" else f"'{keresett_ertek2}'"
                    self.szuro_kijelzo.SetLabel(
                        f"Statisztika szűrés: {megjelenitett_nev} = {label_val} ÉS {megjelenitett_nev2} = {label_val2} ({talalatok_szama} találat)"
                    )
                else:
                    self.szuro_kijelzo.SetLabel(
                        f"Statisztika szűrés: {megjelenitett_nev} = {label_val} ({talalatok_szama} találat)"
                    )
                self.gomb_szuro_torles.Enable()
                self.szuro_kijelzo.GetParent().Layout()
                self.Layout()
                self.lista.SetFocus()
            else:
                if kulcs2 and keresett_ertek2:
                    msg = f"Nincs találat a(z) '{keresett_ertek}' és '{keresett_ertek2}' feltételekre."
                else:
                    msg = f"Nincs találat a(z) '{keresett_ertek}' értékre."
                wx.MessageBox(msg, "Szűrés", wx.OK | wx.ICON_INFORMATION, self)
        dlg.Destroy()

    def OnUjdonsagok(self, event):
        dlg = UjdonsagokDialog(self)
        dlg.ShowModal()
        dlg.Destroy()

    def OnFrissites(self, event):
        check_for_updates_async(parent=self, is_manual=True)

    def on_open_help(self, event):
        sugo_megnyitasa(self, 0)

    def on_billentyuparancsok(self, event):
        billentyuparancsok_megnyitasa(self, 0)

    def OnLicenc(self, event):
        licenc_megjelenitese(self)

    def OnUpdateUndoUI(self, event):
        fokusz = self.FindFocus()
        # Ha épp beviteli mezőben állunk (pl. keresősáv):
        if fokusz and hasattr(fokusz, "CanUndo"):
            event.Enable(fokusz.CanUndo())
        else:
            # Ha a listában/táblázatban: van-e lépés az undo veremben?
            van_undo = self.db.undo.visszavonando_leiras() is not None
            event.Enable(van_undo)

    def OnUpdateRedoUI(self, event):
        fokusz = self.FindFocus()
        # Ha épp beviteli mezőben állunk (pl. keresősáv):
        if fokusz and hasattr(fokusz, "CanRedo"):
            event.Enable(fokusz.CanRedo())
        else:
            # Ha a listában/táblázatban: van-e lépés az undo veremben?
            van_redo = self.db.undo.ismetlendo_leiras() is not None
            event.Enable(van_redo)

    def OnPdfImport(self, event):
        if not allomany_szerkesztheto(self.db, self):
            return

        config = load_settings()
        default_dir = config.get("last_pdf_dir", "")

        megnyit_dlg = wx.FileDialog(
            self,
            "Könyvadatlap(ok) importálása",
            defaultDir=default_dir,
            wildcard="PDF fájl (*.pdf)|*.pdf",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE
        )
        if megnyit_dlg.ShowModal() != wx.ID_OK:
            megnyit_dlg.Destroy()
            return

        fajl_utvonalak = megnyit_dlg.GetPaths()
        if fajl_utvonalak:
            config["last_pdf_dir"] = os.path.dirname(fajl_utvonalak[0])
            save_settings(config)
        megnyit_dlg.Destroy()

        # Elemzés: új tételek, kiegészíthető és változatlan duplikátumok
        # szétválogatása (ugyanúgy, mint a JSON importnál). Az adatbázist még
        # nem módosítja.
        try:
            elemzes = elemez_pdf_import(fajl_utvonalak, self.db.konyvek)
        except Exception as e:
            logging.error(f"Hiba történt a PDF elemzése közben: {e}", exc_info=True)
            wx.MessageBox(f"Hiba történt az importálás során:\n{e}", "Hiba",
                          wx.OK | wx.ICON_ERROR, self)
            return

        # Megjegyzések a használhatatlan fájlokról / tételekről.
        megjegyzesek = []
        if elemzes.cim_nelkuli > 0:
            megjegyzesek.append(
                f"• {elemzes.cim_nelkuli} db fájlból nem sikerült kiolvasni a címet.")
        if elemzes.sikertelen_fajlok:
            megjegyzesek.append(
                f"• {len(elemzes.sikertelen_fajlok)} fájl nem volt feldolgozható:")
            for nev, ok in elemzes.sikertelen_fajlok[:5]:
                megjegyzesek.append(f"    {nev} ({ok})")
            if len(elemzes.sikertelen_fajlok) > 5:
                megjegyzesek.append(
                    f"    ... és még {len(elemzes.sikertelen_fajlok) - 5} fájl.")

        def megjegyzes_szovege(sorok):
            return ("\n\nMegjegyzés:\n" + "\n".join(sorok)) if sorok else ""

        uj_tetelek = elemzes.uj_tetelek
        kiegeszitheto = elemzes.kiegeszitheto_tetelek

        # Nincs mit felvenni vagy pótolni.
        if not uj_tetelek and not kiegeszitheto:
            if elemzes.kihagyott_duplum_db > 0:
                wx.MessageBox(
                    "Az importálás sikertelen volt, mert a kiválasztott könyv(ek) "
                    f"({elemzes.kihagyott_duplum_db} db) már szerepel(nek) az "
                    "állományban!" + megjegyzes_szovege(megjegyzesek),
                    "Importálás sikertelen", wx.OK | wx.ICON_WARNING, self)
            else:
                wx.MessageBox(
                    "Az importálás sikertelen volt!\nA kiválasztott fájl(ok)ból nem "
                    "sikerült érvényes könyvadatokat kinyerni."
                    + megjegyzes_szovege(megjegyzesek),
                    "Importálás sikertelen", wx.OK | wx.ICON_ERROR, self)
            return

        kivalasztott_ujak = uj_tetelek
        kivalasztott_kiegeszitesek = []
        osszes_kihagyva = elemzes.kihagyott_duplum_db

        # Választóablak csak akkor kell, ha meglévő könyv módosítására is
        # lehetőség van: ha csak új könyvek vannak, azokat azonnal felvesszük.
        if kiegeszitheto:
            valasztas = json_import_valasztas(
                self, uj_tetelek, kiegeszitheto, elemzes.kihagyott_duplum_db,
                "A kiválasztott fájl(ok) nem tartalmaz importálható új könyvet vagy kiegészíthető adatot.",
                cim="Könyvadatlapok importálása",
                fejlec="Az állományban már szereplő könyv(ek) hiányzó adatait a PDF-ből pótolhatja. "
                       "Válassza ki az importálandó tételeket:",
            )
            if valasztas is None:
                return
            kivalasztott_ujak = valasztas.uj_tetelek
            kivalasztott_kiegeszitesek = valasztas.kiegeszitesek
            osszes_kihagyva = valasztas.osszes_kihagyva

        # A nézetet az import közben, a felvett könyvekkel frissítjük, akkor
        # is, ha közben mentési hiba történik (így a lista nem marad elavult).
        uj_konyv_objektumok = []
        lathato_uj_konyvek = []

        def nezet_frissitese(uj_objektumok):
            uj_konyv_objektumok.extend(uj_objektumok)
            lathato_uj_konyvek.extend(
                self._uj_konyvek_utani_frissites(uj_objektumok, fokusz_az_ujra=True))

        def kiegeszites_utani_frissites():
            self._kiegeszites_utani_frissites(not uj_konyv_objektumok)

        try:
            with self.db.undo.muvelet("PDF importálás"):
                with self.db.kotegelt_mentes():
                    eredmeny = alkalmaz_kivalasztott(
                        self.db, kivalasztott_ujak, kivalasztott_kiegeszitesek,
                        nezet_frissitese, kiegeszites_utani_frissites)
        except MentesiHiba as e:
            self.lista.SetFocus()
            wx.MessageBox(
                f"Hiba történt az állományjegyzék mentése közben:\n{e}\n\n"
                "Az importált tételek jelenleg csak a program memóriájában "
                "szerepelnek, a lemezre NEM kerültek ki, ezért a program "
                "bezárásakor elvesznek. Hárítsa el a hiba okát (pl. "
                "írásvédelem, megtelt lemez), és ismételje meg az importálást "
                "vagy a mentést.",
                "Mentési hiba",
                wx.OK | wx.ICON_ERROR,
                self,
            )
            return
        except Exception as e:
            logging.error(f"Hiba történt a PDF importálás közben: {e}", exc_info=True)
            wx.MessageBox(f"Hiba történt az importálás során:\n{e}", "Hiba",
                          wx.OK | wx.ICON_ERROR, self)
            return

        self.lista.SetFocus()

        kihagyva = osszes_kihagyva + eredmeny.kihagyva

        if eredmeny.hozzaadva == 0 and eredmeny.kiegeszitve == 0:
            wx.MessageBox(
                "Az importálás nem módosította az állományt." + megjegyzes_szovege(megjegyzesek),
                "Importálás", wx.OK | wx.ICON_WARNING, self)
            return

        uzenet_sorok = ["Az importálás sikeresen megtörtént!\n"]
        if eredmeny.hozzaadva > 0:
            uzenet_sorok.append(f"• Hozzáadva: {eredmeny.hozzaadva} db új könyv.")
        if eredmeny.kiegeszitve > 0:
            uzenet_sorok.append(f"• Kiegészítve: {eredmeny.kiegeszitve} db meglévő könyv.")
        if kihagyva > 0:
            uzenet_sorok.append(f"• Kihagyva: {kihagyva} db (már az állományban van, vagy nem lett kijelölve).")
        uzenet = "\n".join(uzenet_sorok) + megjegyzes_szovege(megjegyzesek)

        if self.aktiv_szurt_lista is not None and eredmeny.uj_konyvek:
            if not lathato_uj_konyvek:
                uzenet += "\n\nAz aktív szűrés miatt egyik újonnan felvett könyv sem látható jelenleg a listában."
            elif len(lathato_uj_konyvek) < len(eredmeny.uj_konyvek):
                uzenet += (f"\n\nAz aktív szűrés miatt csak {len(lathato_uj_konyvek)}/"
                           f"{len(eredmeny.uj_konyvek)} új könyv látható jelenleg a listában.")

        wx.MessageBox(uzenet, "Importálás sikeres", wx.OK | wx.ICON_INFORMATION, self)
