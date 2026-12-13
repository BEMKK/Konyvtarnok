# KönyvTárnok

> **Verzió:** 4.7.0

> **Támogatott operációs rendszer:** Windows 10 és 11 (64 bit)

## Leírás

A **KönyvTárnok** egy akadálymentes asztali alkalmazás könyvgyűjtemények nyilvántartására és kezelésére. A program a `wxPython` grafikus felületet használja, az adatokat pedig Hmac integritásvédelemmel ellátott JSON‑alapú adatbázisokban tárolja. Az alkalmazás elsősorban **Windows** környezetre készült.

## A program főbb funkciói

- **Könyvállomány kezelése** – könyvek felvétele, szerkesztése, megtekintése és törlése.
- **Védett adatbázis** – az állományjegyzék (`allomanyjegyzek.json`) és a dezideráta-jegyzék (`deziderata.json`) Hmac adatintegritásvédelemmel van ellátva.
- **PDF import-export** – könyvadatlapok importálása és exportálása PDF formátumba, egyedi és kötegelt módban.
- **Állományjegyzék mentése / betöltése** – a teljes katalógus védelem nélküli JSON fájlba menthető; visszatöltéskor a program elemzi a fájlt, és egy választó párbeszédablakban engedi kijelölni az importálandó új vagy a meglévő könyveket kiegészítő tételeket.
- **Dezideráta‑kezelő** – beszerezni kívánt könyvek listájának kezelése, átemelési lehetőséggel a fő állományba.
- **KönyvTárnok kereső** – felhasználó által megnyitott JSON adatbázisban keres (Fájl > Adatbázis megnyitása, Ctrl+O), a találatok közvetlenül felvehetők az állományba vagy a dezideráta‑jegyzékbe.
- **Állománystatisztika** – részletes eloszlások, hiányzó adatok vizsgálata, kereszttáblás elemzés PDF exporttal.
- **Keresés és szűrés** – valós idejű kereső, részletes szűrés pontos egyezéssel, gépeléses gyorskeresés a listában.
- **Rendezés** – az állomány magyar ábécé szerinti rendezése többféle szempont szerint: cím, szerző, kiadó, év, oldalszám, méret, bekerülés dátuma.
- **Testreszabható megjelenés** – tizenkilenc beépített színtéma: Világos, Sötét, Pasztell kék, Rózsaszín, valamint a listában megjelenő oszlopok elrejtése vagy megjelenítése.
- **Gyorsbillentyűk** – teljes billentyűzetes kezelhetőség (lásd a súgóban a billentyűparancsok listáját).
- **Kivételkezelés naplózással** – nem kezelt hiba esetén a részletek a `hibanaplo.log` fájlba kerülnek, és felugró ablakban értesíti a felhasználót.

## Telepítés

1. A program fejlesztéséhez és futtatásához **Python 3.10+** telepítése szükséges.
2. Telepítsd a függőségeket a QickInstallRequirements script futtatásával, vagy az alábbi paranccsal a projekt gyökerében:
   ```bash
   pip install -r requirements.txt
   ```
3. A projekt futtatható közvetlenül a forráskódból, vagy egyetlen hordozható `.exe` fájlként, `PyInstaller`‑rel csomagolva.

## Használat

Futtasd az alábbi parancsot a program forráskódjának mappájában, vagy kattints duplán a main.py, vagy a futtatas.bat fájlra:
```bash
python main.py
```

### Parancsfájlok

- `Futtatas.bat` – egyszerű indító script a forráskód futtatásához.
- `exe-build.bat` – PyInstaller build parancs, amely egyetlen hordozható `.exe` állományt épít az alkalmazás ikonjával beágyazva.
- `quick_install_requirements.bat` – A függőségek gyors telepítésére.

## Függőségek

| Csomag | Verzió | Funkció |
|--------|--------|---------|
| `pypdf` | 7.2.0 | PDF adatlapok importálása |
| `reportlab` | 5.1.0 | PDF adatlapok és statisztikai jelentések generálása |
| `wxpython` | 4.3.2 | Grafikus felület (GUI keretrendszer) |

## Projektstruktúra

```
├─ billentyuparancsok.py      # Billentyűparancsok listája dialog.
├─ changelog.md                # Változásnapló
├─ config_manager.py           # Beállításkezelő (settings.json)
├─ constants.py                # Alkalmazás‑állandók (név, verzió, állapot, alapértelmezett oszlopok, stb.)
├─ data_manager.py             # Adatbázis‑kezelő (KonyvAdatbazis)
├─ deziderata.py               # Dezideráta‑kezelő – beszerzési kívánságlista modul
├─ dialogs.py                  # Fájlütközés, JSON import választás és egyéb párbeszédablakok.
├─ Enekeskonyvek_adatai.json   # Példa JSON adatbázis a KönyvTárnok keresőhöz (megnyitható a Fájl > Adatbázis megnyitása menüponttal)
├─ exe-build.bat         # PyInstaller build script
├─ export_manager.py           # PDF export (egyedi, kötegelt, statisztika, katalóguslap)
├─ Futtatas.bat                # Indítóscript
├─ gui_utils.py               # wx-et igénylő segédfügvények
├─ gyors_kereses.py                # A lista gépelés közbeni szűrése mindhárom modulban
├─ help.py              # Súgó dialog
├─ ikon.ico                    # Alkalmazásikon
├─ import_manager.py          # PDF fájlok feldolgozása és importálása.
├─ kereso.py                  # Keresés a gyűjteményekben dialog.
├─ konyv_lista.py              # Virtuális könyvlista UI a főablakban (rendezés, gyorskeresés)
├─ konyvdialogs.py                  # Új könyv, könyv szerkesztése és könyvadatlap megjelenítő párbeszédablakok.
├─ konyvtarnok_kereso.py                # KönyvTárnok kereső – keresés felhasználó által megnyitott JSON adatbázisban
├─ licencdialog.py                     # A licencszerződést megjelenítő párbeszédablak.
├─ main.py                     # Belépési pont – alkalmazásindítás, hibakezelő
├─ main_frame.py               # Főablak (eszközsáv, keresés, lista, állapotsor)
├─ menu_bar.py                 # A modulok menüsora (Fájl, Szerkesztés, Nézet, , Eszközök, Súgó)
├─ nevjegy.py                    # Névjegy párbeszédablak
├─ oszlop_szelesseg.py        # Segédmodul az oszlopszélességek számításához
├─ oszlop_valaszto.py         # Segédmodul a keresőablakok oszlopainak listájához
├─ quick_install_requirements.bat         # A függőségek gyors telepítésére.
├─ README.md                   # Jelen dokumentáció, mely mindig a projekt aktuális állapotát tükrözi
├─ requirements.txt            # Python függőségek
├─ settings.py                  # Beállítások ablak.
├─ statisztika.py                  # Állománystatisztika párbeszédablak.
├─ theme_manager.py            # Témakezelő (19 beépített színtéma)
├─ ujdonsagok.py              # Újdonságok dialog.
├─ undo_manager.py                # Visszavonás és ismétlés funkció kezelése
├─ update.py                   # Új verzió ellenőrzése a GitHub-on.
├─ utils.py                # Rendezési és állománystatisztikai segédfügvények
```

## Tesztelés

A projekt jelenleg nincs automatizált tesztkerettel ellátva, de a következőképpen ellenőrizheted a funkciókat:

1. Futtasd a `main.py`‑t.
2. Vegyél fel új könyvet, szerkeszd, majd töröld.
3. Próbáld ki a PDF exportot (Fájl menü → Könyvadatlapok exportálása).
4. Nyisd meg a KönyvTárnok keresőt (Eszközök → KönyvTárnok-kereső) és keress a referencia‑adatbázisban.
5. Nyisd meg a Dezideráta‑kezelőt (Eszközök → Dezideráta‑kezelő).
6. Ellenőrizd, hogy a `hibanaplo.log` akkor jön létre, amikor nem kezelt hiba történik.

## Hozzájárulás

1. Forkold a repót.
2. Hozz létre egy új ágat (`git checkout -b feature/új-funkció`).
3. Készíts változtatásokat, majd nyújts be `pull request`‑et.
4. A referencia-adatbázis bővítéséhez bővítsd az excel fájlt a projekt Converter mappájában, majd a mellékelt segédprogrammal alakítsd json fájllá, és tedd a program gyökérmappájába. **Figyelem!** Az excel_to_json konvertáló használatához Openpyxl telepítése szükséges!

## A projektről

Ez a projekt vibecodinggal készült: a teljes alkalmazás kódját látássérültként, AI segítségével hoztam létre, fejlesztői előképzettség nélkül. A fejlesztés során a feladatom a funkciók megtervezése, az architektúra kijelölése, az AI promptolása, valamint a felület és a hibák tesztelése volt.
