import json
import locale
import logging
import os
import uuid
import wx
from config_manager import load_settings, save_settings, beallitas_mentese
from theme_manager import apply_theme_from_settings
from help import sugo_megnyitasa
from billentyuparancsok import billentyuparancsok_megnyitasa
from settings import beallitasok_megnyitasa_gyermekbol
from data_manager import (
    load_hmac_json,
    save_hmac_json,
    konyvek_tomeges_felvetele,
    kerj_tomeges_atemeles_megerositest,
    mutass_tomeges_atemeles_eredmenyt,
    deziderata_regi_kulcsok_atalakitasa,
    allomany_rekord_dezideratabol,
    is_same_book,
    MentesiHiba,
    allomany_szerkesztheto,
    elemez_json_import,
    DEZIDERATA_ALAPERTEKEK,
    undo_lepes,
    szoveg_szuro_egyezik,
)
from dialogs import json_lista_betoltese, json_import_valasztas
from konyv_lista import lista_helyzet_megtartasa
from oszlop_szelesseg import hasznalhato_szelesseg, szamol_celok, igazit
from constants import (
    DEFAULT_DEZIDERATA_LATHATO_OSZLOPOK,
    DEZIDERATA_APP_TITLE,
    DEZIDERATA_MEZO_DEFINICIOK,
    DEZIDERATA_OSZLOP_ADATOK,
    DEZIDERATA_OSZLOP_KULCSOK,
    DEZIDERATA_STATUS_KAPHATO,
    DEZIDERATA_STATUS_NEM_KAPHATO,
)
from konyvdialogs import (
    DeziderataReszletekDialog,
    AddItemDialog,
    EditItemDialog,
)
from gyors_kereses import GyorsListaKereso, osszes_kijelolt_index
from export_manager import katalogus_mentese
from menu_bar import DeziderataMenuBar
from undo_manager import (
    UndoRegiszter, UndoKezelo, ListaTarolo, rekordlista_masolata, frissit_undo_menu,
    szovegmezo_visszavonas,
)
# A magyar_rendezesi_kulcs és az alkalmazas_alapmappa az utils.py-ba
# kerültek át: tisztán szövegfeldolgozó, illetve az alkalmazás mappáját
# meghatározó, wx-től független logika (utóbbit korábban a
# config_manager.py, a data_manager.py, a deziderata.py és a main.py is
# egymástól függetlenül, szó szerint megegyező formában tartalmazta).
from utils import (
    magyar_rendezesi_kulcs, osszetett_rendezesi_kulcs, alkalmazas_alapmappa,
    masolas_vagolapra_szoveg,
)

# Magyar locale beállítása
try:
    locale.setlocale(locale.LC_ALL, "hu_HU.UTF-8")
except Exception:
    try:
        locale.setlocale(locale.LC_ALL, "hu_HU")
    except Exception as e:
        logging.debug(f"Magyar locale beállítása nem sikerült: {e}")

BASE_DIR = alkalmazas_alapmappa()
DATA_FILE = os.path.join(BASE_DIR, "deziderata.json")

# A lista (és a katalóguslap) oszlopai: kulcsok sorrendben, illetve
# kulcs: (alap szélesség pixelben, kitöltési súly átméretezéskor). Mindkettő a
# constants.py-ban él (DEZIDERATA_OSZLOP_KULCSOK / DEZIDERATA_OSZLOP_ADATOK),
# ugyanott, ahol a feliratok (DEZIDERATA_MEZO_DEFINICIOK). Az alap szélesség az
# ablak oszlopainak kiindulási szélessége ÉS a PDF-katalóguslap oszlopainak
# aránya is (a katalogus_pdf a defs értékeit egymáshoz viszonyítva használja),
# a súly pedig azt adja meg, hogy az ablak átméretezésekor a többletszélességből
# mekkora részt kap.
LISTA_OSZLOP_KULCSOK = DEZIDERATA_OSZLOP_KULCSOK
LISTA_OSZLOP_ADATOK = DEZIDERATA_OSZLOP_ADATOK

# A "Beszerzés alatt" státusz tárolt értéke. Ha a constants.py már tartalmaz
# ilyen nevű konstanst, azt használjuk; egyébként a menüfelirattal azonos szöveg.
import constants as _constants
DEZIDERATA_STATUS_BESZERZES = getattr(
    _constants, "DEZIDERATA_STATUS_BESZERZES", "Beszerzés alatt"
)

# A Nézet > Szűrés menü kulcsai -> a tétel "priority" / "status" mezőjének
# tárolt értéke. A "mind" kulcs nem szűr.
SZURO_PRIORITAS_ERTEKEK = {
    "elsodleges": "Elsődleges",
    "masodlagos": "Másodlagos",
}
SZURO_STATUSZ_ERTEKEK = {
    "beszerzes": DEZIDERATA_STATUS_BESZERZES,
    "kaphato": DEZIDERATA_STATUS_KAPHATO,
    "nemkaphato": DEZIDERATA_STATUS_NEM_KAPHATO,
}


def katalogus_oszlop_definiciok():
    """{kulcs: (felirat, alap szélesség)} a katalogus_pdf számára (a főlista
    OSZLOP_DEFINICIOK-jával azonos alakban); a feliratok a
    DEZIDERATA_MEZO_DEFINICIOK-ból származnak (kettőspont nélkül)."""
    feliratok = dict(DEZIDERATA_MEZO_DEFINICIOK)
    return {k: (feliratok[k].rstrip(":"), LISTA_OSZLOP_ADATOK[k][0])
            for k in LISTA_OSZLOP_KULCSOK}


def lathato_oszlop_kulcsok(config):
    """A dezideráta listájában megjelenő oszlopok kulcsai a beállításokból,
    a LISTA_OSZLOP_KULCSOK sorrendjében. A "cim" mindig szerepel (ez a lista
    0. oszlopa); ismeretlen kulcsot és hibás (nem lista) értéket figyelmen
    kívül hagyunk, utóbbinál az alapértelmezés érvényes."""
    kert = config.get("deziderata_lathato_oszlopok",
                      DEFAULT_DEZIDERATA_LATHATO_OSZLOPOK)
    if not isinstance(kert, (list, tuple)):
        kert = DEFAULT_DEZIDERATA_LATHATO_OSZLOPOK
    return [k for k in LISTA_OSZLOP_KULCSOK if k == "cim" or k in kert]


def lista_ertek(item, kulcs):
    """Egy tétel mezőjének megjelenítendő szövege."""
    return str(item.get(kulcs) or "")

def uj_tetel_id():
    """Új, egyedi azonosító egy dezideráta-tételnek. A tételeket - a főlista
    könyveihez (KonyvListaCtrl.sor_id_terkep) hasonlóan - ez az "id" mező
    azonosítja, nem a listabeli sorindexük vagy a mezőik egyezése."""
    return str(uuid.uuid4())  # ugyanaz a formátum, mint a KonyvAdatbazis-ban


def tetelek_idjainak_potlasa(tetelek):
    """Minden dict tételnek egyedi "id"-t ad, ha még nincs neki (régi fájl,
    a KönyvTárnok-kereső által beszúrt tétel, JSON import), illetve ha az id
    egy korábbi tételével ütközik. True-t ad, ha módosított valamit."""
    latott = set()
    valtozott = False
    for item in tetelek:
        if not isinstance(item, dict):
            continue
        tetel_id = item.get("id")
        if not tetel_id or tetel_id in latott:
            tetel_id = uj_tetel_id()
            item["id"] = tetel_id
            valtozott = True
        latott.add(tetel_id)
    return valtozott


def deziderata_tetelek_hozzaadasa(lista, uj_tetelek):
    """Duplikátum-szűrten, egyedi id-vel hozzáfűzi az uj_tetelek elemeit a
    lista végéhez. Közös a nyitott Dezideráta-kezelő (Deziderata.
    tetelek_felvetele) és a KönyvTárnok-kereső zárt ablakos ága számára.

    Visszatérés: (sikeres_db, visszautasitott_db, felvett_tetelek). A cím
    nélküli tételeket szó nélkül kihagyja (sem sikeres, sem visszautasított)."""
    sikeres = 0
    visszautasitott = 0
    felvett = []
    for tetel in uj_tetelek:
        if not str(lista_ertek(tetel, "cim")).strip():
            continue
        if any(is_same_book(tetel, meglevo) for meglevo in lista
               if isinstance(meglevo, dict)):
            visszautasitott += 1
            continue
        uj = dict(tetel)
        uj["id"] = uj_tetel_id()
        lista.append(uj)
        felvett.append(uj)
        sikeres += 1
    return sikeres, visszautasitott, felvett


# ==============================================================================
# VISSZAVONÁS-TÁROLÓK (lásd undo_manager.py)
# ==============================================================================
class DeziderataTarolo(ListaTarolo):
    """A NYITOTT Dezideráta-ablak tétellistájának undo-tárolója."""

    def __init__(self, frame):
        self.frame = frame

    def lista(self):
        return self.frame.items

    def masolat(self):
        # Betöltési hiba miatt letiltott állapotban az items üres, a lemezen
        # lévő adat viszont nem: ilyenkor nem rögzítünk lépést.
        if self.frame._mentes_tiltva:
            return None
        return super().masolat()

    def mentes(self):
        return self.frame.save_data()

    def frissit(self, valtozas, kijelol):
        # Ugyanúgy, mint a főablakban (lásd MainFrame._nezet_frissitese_
        # visszavonas_utan): a lista a korábbi helyén marad (fókusz,
        # kijelölés, görgetés); ha a fókuszban lévő tétel megszűnt, a
        # hozzá legközelebbi (következő) sor kapja a fókuszt.
        erintett = None
        if kijelol and self.frame.UNDO_UTAN_ERINTETT_KIJELOLESE:
            erintett = list(valtozas.erintett_idk())
        with self.frame._lista_helyzet_megtartasa(erintett):
            self.frame.refresh_list()


class DeziderataFajlTarolo(ListaTarolo):
    """A ZÁRT Dezideráta-jegyzék undo-tárolója: a deziderata.json-t közvetlenül,
    HMAC-ellenőrzéssel olvassa és írja (ugyanúgy, mint a KönyvTárnok-kereső
    zárt ablakos átemelése)."""

    def __init__(self, frissito=None):
        self._frissito = frissito
        self._adat = None

    @staticmethod
    def _betolt():
        adat, ervenyes = load_hmac_json(DATA_FILE)
        if not ervenyes:
            raise ValueError("A dezideráta-fájl HMAC-aláírása érvénytelen.")
        if not isinstance(adat, list):
            raise ValueError("A dezideráta-fájl tartalma nem tételek listája.")
        lista = [x for x in adat if isinstance(x, dict)]
        deziderata_regi_kulcsok_atalakitasa(lista)
        return lista

    def masolat(self):
        try:
            lista = self._betolt()
        except Exception:
            logging.error("A dezideráta-fájl nem olvasható az undo-hoz.", exc_info=True)
            return None
        # A régi, id nélküli tételek id-it itt véglegesítjük, különben a
        # lépés előtti és utáni állapot id-ei nem lennének összevethetők.
        if tetelek_idjainak_potlasa(lista) and not save_hmac_json(DATA_FILE, lista):
            return None
        return rekordlista_masolata(lista)

    def lista(self):
        self._adat = self._betolt()
        tetelek_idjainak_potlasa(self._adat)
        return self._adat

    def mentes(self):
        return save_hmac_json(DATA_FILE, self._adat)

    def frissit(self, valtozas, kijelol):
        if self._frissito is not None:
            self._frissito()


# ==============================================================================
# FŐABLAK ÉS ALKALMAZÁS LOGIKA
# ==============================================================================


class Deziderata(wx.Frame):
    # Az átméretezési események összevonásához (lásd on_lista_atmeretezes).
    _igazitas_fuggoben = False

    def __init__(self, parent=None):
        super().__init__(parent, title=DEZIDERATA_APP_TITLE, size=(1050, 500))

        # Adatmodell: a tételek listája (szótárakból álló listaként)
        self.items = []

        # sorindex -> tétel id (a főlista KonyvListaCtrl.sor_id_terkep-jének
        # megfelelője); a refresh_list építi újra minden frissítéskor.
        # Helyben módosítandó (clear/update), lásd konyv_lista.lista_helyzet_megtartasa.
        self.sor_id_terkep = {}

        # Nézet: a választott rendezés (Nézet > Rendezés; a beállításokból
        # töltődik, lásd lentebb) és a szűrések (Nézet > Szűrés; ezek
        # szándékosan nem mentődnek, indításkor mindig "Összes"). A self.items
        # a TELJES adat marad; a listában látszó, szűrt és rendezett tételek a
        # self.lathato_items-ben vannak (a sor_id_terkep ezekre épül).
        self.rendezes_kulcs = "cim"
        self.szuro_prioritas = "mind"
        self.szuro_statusz = "mind"
        # Az élő keresősáv aktuális (szóközöktől megtisztított) szövege; a
        # Nézet > Szűrés értékeivel együtt (ÉS kapcsolatban) szűkíti a listát.
        # A "Keresés törlése" gomb csak ezt törli, a menüszűrők visszaállítása
        # továbbra is a menü "Összes" elemeivel történik. Szintén nem mentődik.
        self.keresett_szoveg = ""
        self.lathato_items = []
        self._rendezes_mentes_hiba_jelezve = False

        # Visszavonás/mégis (lásd undo_manager.py). Ha a főablak gyermeke
        # vagyunk, annak adatbázisával közös regisztert használunk: az
        # állományba átemelés így EGY, mindkét oldalt érintő lépés, amely
        # bármelyik ablakból visszavonható. Önállóan futva saját regiszter.
        szulo_db = getattr(parent, "db", None)
        onallo = not hasattr(szulo_db, "undo_regiszter")
        regiszter = UndoRegiszter() if onallo else szulo_db.undo_regiszter
        self.undo_tarolo = DeziderataTarolo(self)
        if onallo:
            regiszter.tarolo_regisztral("deziderata", lambda: self.undo_tarolo)
        self.undo = UndoKezelo(regiszter, ["deziderata"], elsodleges=onallo)
        self.Bind(wx.EVT_CLOSE, self.on_close)

        # True, ha a deziderata.json betöltése nem sikerült (olvasási hiba,
        # ismeretlen formátum vagy érvénytelen HMAC-aláírás). Ilyenkor az
        # items üres, a lemezen viszont lehet (sérült, de megmenthető) adat,
        # ezért a szerkesztés és a mentés le van tiltva: különben az első
        # új tétel felvétele a fájl tartalmát az egyetlen új tétellel írná felül.
        self._mentes_tiltva = False

        self.statusbar = self.CreateStatusBar()

        panel = wx.Panel(self)
        vbox = wx.BoxSizer(wx.VERTICAL)

        # --- Gombok ---
        btn_box = wx.BoxSizer(wx.HORIZONTAL)

        self.btn_add = wx.Button(panel, label="Új tétel")
        self.btn_edit = wx.Button(panel, label="Szerkesztés")
        self.btn_allomany = wx.Button(panel, label="Állományba vétel")
        self.btn_delete = wx.Button(panel, label="Törlés")
        self.btn_katalogus = wx.Button(panel, label="Katalógus export")

        btn_box.Add(self.btn_add, 0, wx.ALL, 5)
        btn_box.Add(self.btn_edit, 0, wx.ALL, 5)
        btn_box.Add(self.btn_allomany, 0, wx.ALL, 5)
        btn_box.Add(self.btn_delete, 0, wx.ALL, 5)
        btn_box.Add(self.btn_katalogus, 0, wx.ALL, 5)

        # --- Élő keresősáv (a főablakéval azonos működéssel) ---
        btn_box.AddStretchSpacer(1)
        kereso_cimke = wx.StaticText(panel, label="Keresés")
        self.kereso_ctrl = wx.TextCtrl(panel, size=(220, -1), style=wx.TE_PROCESS_ENTER)
        self.kereso_ctrl.SetHint("Keresés a dezideráta-jegyzékben")
        bmp_torles = wx.ArtProvider.GetBitmap(wx.ART_UNDO, wx.ART_BUTTON, (16, 16))
        self.gomb_kereses_torles = wx.Button(panel, label="Keresés &törlése")
        self.gomb_kereses_torles.SetBitmap(bmp_torles)
        self.gomb_kereses_torles.Disable()

        btn_box.Add(kereso_cimke, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 5)
        btn_box.Add(self.kereso_ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)
        btn_box.Add(self.gomb_kereses_torles, 0, wx.ALL, 5)

        # Az aktív szűrést/keresést kijelző felirat (a főablak szuro_kijelzo-
        # jával azonos megjelenéssel), szűrés nélkül üres. A sor utolsó
        # eleme, és csak a gombok után megmaradó helyet kapja: ha a felirat
        # hosszabb, a végén "..."-ra rövidül, így soha nem szorítja ki a
        # gombokat a szűk ablakból (a teljes szöveg az elemen GetLabel-lel
        # és a súgószövegben (tooltip) olvasható).
        self.szuro_kijelzo = wx.StaticText(
            panel, label="", style=wx.ST_ELLIPSIZE_END | wx.ALIGN_RIGHT)
        szuro_font = self.szuro_kijelzo.GetFont()
        szuro_font.MakeItalic()
        self.szuro_kijelzo.SetFont(szuro_font)
        self.szuro_kijelzo.SetMinSize(wx.Size(10, -1))
        btn_box.Add(self.szuro_kijelzo, 1, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 10)

        vbox.Add(btn_box, 0, wx.EXPAND | wx.LEFT | wx.TOP, 5)

        # --- Lista (táblázat) ---
        self.list = wx.ListCtrl(panel, style=wx.LC_REPORT | wx.BORDER_SUNKEN)

        # A látható oszlopok a beállításokból jönnek (lásd
        # lathato_oszlop_kulcsok); a fejlécek felirata a
        # constants.DEZIDERATA_MEZO_DEFINICIOK-ból származik (lásd
        # _oszlopok_felepitese).
        self.lathato_kulcsok = lathato_oszlop_kulcsok(load_settings())
        self._oszlopok_felepitese()

        # Átméretezéskor a főlistához hasonlóan elosztjuk a többletszélességet
        self.list.Bind(wx.EVT_SIZE, self.on_lista_atmeretezes)

        vbox.Add(self.list, 1, wx.EXPAND | wx.ALL, 5)

        panel.SetSizer(vbox)

        # --- Menüsor ---
        menusor = DeziderataMenuBar()
        self.menusor = menusor
        self.SetMenuBar(menusor)

        # Az utoljára választott rendezés (ismeretlen/sérült érték esetén cím).
        alap_rendezes = load_settings().get("deziderata_rendezes", "cim")
        if alap_rendezes not in menusor.rendezes_elemek:
            alap_rendezes = "cim"
        self.rendezes_kulcs = alap_rendezes
        menusor.RendezesJelolese(alap_rendezes)

        # --- Események ---
        self.Bind(wx.EVT_MENU, self.on_add, menusor.uj_tetel)
        self.Bind(wx.EVT_MENU, self.on_edit, menusor.szerk)
        self.Bind(wx.EVT_MENU, self.on_atemeles_allomanyba, menusor.allomanyba)
        self.Bind(wx.EVT_MENU, self.on_delete, menusor.torles)
        self.Bind(wx.EVT_MENU, self.on_import_json, menusor.json_import)
        self.Bind(wx.EVT_MENU, self.on_export_json, menusor.json_export)
        self.Bind(wx.EVT_MENU, self.on_katalogus_export, menusor.katalogus)
        self.Bind(wx.EVT_MENU, self.on_exit, menusor.kilepes)
        self.Bind(wx.EVT_MENU, self.OnMasolas, menusor.copy)
        self.Bind(wx.EVT_MENU, self.OnMindentKijelol, menusor.select_all)
        self.Bind(wx.EVT_MENU, self.OnEgyikSemKijelol, menusor.select_none)
        self.Bind(wx.EVT_MENU, self.OnVisszavonas, menusor.undo)
        self.Bind(wx.EVT_MENU, self.OnMegis, menusor.redo)
        self.Bind(wx.EVT_MENU, self.on_kereses, menusor.find)
        self.Bind(wx.EVT_MENU, self.on_konyvtarnok_kereso, menusor.konyvtarnok_kereso_item)
        self.Bind(wx.EVT_MENU, self.on_beallitasok, menusor.beallitasok)
        self.Bind(wx.EVT_MENU, self.on_open_help, menusor.help)
        self.Bind(wx.EVT_MENU, self.on_billentyuparancsok, menusor.billentyu)

        # Menüelemek tiltása
        self.Bind(wx.EVT_UPDATE_UI, self.OnUpdateUndoUI, id=self.menusor.undo.GetId())
        self.Bind(wx.EVT_UPDATE_UI, self.OnUpdateRedoUI, id=self.menusor.redo.GetId())

        for kulcs, elem in menusor.rendezes_elemek.items():
            self.Bind(wx.EVT_MENU, lambda e, k=kulcs: self.OnRendezes(k), elem)
        for kulcs, elem in menusor.prioritas_elemek.items():
            self.Bind(wx.EVT_MENU, lambda e, k=kulcs: self.OnSzuresPrioritas(k), elem)
        for kulcs, elem in menusor.statusz_elemek.items():
            self.Bind(wx.EVT_MENU, lambda e, k=kulcs: self.OnSzuresStatusz(k), elem)

        self.Bind(wx.EVT_MENU_OPEN, self.OnMenuNyitas)

        self.btn_add.Bind(wx.EVT_BUTTON, self.on_add)
        self.btn_edit.Bind(wx.EVT_BUTTON, self.on_edit)
        self.btn_allomany.Bind(wx.EVT_BUTTON, self.on_atemeles_allomanyba)
        self.btn_delete.Bind(wx.EVT_BUTTON, self.on_delete)
        self.btn_katalogus.Bind(wx.EVT_BUTTON, self.on_katalogus_export)

        # Keresősáv: Ctrl+F a mezőre ugrik, Alt+T törli a keresést (mint a
        # főablakban). A Dezideráta menüjében a Ctrl+F már nem foglalt.
        id_kereso_fokusz = wx.NewIdRef()
        id_kereses_torles = wx.NewIdRef()
        self.SetAcceleratorTable(wx.AcceleratorTable([
            (wx.ACCEL_CTRL, ord('F'), id_kereso_fokusz),
            (wx.ACCEL_ALT, ord('T'), id_kereses_torles),
            (wx.ACCEL_ALT, ord('t'), id_kereses_torles),
        ]))
        self.Bind(wx.EVT_MENU, lambda e: self.kereso_ctrl.SetFocus(), id=id_kereso_fokusz)
        self.Bind(wx.EVT_MENU, self.OnAltTKeresesTorlese, id=id_kereses_torles)
        self.gomb_kereses_torles.Bind(wx.EVT_BUTTON, lambda e: self.kereses_torlese())
        self.kereso_ctrl.Bind(wx.EVT_TEXT, self.OnKeresoValtozas)
        self.kereso_ctrl.Bind(wx.EVT_TEXT_ENTER, self.OnKeresoEnter)
        self.kereso_ctrl.Bind(wx.EVT_KEY_DOWN, self.OnKeresoKey)

        # Gyorskeresés (gépeléssel ugrás a listában)
        self.gyors_kereses = GyorsListaKereso()

        # Dupla kattintásra és Enter-re részletes nézet
        self.list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_reszletek)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_key_down)
        self.list.Bind(wx.EVT_CHAR, self.on_char)
        self.list.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self.OnListaJobbKlikk)

        self.list.SetFocus()

        # Adatok betöltése JSON-ból
        self.load_data()

        # Téma alkalmazása
        config = apply_theme_from_settings(self)
        self.current_theme = config.get("tema", "vilagos")

        self.Centre()
        self.Show()

    def rendez_listat(self):
        """A teljes adat (self.items) cím szerinti rendezése a magyar ábécé
        szabályai alapján. Ez a háttéradat sorrendje (a fájlé is); a listában
        látszó sorrendet a választott rendezés adja (lásd _lathato_tetelek)."""
        def get_sort_key(item):
            val = item.get("cim", "")
            return magyar_rendezesi_kulcs(val)

        self.items.sort(key=get_sort_key)

    def _szures_aktiv(self):
        """Igaz, ha a Nézet > Szűrés valamelyik értéke vagy a keresősáv
        szűkíti a listát."""
        return (self.szuro_prioritas != "mind" or self.szuro_statusz != "mind"
                or bool(self.keresett_szoveg))

    def _illeszkedik_szuroknek(self, item):
        """Igaz, ha a tétel megfelel a Nézet > Szűrés aktuális beállításainak."""
        if self.szuro_prioritas != "mind":
            if item.get("priority") != SZURO_PRIORITAS_ERTEKEK.get(self.szuro_prioritas):
                return False
        if self.szuro_statusz != "mind":
            if item.get("status") != SZURO_STATUSZ_ERTEKEK.get(self.szuro_statusz):
                return False
        # Ugyanaz a közös predikátum és ugyanazok az alapbeállítások, mint a
        # főablak keresősávjánál: a teljes kifejezésnek egyben, egyetlen
        # mezőértékben kell szerepelnie (az "id" kivételével minden mezőben
        # keres). A predikátum a keresett szöveget már kisbetűsen várja.
        if self.keresett_szoveg and not szoveg_szuro_egyezik(
                item, self.keresett_szoveg.lower(), False):
            return False
        return True

    def _lathato_tetelek(self):
        """A listában látszó tételek: a szűrőknek megfelelők, a választott
        rendezés szerint (a főlistával azonos összetett kulccsal)."""
        kulcs = self.rendezes_kulcs
        tetelek = [it for it in self.items
                   if isinstance(it, dict) and self._illeszkedik_szuroknek(it)]
        tetelek.sort(key=lambda it: osszetett_rendezesi_kulcs(it, kulcs))
        return tetelek

    # --- ID ALAPÚ AZONOSÍTÁS ---

    def _biztosit_idk(self):
        return tetelek_idjainak_potlasa(self.items)

    def GetKijeloltIdk(self):
        """A kijelölt sorok tétel-id-i (a lista sorrendjében)."""
        return [self.sor_id_terkep[i] for i in osszes_kijelolt_index(self.list)
                if i in self.sor_id_terkep]

    def _id_sorindexhez(self, sorindex):
        return self.sor_id_terkep.get(sorindex)

    def _sorindex_idhoz(self, tetel_id):
        """A tétel jelenlegi sora a listában (-1, ha nincs ilyen)."""
        if tetel_id is None:
            return -1
        for sorindex, azonosito in self.sor_id_terkep.items():
            if azonosito == tetel_id:
                return sorindex
        return -1

    def _tetel_idhoz(self, tetel_id):
        if tetel_id is None:
            return None
        for item in self.items:
            if isinstance(item, dict) and item.get("id") == tetel_id:
                return item
        return None

    def _pozicio_idhoz(self, tetel_id):
        """A tétel helye a self.items listában (-1, ha nincs ilyen)."""
        for pozicio, item in enumerate(self.items):
            if isinstance(item, dict) and item.get("id") == tetel_id:
                return pozicio
        return -1

    def GetTetelByRowIndex(self, sorindex):
        """A főlista GetKonyvByRowIndex-ének megfelelője."""
        return self._tetel_idhoz(self._id_sorindexhez(sorindex))

    def _torles_idk_alapjan(self, idk):
        torlendo = set(idk)
        self.items = [
            item for item in self.items
            if not (isinstance(item, dict) and item.get("id") in torlendo)
        ]

    # --- DUPLIKÁCIÓ ELLENŐRZŐ SEGÉDFÜGGVÉNY ---

    def is_duplicate(self, candidate, exclude_idx=None, exclude_id=None):
        """Megnézi, hogy a jelölt tétel létezik-e már a listában.

        A kihagyandó (épp szerkesztett) tételt id alapján azonosítjuk
        (exclude_id). Az exclude_idx (sorindex) paramétert a meglévő
        párbeszédablakok miatt még elfogadjuk, de itt azonnal id-re
        fordítjuk."""
        if exclude_id is None and exclude_idx is not None:
            exclude_id = self._id_sorindexhez(exclude_idx)
        for item in self.items:
            if exclude_id is not None and isinstance(item, dict) and item.get("id") == exclude_id:
                continue
            if is_same_book(candidate, item):
                return True
        return False

    # --- JSON KEZELŐ FÜGGVÉNYEK ---

    def load_data(self):
        self._mentes_tiltva = False
        try:
            betoltott_adat, ervenyes = load_hmac_json(DATA_FILE)
        except Exception as e:
            logging.error(f"Hiba a dezideráta-lista ({DATA_FILE}) betöltésekor: {e}", exc_info=True)
            self._mentes_tiltva = True
            wx.MessageBox(
                f"Hiba az adatok betöltésekor: {e}\n\n"
                "A fájl védelme érdekében a dezideráta szerkesztése le van tiltva.",
                "Hiba",
                wx.OK | wx.ICON_ERROR,
            )
            self.items = []
            self.FrissitStatusBar()
            return

        if not ervenyes:
            logging.error(
                f"A dezideráta-lista ({DATA_FILE}) HMAC-aláírása érvénytelen: "
                "a fájl megsérült vagy jogosulatlanul módosították."
            )
            self._mentes_tiltva = True
            wx.MessageBox(
                "Az adatfájl integritás-ellenőrzése sikertelen: a fájl "
                "megsérülhetett, vagy valaki módosította a programon kívül.\n\n"
                "Az adatok betöltése biztonsági okból megszakadt, és a fájl "
                "védelme érdekében a dezideráta szerkesztése le van tiltva.",
                "Integritási hiba",
                wx.OK | wx.ICON_ERROR,
            )
            self.items = []
            self.FrissitStatusBar()
            return

        if not isinstance(betoltott_adat, list):
            # Érvényes aláírás, de nem tétellista: nem szabad üres listaként
            # továbbvinni, mert a következő mentés felülírná a fájlt.
            logging.error(f"A dezideráta-lista ({DATA_FILE}) tartalma nem lista.")
            self._mentes_tiltva = True
            wx.MessageBox(
                "Az adatfájl tartalma nem tételek listája, ezért a fájl védelme "
                "érdekében a dezideráta szerkesztése le van tiltva.",
                "Hiba",
                wx.OK | wx.ICON_ERROR,
            )
            self.items = []
            self.FrissitStatusBar()
            return

        self.items = betoltott_adat
        # Régi (angol kulcsú) tételek átalakítása; a fájlba a következő mentéskor kerül.
        deziderata_regi_kulcsok_atalakitasa(self.items)

        # Lista frissítése a GUI-ban
        self.refresh_list()

    def _szerkesztes_engedelyezett(self):
        """False-t ad (és tájékoztat), ha a betöltés sikertelen volt, ezért a
        módosítás nem engedhető meg - lásd _mentes_tiltva."""
        if not self._mentes_tiltva:
            return True
        wx.MessageBox(
            "A dezideráta-jegyzék betöltése nem sikerült, ezért a szerkesztése "
            "le van tiltva: a program nem írja felül a meglévő (esetleg sérült) fájlt.\nKérjük, távolítsa el a meglévő JSON fájlt a program mappájából, és próbálja újra!\n\n"
            f"Fájl: {DATA_FILE}\n\n"
            "Ha a fájl sérült, állítsa vissza egy biztonsági másolatból, vagy "
            "nevezze át (pl. deziderata_serult.json), majd nyissa meg újra a "
            "Dezideráta-kezelőt.",
            "Szerkesztés letiltva",
            wx.OK | wx.ICON_WARNING,
            self,
        )
        return False

    def save_data(self):
        # Védőháló: a hívók (on_add stb.) már az elején ellenőrzik, de egy
        # betöltési hiba után semmiképp sem írhatjuk felül a fájlt.
        if self._mentes_tiltva:
            logging.error("A dezideráta mentése letiltva (sikertelen betöltés után).")
            return False
        # Régi (id nélküli) tételeknél az id itt kerül véglegesen a fájlba.
        self._biztosit_idk()
        if not save_hmac_json(DATA_FILE, self.items):
            wx.MessageBox(
                "Hiba az adatok mentésekor.",
                "Hiba",
                wx.OK | wx.ICON_ERROR,
            )
            return False

        # Ha a "KönyvTárnok kereső" ablak nyitva van, a találatai között
        # szereplő "Deziderátában" jelzések a most mentett változás miatt
        # elavulhattak (új tétel, törlés, szerkesztés, átemelés az
        # állományba) - ezért értesítjük a főablakon keresztül.
        szulo = self.GetParent()
        if szulo is not None and hasattr(szulo, "frissit_kereso_statuszokat"):
            szulo.frissit_kereso_statuszokat()
        return True

    def FrissitStatusBar(self):
        """Frissíti a status bar szövegét az elemek száma alapján."""
        if self._mentes_tiltva:
            self.statusbar.SetStatusText(
                "A dezideráta nem tölthető be, a szerkesztés le van tiltva."
            )
            return
        db_szam = self.list.GetItemCount()
        if self._szures_aktiv():
            # Aktív szűrésnél a főablakkal azonos felirat: a szűrt és az
            # összes darabszám együtt.
            self.statusbar.SetStatusText(
                f"Találatok száma: {db_szam} a {len(self.items)} kötetből."
            )
        else:
            self.statusbar.SetStatusText(f"Dezideráta tételeinek száma: {db_szam}.")
        self._szuro_cimke_frissitese(db_szam)

    def _szuro_cimke_frissitese(self, db_szam):
        """A szűrő-felirat (főablak: szuro_kijelzo) beállítása az aktív
        Nézet > Szűrés értékek szerint; szűrés nélkül üres."""
        cimke = getattr(self, "szuro_kijelzo", None)
        if cimke is None:
            return
        szoveg = ""
        if self._szures_aktiv():
            reszek = []
            if self.keresett_szoveg:
                reszek.append(f"Keresés = '{self.keresett_szoveg}'")
            if self.szuro_prioritas != "mind":
                reszek.append(
                    f"Prioritás = '{SZURO_PRIORITAS_ERTEKEK.get(self.szuro_prioritas, self.szuro_prioritas)}'"
                )
            if self.szuro_statusz != "mind":
                reszek.append(
                    f"Státusz = '{SZURO_STATUSZ_ERTEKEK.get(self.szuro_statusz, self.szuro_statusz)}'"
                )
            szoveg = f"Szűrés: {', '.join(reszek)} ({db_szam} találat)"
        if cimke.GetLabel() != szoveg:
            cimke.SetLabel(szoveg)
            cimke.SetToolTip(szoveg)  # üres szövegnél megszünteti a súgószöveget
            cimke.GetParent().Layout()

    def OnMasolas(self, event=None):
        """Szerkesztés > Másolás (Ctrl+C): a kijelölt tételek a vágólapra.

        Soronként egy sor, az oszlopok tabulátorral elválasztva (minden
        oszlop látható ebben a listában).
        """
        fokusz = self._szovegmezo_fokusz()
        if fokusz is not None:
            # Keresőmezőben a mező saját szövegét másoljuk, nem a lista sorait.
            if fokusz.CanCopy():
                fokusz.Copy()
            return

        indexek = sorted(osszes_kijelolt_index(self.list))
        if not indexek:
            return

        oszlopok_szama = self.list.GetColumnCount()
        sorok = []
        for sor_idx in indexek:
            cellak = [
                " ".join(self.list.GetItemText(sor_idx, col).split())
                for col in range(oszlopok_szama)
            ]
            sorok.append("\t".join(cellak))

        if not masolas_vagolapra_szoveg("\n".join(sorok)):
            wx.MessageBox("Nem sikerült megnyitni a vágólapot.", "Hiba", wx.OK | wx.ICON_ERROR)
            return
        self.statusbar.SetStatusText(f"{len(indexek)} tétel a vágólapra másolva.")

    def OnMindentKijelol(self, event=None):
        fokusz = self._szovegmezo_fokusz()
        if fokusz is not None:
            fokusz.SelectAll()
            return
        for i in range(self.list.GetItemCount()):
            self.list.Select(i, True)

    def OnEgyikSemKijelol(self, event=None):
        """Szerkesztés > Kijelölés > Egyik sem (Ctrl+Shift+A).

        Egyetlen hívással (-1 = minden elem) szünteti meg a kijelölést; a
        fókusz a helyén marad. Keresőmezőben a mező szövegkijelölését
        szünteti meg (a kurzor a helyén marad).
        """
        fokusz = self._szovegmezo_fokusz()
        if fokusz is not None:
            pont = fokusz.GetInsertionPoint()
            fokusz.SetSelection(pont, pont)
            return
        if self.list.GetItemCount() == 0 or self.list.GetSelectedItemCount() == 0:
            self.statusbar.SetStatusText("Nincs kijelölt tétel.")
            return
        self.list.SetItemState(-1, 0, wx.LIST_STATE_SELECTED)
        self.statusbar.SetStatusText("Kijelölés megszüntetve.")

    # --- VISSZAVONÁS / MÉGIS ---

    def on_close(self, event):
        # A saját vermek elvesznek; a főablakkal közös (kapcsolt) lépések a
        # főablak vermében megmaradnak, és zárt ablaknál a fájlra alkalmazódnak.
        self.undo.bezar()
        event.Skip()

    def OnMenuNyitas(self, event):
        frissit_undo_menu(self.menusor.undo, self.menusor.redo, self.undo,
                          self.FindFocus())
        # A Nézet menü rádiócsoportjai mindig a valódi állapotot mutassák.
        self.menusor.RendezesJelolese(self.rendezes_kulcs)
        self.menusor.PrioritasJelolese(self.szuro_prioritas)
        self.menusor.StatuszJelolese(self.szuro_statusz)
        event.Skip()

    def OnVisszavonas(self, event=None):
        self._visszavonas_vagy_megis(ismet=False)

    def OnMegis(self, event=None):
        self._visszavonas_vagy_megis(ismet=True)

    def _visszavonas_vagy_megis(self, ismet):
        # A menü Ctrl+Z / Ctrl+Y gyorsbillentyűje a beviteli mezőtől is
        # elveszi a billentyűt: a keresőmezőben a mező saját szövegét vonjuk
        # vissza, nem a jegyzéken végzett műveletet.
        if szovegmezo_visszavonas(self.FindFocus(), ismet):
            return
        if not self._szerkesztes_engedelyezett():
            return
        if not undo_lepes(self.undo, ismet, self, self.statusbar.SetStatusText):
            self.list.SetFocus()

    # Visszavonás/mégis után a lista a korábbi helyén marad (fókusz,
    # kijelölés, görgetés), mint a főablakban. True esetén ehelyett a
    # visszavont/újraalkalmazott tételek kerülnek kijelölésre és fókuszba.
    UNDO_UTAN_ERINTETT_KIJELOLESE = False

    def _kijelol_idk(self, idk, ablak_fokusz=True):
        """A megadott id-jű tételek kijelölése (az elsőre fókuszálva).
        ablak_fokusz=False esetén a lista nem kapja meg az ablak-fókuszt
        (pl. ha az átemelést másik ablakból indították)."""
        indexek = [self._sorindex_idhoz(i) for i in idk]
        indexek = [i for i in indexek if i != -1]
        for i in indexek:
            self.list.Select(i)
        if indexek:
            self.list.Focus(indexek[0])
            self.list.EnsureVisible(indexek[0])
        if ablak_fokusz:
            self.list.SetFocus()

    def _lista_helyzet_megtartasa(self, erintett_idk=None):
        """Context manager: a blokkban a lista újraépíthető (refresh_list),
        a fókusz, a kijelölés és a görgetés utána visszaáll. A refresh_list
        maga fagyaszt, ezért itt fagyaszt=False (lásd
        konyv_lista.lista_helyzet_megtartasa)."""
        return lista_helyzet_megtartasa(
            self.list, self.sor_id_terkep, erintett_idk, fagyaszt=False)

    def _celszelessegek(self):
        alapok = [LISTA_OSZLOP_ADATOK[k][0] for k in self.lathato_kulcsok]
        sulyok = [LISTA_OSZLOP_ADATOK[k][1] for k in self.lathato_kulcsok]
        return szamol_celok(alapok, sulyok, hasznalhato_szelesseg(self.list))

    def _oszlopok_felepitese(self):
        """A lista oszlopainak (újra)építése a self.lathato_kulcsok alapján.
        A fejléceket a constants.DEZIDERATA_MEZO_DEFINICIOK feliratkészletéből
        származtatjuk (a végi kettőspontot levágva), ahelyett hogy itt egy
        második, kézzel karbantartott listát tartanánk ugyanezekre a
        feliratokra. Az oszlopok eleve a (közelítőleg) végleges szélességgel
        jönnek létre, így nem kell utólag SetColumnWidth-et hívni."""
        mezo_feliratok = dict(DEZIDERATA_MEZO_DEFINICIOK)
        self.list.DeleteAllColumns()
        for idx, (kulcs, szelesseg) in enumerate(
                zip(self.lathato_kulcsok, self._celszelessegek())):
            self.list.InsertColumn(
                idx, mezo_feliratok[kulcs].rstrip(":"), width=szelesseg)

    def oszlopok_ujraepitese(self, config=None):
        """A látható oszlopok újraolvasása a beállításokból és a lista
        újraépítése (a fókusz, a kijelölés és a görgetés megmarad). A főablak
        hívja a Beállítások mentése után, ha a Dezideráta-kezelő nyitva van."""
        if config is None:
            config = load_settings()
        uj_kulcsok = lathato_oszlop_kulcsok(config)
        if uj_kulcsok == self.lathato_kulcsok:
            return
        with self._lista_helyzet_megtartasa():
            self.lathato_kulcsok = uj_kulcsok
            self._oszlopok_felepitese()
            self.refresh_list()

    def on_lista_atmeretezes(self, event):
        event.Skip()
        # Az egy eseményciklusban érkező több átméretezési eseményt egyetlen
        # igazításra vonjuk össze.
        if not self._igazitas_fuggoben:
            self._igazitas_fuggoben = True
            wx.CallAfter(self._kesleltetett_igazitas)

    def _kesleltetett_igazitas(self):
        self._igazitas_fuggoben = False
        if self:  # az ablak közben megsemmisülhetett
            self.IgazitOszlopSzelesseg()

    def IgazitOszlopSzelesseg(self):
        """Az oszlopok alap szélességéhez hozzáadja a lista szélességéből
        megmaradó helyet az oszlopok súlyának arányában (a főlista
        KonyvListaCtrl.IgazitOszlopSzelesseg-ével azonos módon). Csak azokat
        az oszlopokat állítja át, amelyek szélessége érdemben eltér a
        kívántól (lásd oszlop_szelesseg.igazit). Ha a lista nem elég széles
        az alap szélességekhez, azok maradnak, és a lista vízszintesen
        görgethető."""
        igazit(self.list, self._celszelessegek())

    def refresh_list(self):
        """Frissíti a ListCtrl elemét: a teljes adatból (self.items) felépíti a
        látható nézetet (szűrés és a választott rendezés), és kirajzolja."""
        self._biztosit_idk()
        self.rendez_listat()
        self.lathato_items = self._lathato_tetelek()
        self.sor_id_terkep.clear()
        self.sor_id_terkep.update(
            (idx, item.get("id")) for idx, item in enumerate(self.lathato_items)
        )
        # Freeze/Thaw: a sorok beszúrása közben nincs közbenső újrarajzolás.
        self.list.Freeze()
        try:
            self.list.DeleteAllItems()
            for item in self.lathato_items:
                ertekek = [lista_ertek(item, k) for k in self.lathato_kulcsok]
                index = self.list.InsertItem(self.list.GetItemCount(), ertekek[0])
                for oszlop, ertek in enumerate(ertekek[1:], start=1):
                    self.list.SetItem(index, oszlop, ertek)
        finally:
            self.list.Thaw()

        # A görgetősáv megjelenése/eltűnése a hasznos szélességet módosíthatja
        self.IgazitOszlopSzelesseg()
        self.FrissitStatusBar()

    # --- ÉLŐ KERESŐSÁV ---

    def _szovegmezo_fokusz(self):
        """A fókuszban lévő szövegmező, vagy None. A menü gyorsbillentyűi
        (Ctrl+C, Ctrl+A, Delete stb.) a szövegmezőtől is elveszik a
        billentyűt, ezért ilyenkor a mező saját műveletét kell elvégezni."""
        fokusz = self.FindFocus()
        if isinstance(fokusz, (wx.TextCtrl, wx.SearchCtrl)):
            return fokusz
        return None

    def OnKeresoValtozas(self, event):
        self._kereses_beallitasa(self.kereso_ctrl.GetValue())

    def _kereses_beallitasa(self, szoveg):
        """Beállítja a keresett szöveget, és ha az érdemben változott, újraépíti
        a listát (fókusz, kijelölés és görgetés megtartásával)."""
        szoveg = szoveg.strip()
        if szoveg == self.keresett_szoveg:
            return
        self.keresett_szoveg = szoveg
        self.gomb_kereses_torles.Enable(bool(szoveg))
        self._nezet_frissitese()

    def OnKeresoEnter(self, event):
        # Enterre a lista kapja a fókuszt; ha nincs kijelölt sor, az elsőt
        # jelöljük ki (mint a főablakban).
        if self.list.GetItemCount() > 0 and not osszes_kijelolt_index(self.list):
            self.select_and_focus(0)
        else:
            self.list.SetFocus()

    def OnKeresoKey(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE and self.kereso_ctrl.GetValue():
            self.kereses_torlese(fokusz_a_listara=False)
        else:
            event.Skip()

    def kereses_torlese(self, fokusz_a_listara=True):
        """Törli a keresősáv szövegét (csak azt: a Nézet > Szűrés értékei
        érintetlenek maradnak, azokat a menü "Összes" elemei állítják vissza)."""
        if self.kereso_ctrl.GetValue():
            self.kereso_ctrl.ChangeValue("")
        self._kereses_beallitasa("")
        if fokusz_a_listara:
            # A letiltódó gomb ne tartsa magánál a fókuszt.
            self.list.SetFocus()

    def OnAltTKeresesTorlese(self, event=None):
        if self.gomb_kereses_torles.IsEnabled():
            self.kereses_torlese()

    # --- NÉZET: RENDEZÉS ÉS SZŰRÉS ---

    def _nezet_frissitese(self):
        """A lista újraépítése a fókusz, a kijelölés és a görgetés megtartásával."""
        with self._lista_helyzet_megtartasa():
            self.refresh_list()

    def OnRendezes(self, mezo_kulcs):
        self.rendezes_kulcs = mezo_kulcs
        self._nezet_frissitese()
        # A választott rendezés megmarad a következő indításra is.
        if not beallitas_mentese("deziderata_rendezes", mezo_kulcs):
            if not self._rendezes_mentes_hiba_jelezve:
                self._rendezes_mentes_hiba_jelezve = True
                wx.MessageBox(
                    "A rendezés mentése nem sikerült, ezért a program újraindítás után "
                    "az előző rendezéssel nyílik meg.",
                    "Mentési hiba", wx.OK | wx.ICON_WARNING, self,
                )

    def OnSzuresPrioritas(self, kulcs):
        self.szuro_prioritas = kulcs
        self._nezet_frissitese()

    def OnSzuresStatusz(self, kulcs):
        self.szuro_statusz = kulcs
        self._nezet_frissitese()

    def _rejtett_tetel_jelzese(self):
        wx.MessageBox(
            "A tétel mentésre került, de az aktív szűrés vagy keresés miatt jelenleg "
            "nem látható a listában. A keresést a Keresés törlése gombbal (Alt+T), "
            "a szűrést a Nézet > Szűrés menüben állíthatja át.",
            "Szűrés aktív", wx.OK | wx.ICON_INFORMATION, self,
        )

    # --- ESEMÉNYKEZELŐK ---

    def _MegjelenitPopUpMenut(self):
        indexek = osszes_kijelolt_index(self.list)
        if not indexek:
            return

        popup_menu = wx.Menu()
        megtekint_item = popup_menu.Append(wx.ID_ANY, "Tétel részletei")
        szerkeszt_item = popup_menu.Append(wx.ID_ANY, "Tétel szerkesztése")
        popup_menu.AppendSeparator()
        torol_item = popup_menu.Append(wx.ID_ANY, f"Kijelölt tételek eltávolítása ({len(indexek)} db)")

        self.Bind(wx.EVT_MENU, self.on_reszletek, megtekint_item)
        self.Bind(wx.EVT_MENU, self.on_edit, szerkeszt_item)
        self.Bind(wx.EVT_MENU, self.on_delete, torol_item)

        self.PopupMenu(popup_menu)
        popup_menu.Destroy()

    def OnListaJobbKlikk(self, event):
        idx = event.GetIndex()
        if idx not in osszes_kijelolt_index(self.list):
            self.list.Select(idx)
        self._MegjelenitPopUpMenut()

    def on_reszletek(self, event):
        """Megnyitja a kijelölt tétel részletes adatlapját."""
        selected_idx = self.list.GetFirstSelected()
        if selected_idx == -1:
            wx.MessageBox(
                "Kérjük, válasszon ki egy tételt a listából!",
                "Nincs kijelölés",
                wx.OK | wx.ICON_INFORMATION
            )
            return

        selected_data = self.GetTetelByRowIndex(selected_idx)
        if selected_data is None:
            return
        dlg = DeziderataReszletekDialog(self, item_data=selected_data, index=selected_idx)
        dlg.ShowModal()
        dlg.Destroy()
        self.list.SetFocus()

    def tetel_modositasa(self, szerkesztett_id, updated_data, eredeti_sorindex=None):
        """Egy tétel adatainak lecserélése id alapján, mentés, újrarajzolás és
        a tétel újrakijelölése. A Deziderata.on_edit és a
        DeziderataReszletekDialog "Szerkesztés" gombja is ezt hívja, hogy a
        két útvonal viselkedése ne térjen el. True, ha a csere megtörtént."""
        if not self._szerkesztes_engedelyezett():
            return False
        pozicio = self._pozicio_idhoz(szerkesztett_id)
        if pozicio == -1:
            wx.MessageBox(
                "A szerkesztett tétel közben megváltozott vagy eltűnt a "
                "jegyzékből, ezért a módosítás nem menthető.",
                "Hiba", wx.OK | wx.ICON_ERROR, self,
            )
            return False
        # A párbeszédablak get_data()-ja nem adja vissza az id-t (és az
        # esetleges ismeretlen mezőket sem): a tétel azonosítóját megőrizzük.
        updated_data["id"] = szerkesztett_id
        with self.undo.muvelet("tétel módosítása"):
            self.items[pozicio] = updated_data
            self.save_data()
            self.refresh_list()

        target_idx = self._sorindex_idhoz(szerkesztett_id)
        rejtett = target_idx == -1 and self._szures_aktiv()
        if (target_idx == -1 and eredeti_sorindex is not None
                and self.list.GetItemCount() > 0):
            target_idx = min(eredeti_sorindex, self.list.GetItemCount() - 1)
        self.select_and_focus(target_idx)
        if rejtett:
            self._rejtett_tetel_jelzese()
        return True

    def tetelek_felvetele(self, uj_tetelek):
        """Új tételek felvétele kívülről (KönyvTárnok-kereső) a MEGNYITOTT
        ablak memóriabeli listájába: duplikátum-szűrés, id-k kiosztása,
        mentés és frissítés. Visszatérés: (sikeres, visszautasitott), vagy
        None, ha a szerkesztés le van tiltva / a mentés nem sikerült (utóbbi
        esetben a memóriabeli lista a művelet előtti állapotra áll vissza)."""
        if not self._szerkesztes_engedelyezett():
            return None
        with self.undo.muvelet("átemelés a deziderátába"):
            sikeres, visszautasitott, felvett = deziderata_tetelek_hozzaadasa(
                self.items, uj_tetelek
            )
            if sikeres:
                if not self.save_data():
                    self._torles_idk_alapjan([t["id"] for t in felvett])
                    self.refresh_list()
                    return None
                self.refresh_list()
        if felvett:
            # A felvett tételek kijelölése, az első fókuszba hozása. Az
            # ablak-fókuszt nem vesszük el a (másik ablakban dolgozó) kereső
            # elől.
            self._kijelol_idk([t["id"] for t in felvett], ablak_fokusz=False)
            if self._szures_aktiv():
                lathato_idk = set(self.sor_id_terkep.values())
                rejtett = sum(1 for t in felvett if t["id"] not in lathato_idk)
                if rejtett:
                    self.statusbar.SetStatusText(
                        f"{rejtett} új tétel az aktív szűrés vagy keresés miatt nem látható a listában."
                    )
        return sikeres, visszautasitott

    def on_kereses(self, event=None):
        """Megnyitja a közös keresőablakot."""
        from kereso import KeresoDialog
        dlg = KeresoDialog(self)
        dlg.ShowModal()
        dlg.Destroy()

    def on_add(self, event):
        if not self._szerkesztes_engedelyezett():
            return
        dlg = AddItemDialog(self)
        if dlg.ShowModal() == wx.ID_OK:
            data = dlg.get_data()
            data["id"] = uj_tetel_id()
            with self.undo.muvelet("új tétel felvétele"):
                self.items.append(data)
                self.save_data()
                self.refresh_list()
            target_idx = self._sorindex_idhoz(data["id"])

            if target_idx != -1:
                self.select_and_focus(target_idx)
            elif self._szures_aktiv():
                self._rejtett_tetel_jelzese()
        dlg.Destroy()
        # Mégse / Escape esetén a fókusz különben a gombon maradna.
        self.list.SetFocus()

    def on_edit(self, event):
        if not self._szerkesztes_engedelyezett():
            return
        selected_idx = self.list.GetFirstSelected()
        if selected_idx == -1:
            wx.MessageBox(
                "Kérlek, válassz ki egy tételt a szerkesztéshez!",
                "Nincs kijelölve tétel",
                wx.OK | wx.ICON_INFORMATION
            )
            return

        selected_data = self.GetTetelByRowIndex(selected_idx)
        if selected_data is None:
            return
        szerkesztett_id = selected_data.get("id")
        dlg = EditItemDialog(self, selected_data, index=selected_idx)
        if dlg.ShowModal() == wx.ID_OK:
            self.tetel_modositasa(szerkesztett_id, dlg.get_data(),
                                  eredeti_sorindex=selected_idx)

        dlg.Destroy()
        # Mégse / Escape esetén a fókusz különben a gombon maradna.
        self.list.SetFocus()

    def tetelek_torlese(self, idk):
        """A megadott azonosítójú tételek törlése, mentéssel, újrarajzolással és
        visszavonási lépéssel - megerősítés nélkül (azt a hívó kéri). A
        Törlés menüpont és a "Keresés a gyűjteményekben" ablak is ezt hívja.
        True, ha a törlés megtörtént."""
        if not self._szerkesztes_engedelyezett():
            return False
        idk = [i for i in idk if i]
        if not idk:
            return False
        with self.undo.muvelet(f"{len(idk)} tétel törlése" if len(idk) > 1 else "tétel törlése"):
            self._torles_idk_alapjan(idk)
            self.save_data()
            self.refresh_list()
        return True

    def on_delete(self, event):
        """Kijelölt tétel(ek) törlése (tömeges törlés támogatásával)."""
        fokusz = self._szovegmezo_fokusz()
        if fokusz is not None:
            # A menü Delete gyorsbillentyűje a keresőmezőtől is elveheti a
            # billentyűt, ezért ott a mező saját karaktertörlését végezzük,
            # nem a tételek törlését (lásd a főablak OnKonyvTorles-ét).
            tol, ig = fokusz.GetSelection()
            if tol != ig:
                fokusz.Remove(tol, ig)
            else:
                pont = fokusz.GetInsertionPoint()
                if pont < fokusz.GetLastPosition():
                    fokusz.Remove(pont, pont + 1)
            return
        if not self._szerkesztes_engedelyezett():
            return
        selected_indices = osszes_kijelolt_index(self.list)
        selected_ids = self.GetKijeloltIdk()

        if not selected_indices:
            wx.MessageBox(
                "Kérlek, válassz ki legalább egy tételt a törléshez!",
                "Nincs kijelölve tétel",
                wx.OK | wx.ICON_INFORMATION,
            )
            return

        db = len(selected_indices)
        uzenet = (
            f"Biztosan törölni szeretné a kijelölt {db} db tételt?"
            if db > 1
            else "Biztosan törölni szeretné a kijelölt tételt?"
        )

        confirm = wx.MessageBox(
            uzenet,
            "Törlés megerősítése",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION
        )

        if confirm == wx.YES:
            self.tetelek_torlese(selected_ids)
            osszesen = self.list.GetItemCount()
            if osszesen > 0:
                uj_idx = min(selected_indices[0], osszesen - 1)
                self.select_and_focus(uj_idx)
            else:
                self.list.SetFocus()

    def on_export_json(self, event):
        # Betöltési hiba után az items üres, a lemezen lévő adat nem: az
        # exportált fájl félrevezető lenne, ezért ilyenkor nem exportálunk.
        if not self._szerkesztes_engedelyezett():
            return
        if not self.items:
            wx.MessageBox(
                "A dezideráta-jegyzék üres, ezért nincs mit exportálni.",
                "Üres jegyzék",
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
            return
        config = load_settings()
        default_dir = config.get("last_deziderata_dir", "")

        fileDialog = wx.FileDialog(
            self,
            message="Jegyzék exportálása nyers JSON fájlba",
            defaultDir=default_dir,
            defaultFile="deziderata.json",
            wildcard="JSON fájlok (*.json)|*.json",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )

        if fileDialog.ShowModal() == wx.ID_OK:
            pathname = fileDialog.GetPath()
            config["last_deziderata_dir"] = os.path.dirname(pathname)
            save_settings(config)
            try:
                with open(pathname, "w", encoding="utf-8") as f:
                    json.dump(self.items, f, ensure_ascii=False, indent=4)
                    f.flush()  # Biztosítja, hogy az adatok azonnal kiírásra kerüljenek lemezre
                wx.MessageBox("Az adatok sikeresen exportálva!", "Siker", wx.OK | wx.ICON_INFORMATION)
            except Exception as e:
                wx.MessageBox(f"Hiba történt az exportálás során: {e}", "Hiba", wx.OK | wx.ICON_ERROR)
        
        fileDialog.Destroy()

    def on_import_json(self, event):
        if not self._szerkesztes_engedelyezett():
            return
        importalt_adatok = json_lista_betoltese(
            self, "last_deziderata_dir", "Jegyzék betöltése")
        if importalt_adatok is None:
            return

        deziderata_mezok = [k for k, _ in DEZIDERATA_MEZO_DEFINICIOK]
        deziderata_cimkek = {k: felirat.rstrip(":") for k, felirat in DEZIDERATA_MEZO_DEFINICIOK}

        uj_tetelek, kiegeszitheto_tetelek, kihagyott_duplum_db, ervenytelen_db = elemez_json_import(
            importalt_adatok,
            self.items,
            mezok=deziderata_mezok,
            mezocimkek=deziderata_cimkek,
            regikulcsok_atalakitasa=True,
        )

        valasztas = json_import_valasztas(
            self, uj_tetelek, kiegeszitheto_tetelek, kihagyott_duplum_db,
            "A kiválasztott fájl nem tartalmaz importálható új vagy kiegészíthető tételt.",
            cim="Dezideráta-tételek kiválasztása JSON importáláshoz",
            fejlec="Válassza ki az importálandó új tételeket és a kiegészítendő köteteket:",
            muvelet_uj="Új tétel",
        )
        if valasztas is None:
            return
        kivalasztott_ujak = valasztas.uj_tetelek
        kivalasztott_kiegeszitesek = valasztas.kiegeszitesek
        osszes_kihagyva = valasztas.osszes_kihagyva

        hozzaadva = 0
        kiegeszitve = 0

        try:
            with self.undo.muvelet("JSON importálás"):
                # 1. Új tételek hozzáadása
                for ujtétel in kivalasztott_ujak:
                    tetel = dict(ujtétel)
                    tetel["id"] = uj_tetel_id()
                    for alapkulcs, alapertek in DEZIDERATA_ALAPERTEKEK.items():
                        if not tetel.get(alapkulcs):
                            tetel[alapkulcs] = alapertek
                    self.items.append(tetel)
                    hozzaadva += 1

                # 2. Meglévő tételek kiegészítése a hiányzó adatokkal
                for elem in kivalasztott_kiegeszitesek:
                    meglevo = elem["meglevo"]
                    potolhato = elem["potolhato"]
                    meglevo.update(potolhato)
                    kiegeszitve += 1

                if not self.save_data():
                    raise Exception("Nem sikerült elmenteni a dezideráta adatait.")
        except Exception as e:
            logging.error(f"Hiba történt a dezideráta importálásakor: {e}", exc_info=True)
            wx.MessageBox(f"Hiba történt az importálás során:\n{e}", "Hiba", wx.OK | wx.ICON_ERROR, self)
            return

        self.refresh_list()

        uzenet_sorok = ["Importálás befejeződött!\n"]
        if hozzaadva > 0:
            uzenet_sorok.append(f"Új tétel hozzáadva: {hozzaadva} db")
        if kiegeszitve > 0:
            uzenet_sorok.append(f"Meglévő tétel hiányzó adatai pótolva: {kiegeszitve} db")
        if osszes_kihagyva > 0:
            uzenet_sorok.append(f"Kihagyva (duplikátum vagy nem kijelölt): {osszes_kihagyva} db")

        wx.MessageBox("\n".join(uzenet_sorok), "Siker", wx.OK | wx.ICON_INFORMATION, self)

    def on_katalogus_export(self, event):
        """A listában látható tételek exportálása katalóguslapként (PDF), a
        főablakhoz hasonlóan: a szűrt (kereséssel szűkített) és rendezett nézet, csak a látható
        oszlopokkal. Csak olvas, ezért betöltési hiba után sem kell letiltani."""
        kulcsok = list(self.lathato_kulcsok)
        sorok = [{k: lista_ertek(it, k) for k in kulcsok}
                 for it in self.lathato_items]
        katalogus_mentese(self, sorok, kulcsok,
                          defs=katalogus_oszlop_definiciok(),
                          cim_szoveg="Dezideráta-lap",
                          alap_fajlnev="dezideratalap.pdf")

    def on_exit(self, event):
        self.Close()

    def on_atemeles_allomanyba(self, event=None):
        if not self._szerkesztes_engedelyezett():
            return
        if not self.GetParent() or not hasattr(self.GetParent(), "db"):
            wx.MessageBox(
                "Az átemelés nem lehetséges, mert a Dezideráta-kezelő önállóan fut!",
                "Hiba",
                wx.OK | wx.ICON_ERROR,
            )
            return
        # A főállomány betöltési hiba utáni védelme (lásd data_manager.
        # allomany_szerkesztheto): ilyenkor nem emelhetünk át az állományba.
        if not allomany_szerkesztheto(self.GetParent().db, self):
            return

        kijelolt_indexek = osszes_kijelolt_index(self.list)
        kijelolt_idk = self.GetKijeloltIdk()

        if not kijelolt_indexek:
            wx.MessageBox(
                "Nincs kijelölve egyetlen elem sem!",
                "Figyelmeztetés",
                wx.OK | wx.ICON_WARNING,
            )
            return

        db = len(kijelolt_indexek)
        if not kerj_tomeges_atemeles_megerositest(self, db, "tételt", "az állományba"):
            return

        # Az átemelés után a fókusz erre a sorra kerül (lásd
        # _fokusz_atemeles_utan), vagyis az átemelt tételek utáni következőre.
        elso_kijelolt_index = min(kijelolt_indexek)

        parent_frame = self.GetParent()

        # Az allomany_rekord_dezideratabol fehérlistás: id nélküli rekordot ad,
        # az állomány a felvételkor (uj_konyv_hozzaadasa) maga ad neki id-t,
        # amit a kapott dictbe vissza is ír - ezt használjuk lent.
        konyv_adatok = [
            allomany_rekord_dezideratabol(self._tetel_idhoz(tetel_id))
            for tetel_id in kijelolt_idk
        ]

        # A lista frissítését a főablak szűrés-megőrző segédmetódusára
        # bízzuk (ugyanaz, mint kézi felvitelnél, JSON importnál vagy a
        # KönyvTárnok-kereső átemelésénél), hogy egy esetlegesen aktív
        # szűrés/keresés ne sérüljön az átemelés után - egy sima
        # FeltoltLista() ugyanis figyelmen kívül hagyná az aktív szűrést, és
        # megtévesztő állapotot hagyna maga után (a szűrő-felirat és a
        # "Szűrés törlése" gomb aktív maradna, miközben a teljes, szűretlen
        # lista jelenne meg).
        def _frissites(uj_konyv_objektumok):
            if hasattr(parent_frame, "_uj_konyvek_utani_frissites"):
                parent_frame._uj_konyvek_utani_frissites(
                    uj_konyv_objektumok, fokusz_az_ujra=True
                )
            elif hasattr(parent_frame, "lista"):
                parent_frame.lista.FeltoltLista()
                if hasattr(parent_frame, "FrissitStatusBar"):
                    parent_frame.FrissitStatusBar()

        # A tényleges felvételi ciklust a data_manager.konyvek_tomeges_felvetele
        # közös segédfüggvénye végzi (ugyanaz, mint a KönyvTárnok-kereső
        # "Felvétel az állományba" műveleténél). Ha a mentés (lemezre írás)
        # meghiúsul, a data_manager.MentesiHiba kivételt kapjuk - ezt
        # szándékosan külön kezeljük, hogy ne keveredjen össze a
        # duplikátum miatti elutasítással (lásd data_manager.MentesiHiba).
        # Az átemelés EGY, kapcsolt visszavonási lépés: a könyvek felvétele
        # az állományban ÉS a tételek törlése innen. Bármelyik ablakból
        # visszavonva mindkét oldal visszaáll (lásd undo_manager.py).
        # A felvételi ciklus eredménye; None, amíg a ciklus le nem futott.
        sikeres = None
        with self.undo.muvelet("átemelés az állományba", ["allomany", "deziderata"]):
            try:
                # Kötegelt mentés: az állományjegyzék a teljes átemelés után
                # EGYSZER íródik ki (korábban minden könyv után újra, teljes
                # egészében), ez volt az ablak megfagyásának fő oka.
                with parent_frame.db.kotegelt_mentes():
                    sikeres, visszautasitott, sikeres_relativ_indexek, _ = konyvek_tomeges_felvetele(
                        parent_frame.db, konyv_adatok, utani_frissites_fv=_frissites
                    )
            except MentesiHiba as e:
                # A felvételi ciklus a kötegelt mentés alatt lefutott, de a záró
                # lemezre írás nem sikerült. Egyszer újrapróbáljuk. Ha ez sem
                # megy (vagy a hiba a ciklusban keletkezett), a dezideráta-
                # tételekhez NEM nyúlunk: különben a tételek az állományból
                # (ami nem került lemezre) és a deziderátából is eltűnnének
                # újraindítás után. A főlista a _frissites miatt már mutatja
                # az új könyveket, ezért erről a felhasználót is tájékoztatjuk.
                ujra_sikerult = False
                if sikeres is not None:
                    try:
                        ujra_sikerult = bool(parent_frame.db.AdatokMentese())
                    except Exception:
                        ujra_sikerult = False
                if not ujra_sikerult:
                    wx.MessageBox(
                        f"Hiba történt az állományjegyzék mentése közben:\n{e}\n\n"
                        "Az átemelés NEM fejeződött be: a kijelölt tételek a "
                        "dezideráta-jegyzékben megmaradtak. A könyvek az állomány "
                        "listájában még látszhatnak, de a lemezre nem kerültek "
                        "ki. Hárítsa el a hiba okát (pl. írásvédelem, megtelt "
                        "lemez), indítsa újra a programot, és ismételje meg az "
                        "átemelést.",
                        "Mentési hiba",
                        wx.OK | wx.ICON_ERROR,
                        self,
                    )
                    self.list.SetFocus()
                    return
                # Az újrapróbált mentés sikerült: a folyamat a szokásos úton megy tovább.

            if sikeres > 0:
                sikeres_idk = [kijelolt_idk[i] for i in sikeres_relativ_indexek]
                self._torles_idk_alapjan(sikeres_idk)
                self.save_data()
                self.refresh_list()

        mutass_tomeges_atemeles_eredmenyt(
            self, sikeres, visszautasitott, "az állományhoz", "az állományban"
        )
        # Az eredményüzenet bezárása UTÁN állítjuk be a fókuszt, különben az
        # ablak visszaadná a korábbi (már törölt) fókuszpontot. Ha semmi nem
        # került át (pl. csupa duplikátum), a lista nem épült újra, a kijelölés
        # a helyén marad, ezért csak a fókuszt adjuk vissza a listának.
        if sikeres > 0:
            self._fokusz_atemeles_utan(elso_kijelolt_index)
        else:
            self.list.SetFocus()

    def feldolgoz_kereso_karakter(self, karakter):
        """Kezeli a karakter hozzáadását a keresési pufferhez és a megfelelő
        sorra ugrást (lásd gyors_kereses.GyorsListaKereso)."""
        def kijeloles_beallitasa(talalt_idx):
            for i in range(self.list.GetItemCount()):
                self.list.Select(i, False)
            self.list.Select(talalt_idx, True)
            self.list.Focus(talalt_idx)
            self.list.EnsureVisible(talalt_idx)

        self.gyors_kereses.feldolgoz(
            karakter,
            total_lekero=self.list.GetItemCount,
            szoveg_lekero=self.list.GetItemText,
            kivalasztott_lekero=self.list.GetFirstSelected,
            kivalasztas_beallito=kijeloles_beallitasa,
        )

    def on_char(self, event):
        self.gyors_kereses.kezel_char_esemeny(event, self.feldolgoz_kereso_karakter)

    def on_key_down(self, event):
        keycode = event.GetKeyCode()

        if keycode in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self.on_reszletek(event)
        elif keycode == wx.WXK_SPACE:
            # A szóköz billentyű ne nyissa meg a részleteket, de adja hozzá a keresési pufferhez
            self.feldolgoz_kereso_karakter(' ')
        elif keycode == wx.WXK_WINDOWS_MENU or (keycode == wx.WXK_F10 and event.ShiftDown()):
            self._MegjelenitPopUpMenut()
        else:
            event.Skip()

    def _fokusz_atemeles_utan(self, index):
        """Az átemelt tételek eltűnése után a következő tételre ugrik
        (ugyanúgy, mint törlés után az on_delete): az átemelt tételek
        kikerültek a listából, így az első kijelölt sor korábbi indexén
        már a következő tétel áll. A lista végén az utolsó sorra lép, üres
        listánál csak a fókuszt adja vissza a listának."""
        osszesen = self.list.GetItemCount()
        if osszesen > 0:
            self.select_and_focus(min(index, osszesen - 1))
        else:
            self.list.SetFocus()

    def select_and_focus(self, index):
        if 0 <= index < self.list.GetItemCount():
            self.list.Select(index)
            self.list.Focus(index)
            self.list.EnsureVisible(index)
        self.list.SetFocus()

    def on_open_help(self, event):
        sugo_megnyitasa(self, 6)

    def on_billentyuparancsok(self, event):
        billentyuparancsok_megnyitasa(self, 2)

    def on_beallitasok(self, event):
        # A főablak Beállítások ablaka a 2. (0-tól számolt) fülön: a
        # Dezideráta-kezelő saját füle (látható oszlopok, import/export mappa).
        beallitasok_megnyitasa_gyermekbol(self, 2)

    def on_konyvtarnok_kereso(self, event):
        szulo = self.GetParent()
        if szulo is not None and hasattr(szulo, "on_konyvtarnok_kereso"):
            szulo.on_konyvtarnok_kereso(event)

    def OnUpdateUndoUI(self, event):
        fokusz = self.FindFocus()
        # Ha épp beviteli mezőben állunk (pl. keresősáv):
        if fokusz and hasattr(fokusz, "CanUndo"):
            event.Enable(fokusz.CanUndo())
        else:
            # Ha a listában/táblázatban: van-e lépés az undo veremben?
            van_undo = self.undo.visszavonando_leiras() is not None
            event.Enable(van_undo)

    def OnUpdateRedoUI(self, event):
        fokusz = self.FindFocus()
        # Ha épp beviteli mezőben állunk (pl. keresősáv):
        if fokusz and hasattr(fokusz, "CanRedo"):
            event.Enable(fokusz.CanRedo())
        else:
            # Ha a listában/táblázatban: van-e lépés az undo veremben?
            van_redo = self.undo.ismetlendo_leiras() is not None
            event.Enable(van_redo)

class App(wx.App):
    def OnInit(self):
        Deziderata()
        return True

if __name__ == "__main__":
    app = App(False)
    app.MainLoop()
