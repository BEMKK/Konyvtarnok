import os
import logging
from collections import namedtuple

import pypdf

from constants import MEZO_DEFINICIOK
from data_manager import konyvek_tomeges_felvetele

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

# Az importálás eredménye (lásd feldolgoz_es_importal).
ImportEredmeny = namedtuple(
    "ImportEredmeny",
    "sikeres duplikalt cim_nelkuli sikertelen_fajlok uj_konyvek",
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


def feldolgoz_es_importal(fajl_utvonalak, db, utani_frissites_fv=None):
    """
    Beolvassa a PDF-eket, és az adatbázisba illeszti őket a közös
    data_manager.konyvek_tomeges_felvetele függvénnyel (duplikátumszűrés,
    egy visszavonási lépés).

    Az utani_frissites_fv-et a felvett könyvek objektumlistájával hívja
    (akkor is, ha közben MentesiHiba történik), így a hívó a nézetét
    frissítheti. A MentesiHiba-t NEM kapja el: azt a hívó kezeli.

    Visszaad egy ImportEredmeny-t: (sikeres, duplikalt, cim_nelkuli,
    sikertelen_fajlok, uj_konyvek).
    """
    adatok, sikertelen_fajlok = import_tobb_fajl(fajl_utvonalak)

    rekordok = [a for a in adatok if a.get("cim", "").strip()]
    cim_nelkuli = len(adatok) - len(rekordok)

    sikeres, duplikalt, uj_konyvek = 0, 0, []
    if rekordok:
        sikeres, duplikalt, _, uj_konyvek = konyvek_tomeges_felvetele(
            db, rekordok, utani_frissites_fv)

    return ImportEredmeny(sikeres, duplikalt, cim_nelkuli,
                          sikertelen_fajlok, uj_konyvek)
