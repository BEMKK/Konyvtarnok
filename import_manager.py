import os
import logging
from collections import namedtuple

import pypdf

from constants import MEZO_DEFINICIOK
from data_manager import konyvek_tomeges_felvetele, elemez_json_import

# ==============================================================================
# MEZŐ-LEKÉPEZÉS
# ==============================================================================
# A PDF-ben szereplő feliratok (kettőspont nélkül, kisbetűvel) -> mezőkulcs.
# A fő forrás a constants.MEZO_DEFINICIOK, vagyis ugyanaz a lista, amiből az
# export_manager a PDF-et írja: egy felirat átírása a constants.py-ban az
# importot is automatikusan követi.
KULCSSZAVAK = {
    felirat.rstrip(":").strip().lower(): kulcs
    for kulcs, felirat in MEZO_DEFINICIOK
}

# A korábbi programverziókban használt (rövidebb) feliratok, hogy a régebben
# exportált PDF-ek is beolvashatók maradjanak. Csak PONTOS egyezés számít.
REGI_FELIRATOK = {
    "szerző": "szerzo",
    "összeállító": "szerzo",
    "méretek": "meretek",
    "méret": "meretek",
    "kötés": "kotes",
    "bekerült": "bekerult",
    "bekerülés dátuma": "bekerult",
    "forrás": "forras",
    "státusz": "status",
}
for _felirat, _kulcs in REGI_FELIRATOK.items():
    KULCSSZAVAK.setdefault(_felirat, _kulcs)

# A sablon utolsó mezője (a példány rövid leírása): ami ezután következik,
# az már a leírás szövege, akkor is, ha egy sora "Kiadó: ..." alakú.
UTOLSO_MEZO = MEZO_DEFINICIOK[-1][0]

# Fejezetcímek, amiket az importálónak figyelmen kívül kell hagynia.
FEJEZETCIMEK = {
    "bibliográfiai adatok",
    "példány adatai",
}

# Az elemzés eredménye (lásd elemez_pdf_import).
PdfElemzes = namedtuple(
    "PdfElemzes",
    "uj_tetelek kiegeszitheto_tetelek kihagyott_duplum_db cim_nelkuli sikertelen_fajlok",
)

# A kiválasztott tételek felvételének eredménye (lásd alkalmaz_kivalasztott).
ImportAlkalmazas = namedtuple(
    "ImportAlkalmazas",
    "hozzaadva kiegeszitve kihagyva uj_konyvek",
)


def _normalizal(szoveg):
    """Szóközök (NBSP, dupla szóköz) egységesítése és kisbetűsítés."""
    return " ".join(szoveg.split()).lower()


def _szoveg_feldolgozas(szoveg):
    adat = {kulcs: "" for kulcs, _ in MEZO_DEFINICIOK}
    utolso_kulcs = None

    for sor in szoveg.splitlines():
        s = sor.strip()
        if not s:
            continue

        # A leírás szövege a sablon végén áll: onnantól minden sor a leírásé.
        if utolso_kulcs == UTOLSO_MEZO:
            adat[UTOLSO_MEZO] = (adat[UTOLSO_MEZO] + "\n" + s) if adat[UTOLSO_MEZO] else s
            continue

        tisztitott_sor = _normalizal(s).rstrip(":").strip()

        # 1. Fejezetcímek átugrása
        if tisztitott_sor in FEJEZETCIMEK:
            continue

        # 2. Ismert felirat keresése (kettősponttal, vagy önálló sorként)
        talalt_kulcs = None
        ertek_resz = ""
        if ":" in s:
            kulcs_resz, ertek_resz = s.split(":", 1)
            talalt_kulcs = KULCSSZAVAK.get(_normalizal(kulcs_resz))
        else:
            talalt_kulcs = KULCSSZAVAK.get(tisztitott_sor)

        # 3. Feldolgozás
        if talalt_kulcs:
            adat[talalt_kulcs] = ertek_resz.strip()
            utolso_kulcs = talalt_kulcs
        elif utolso_kulcs:
            # Az export a hosszú értékeket több sorba tördeli, ezért a
            # folytatósort szóközzel fűzzük az értékhez.
            adat[utolso_kulcs] = (adat[utolso_kulcs] + " " + s) if adat[utolso_kulcs] else s

    for k in adat:
        adat[k] = adat[k].strip()
    return adat


def import_konyv_pdf(fajlnev):
    """Egy könyvadatlap-PDF beolvasása. Hibánál kivételt dob (ValueError,
    ha a PDF-ből nem nyerhető ki szöveg, pl. szkennelt kép)."""
    olvaso = pypdf.PdfReader(fajlnev)
    if olvaso.is_encrypted:
        # Jelszó nélküli (csak szerkesztés ellen védett) PDF-ek megnyitása.
        if not olvaso.decrypt(""):
            raise ValueError("a PDF jelszóval védett")

    szoveg = ""
    for szam, oldal in enumerate(olvaso.pages, start=1):
        try:
            kivont = oldal.extract_text()
        except Exception:
            logging.warning(
                f"A(z) {fajlnev} {szam}. oldalának szövege nem nyerhető ki",
                exc_info=True)
            continue
        if kivont:
            szoveg += kivont + "\n"

    if not szoveg.strip():
        raise ValueError("a PDF nem tartalmaz kiolvasható szöveget")
    return _szoveg_feldolgozas(szoveg)


def import_tobb_fajl(fajl_list):
    """
    Egy listányi fájlnevet vár. Visszaadja: (adatok, sikertelen_fajlok), ahol
    az adatok a beolvasott könyvek szótárai, a sikertelen_fajlok pedig
    (fájlnév, ok) párok. Egy hibás fájl nem állítja meg a többi feldolgozását.
    """
    osszes_adat = []
    sikertelen = []
    for fajlnev in fajl_list:
        nev = os.path.basename(fajlnev)
        if not os.path.exists(fajlnev):
            logging.error(f"A fájl nem található: {fajlnev}")
            sikertelen.append((nev, "a fájl nem található"))
            continue

        ext = os.path.splitext(fajlnev)[1].lower()
        if ext != ".pdf":
            logging.warning(f"Nem támogatott formátum: {fajlnev}")
            sikertelen.append((nev, "nem támogatott formátum"))
            continue

        try:
            osszes_adat.append(import_konyv_pdf(fajlnev))
        except ValueError as e:
            logging.warning(f"A(z) {fajlnev} nem importálható: {e}")
            sikertelen.append((nev, str(e)))
        except Exception as e:
            logging.error(f"Hiba történt a(z) {fajlnev} feldolgozása közben", exc_info=True)
            sikertelen.append((nev, "a fájl sérült vagy nem olvasható"))

    return osszes_adat, sikertelen


def elemez_pdf_import(fajl_utvonalak, meglevo_konyvek):
    """
    Beolvassa a PDF-eket, és a JSON-importtal azonos módon (data_manager.
    elemez_json_import) összeveti őket a meglévő állománnyal. Az adatbázist
    NEM módosítja.

    Visszaad egy PdfElemzes-t:
      - uj_tetelek: az állományban még nem szereplő könyvek,
      - kiegeszitheto_tetelek: meglévő könyvek, amelyek üres mezőit a PDF
        ki tudja tölteni ({"meglevo", "uj", "potolhato", "leiras"}),
      - kihagyott_duplum_db: új adatot nem hozó duplikátumok száma,
      - cim_nelkuli: a cím nélküli (nem használható) tételek száma,
      - sikertelen_fajlok: (fájlnév, ok) párok a nem olvasható fájlokról.
    """
    adatok, sikertelen_fajlok = import_tobb_fajl(fajl_utvonalak)
    uj, kiegeszitheto, kihagyott, cim_nelkuli = elemez_json_import(
        adatok, meglevo_konyvek)
    return PdfElemzes(uj, kiegeszitheto, kihagyott, cim_nelkuli, sikertelen_fajlok)


def alkalmaz_kivalasztott(db, uj_tetelek, kiegeszitesek,
                          utani_frissites_fv=None, kiegeszites_utani_fv=None):
    """
    A kiválasztott új könyvek felvétele és a kiválasztott kiegészítések
    (üres mezők pótlása) végrehajtása. A hívó feladata az undo-csoport és a
    db.kotegelt_mentes() megnyitása, valamint a MentesiHiba kezelése.

    utani_frissites_fv(uj_konyv_objektumok): az új könyvek felvétele után
    hívódik (hiba esetén is, lásd konyvek_tomeges_felvetele).
    kiegeszites_utani_fv(): akkor hívódik, ha legalább egy könyv kiegészült
    (az esetleges MentesiHiba esetén is), a nézet frissítéséhez.

    Visszaad egy ImportAlkalmazas-t: (hozzaadva, kiegeszitve, kihagyva,
    uj_konyvek). A "kihagyva" azokat a tételeket jelenti, amelyeket felvételkor
    az adatbázis duplikátumként elutasított.
    """
    hozzaadva = kiegeszitve = kihagyva = 0
    uj_konyvek = []
    try:
        if uj_tetelek:
            rekordok = []
            for tetel in uj_tetelek:
                rekord = dict(tetel)
                rekord.pop("id", None)  # az adatbázis ad új azonosítót
                rekordok.append(rekord)
            hozzaadva, kihagyva, _, uj_konyvek = konyvek_tomeges_felvetele(
                db, rekordok, utani_frissites_fv)

        for elem in kiegeszitesek:
            meglevo = elem["meglevo"]
            konyv_id = meglevo.get("id")
            if not konyv_id:
                continue
            modositott = dict(meglevo)
            modositott.update(elem["potolhato"])
            if db.konyv_mentese_by_id(konyv_id, modositott,
                                      engedelyez_duplikaciot=True):
                kiegeszitve += 1
    finally:
        if kiegeszitve > 0 and kiegeszites_utani_fv is not None:
            kiegeszites_utani_fv()

    return ImportAlkalmazas(hozzaadva, kiegeszitve, kihagyva, uj_konyvek)
