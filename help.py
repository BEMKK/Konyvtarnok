import wx
from theme_manager import apply_theme_from_settings

class HelpNotebookDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(
            parent, 
            title="Súgó és használati útmutató", 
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
                "Áttekintés",
                "AZ ALKALMAZÁS ÁTTEKINTÉSE ÉS FŐBB FUNKCIÓI\n\n"
                "1. Állománykezelő:\n"
                "  A program indításakor az alkalmazás főablaka, vagyis az állománykezelő jelenik meg, melyben a fő könyvállományt, vagyis a jelenleg birtokában lévő kötetek listáját láthatja és kezelheti.\n\n"
                "2. Eszköztár és státuszsor:\n"
                "  A főablakban és a dezideráta-kezelőben egyaránt megtalálható a lista feletti eszköztár, melynek gombjai a könyvekkel való leggyakoribb műveletek gyors elvégzésére szolgálnak.\n  Az állománykezelőben a jobb oldalon látható Szűrés törlése gomb alapértelmezetten le van tiltva mindaddig, amíg kereséssel vagy statisztikából nem szűri a listát.\n  Az ablakok alsó részén lévő státuszsor az állományban, illetve dezideráta-jegyzékben lévő kötetek számát mutatja.\n\n"
                "3. Menüsor:\n"
                "  A főablakban, a Dezideráta-kezelőben és a KönyvTárnok-keresőben is található egy felső menüsor.\n  A főablak és Dezideráta-kezelő Fájl menüjéből indíthatók a könyv- és fájlműveletek (új könyv/tétel hozzáadása, szerkesztése, törlése, katalóguslap exportálása, JSON mentése/betöltése, a főablakban a könyvadatlap importálása/exportálás, a Dezideráta-kezelőben pedig a felvétel az állományba).\n  A Szerkesztés menüből visszavonhatja az utoljára elvégzett műveleteket (pl. törlés, szerkesztés stb.), vagy megismételheti a visszavont eseményt, továbbá kijelölheti a lista összes tételét (vagy megszüntetheti a kijelölést), valamint vágólapra másolhatja a kijelölt tételeket.\n  A Nézet menüből rendezheti a listát, valamint a Dezideráta-kezelőben és a KönyvTárnok-keresőben szűrésre is lehetőség van.\n  Az Eszközök menüben találja a Dezideráta-kezelő, a KönyvTárnok-kereső, a Beállítások és a Keresés a gyűjteményekben menüpontokat, valamint a főablak esetében az állománystatisztikát.\n  A Súgó menüből az alkalmazás súgóját érheti el, valamint a főablakból a névjegy, a frissítések ellenőrzése, a licencszerződés, illetve a jelenlegi verzió főbb újdonságainak listája nyitható meg.\n  A KönyvTárnok kereső Fájl menüjéből az Adatbázis megnyitása, az átemelési műveletek (Deziderátába, illetve állományba) és a Kilépés végezhető el, a Súgó menüjében pedig a súgó érhető el.\n\n"
                "4. Dezideráta-kezelő:\n"
                "  A Dezideráta-kezelőben a beszerezni kívánt könyvek listáját vezetheti. Az alapvető bibliográfiai adatok mellett megadhatja a tétel prioritását (elsődleges vagy másodlagos), valamint státuszát (jelenleg kapható, jelenleg nem kapható vagy Beszerzés alatt).\n  Amennyiben sikerült beszereznie egy tételt a jegyzékből, azt egy gombnyomással átemelheti az állománykezelőbe. A program automatikusan kitölti a főablak mezőit az átemelt tétel megfelelő adataival.\n\n"
                "5. KönyvTárnok-kereső:\n"
                "  A KönyvTárnok-keresővel tetszőleges JSON adatbázisban kereshet, a találatokat pedig lehetősége van átemelni az állományba vagy a deziderátába, illetve vágólapra másolni.\n"
            ),
            (
                "Állománykezelő",
                "MŰVELETEK A FŐABLAKBAN\n\n"
                "1. Új könyv felvétele:\n"
                "  Új könyv felvételéhez kattintson az 'Új könyv' gombra a lista feletti eszköztárban, nyomja meg a Ctrl + N billentyűkombinációt, vagy válassza a Fájl menü Új könyv menüpontját.\n  A megnyíló ablakban töltse ki a könyv adatait, majd kattintson a Mentés gombra vagy nyomja meg a Ctrl + S billentyűket.\n  Fontos: a könyv címét minden esetben kötelező kitölteni!\n\n"
                "2. Könyvadatok megtekintése és szerkesztése:\n"
                "  A listában lévő könyv részletes adatlapjának megtekintéséhez nyomja meg az Enter billentyűt a kijelölt elemen, kattintson rá duplán, vagy válassza a helyi menü 'Könyvadatlap megtekintése' pontját.\n  A könyv adatainak módosításához kattintson a 'Szerkesztés' gombra, nyomja meg a Ctrl + E billentyűkombinációt, vagy válassza a Fájl -> Szerkesztés menüpontját.\n  Ha végzett a könyv adatainak szerkesztésével, kattintson a Mentés gombra, vagy nyomja meg a Ctrl+S billentyűkombinációt.\n\n"
                "3. Könyvek eltávolítása:\n"
                "  Egy vagy több könyv állományból való törléséhez jelölje ki a kívánt tételeket a listában, majd nyomja meg a Delete billentyűt, kattintson a 'Törlés' gombra, vagy válassza a Fájl -> Törlés menüpontot.\n  A rendszer a törlés előtt megerősítést kér.\n\n"
                "4. Összes elem kijelölése:\n"
                "  A főlista összes kötetének egyidejű kijelöléséhez nyomja meg a Ctrl + A billentyűkombinációt.\n\n"
                "5. Másolás a vágólapra:\n"
                "  A lista kijelölt elemeit vágólapra másolhatja tabulátorral elválasztott szövegként.\nA kijelölt elemek másolásához használja a Szerkesztés menü Másolás menüpontját, vagy nyomja meg a Ctrl + C billentyűparancsot.\n\n"
                "6. Gyorskeresés a listában:\n"
                "  Amikor a könyvlista fókuszban van, a kezdőbetű vagy szótag begépelésével is kijelölheti a kívánt kötetet.\n\n"
                "7. Visszavonás és ismétlés:\n"
                "  A legutóbbi művelet visszavonásához használja a Szerkesztés menü Visszavonás parancsát, vagy a Ctrl+Z billentyűparancsot.\nA művelet ismételt végrehajtásához válassza a menü Mégis menüpontját, vagy használja a Ctrl+Y billentyűket.\n"
            ),
            (
                "Keresősáv és rendezés",
                "KERESÉS, SZŰRÉS ÉS RENDEZÉS\n\n"
                "1. Élő keresősáv a főablakban:\n"
                "  A főablak és a dezideráta-kezelő felső részén található keresőmezővel (Ctrl + F) gépelés közben azonnal szűrheti az állományt. A rendszer a könyvek minden adatmezőjében (cím, szerző, kiadó, év stb.) keres.\n  Aktív szűrés vagy keresés esetén a lista feletti 'Szűrés törlése' gomb aktívvá válik, rákattintva visszaállíthatja a teljes könyvállomány megjelenítését.\n  Szűrés törléséhez kattintson erre a gombra, vagy nyomja meg az Alt + T billentyűt.\n\n"
                "2. Állomány rendezése:\n"
                "  A Nézet menü Rendezés menüpontjában vagy az Alt billentyűparancsokkal (lásd a billentyűparancsok listáját) tetszőlegesen sorba rendezheti a listában megjelenő könyveket mind a főablakban, mind a Deziderátában.\n  Az aktív rendezést a menüben a képernyőolvasó is jelzi az adott opcióra navigálva.\n"
            ),
            (
                "Állománystatisztika",
                "AZ ÁLLOMÁNYSTATISZTIKA FUNKCIÓ HASZNÁLATA\n\n"
                "1. Állománystatisztika készítése:\n"
                "  Az Eszközök -> Állománystatisztika menüpontban (Ctrl + T) részletes kimutatásokat készíthet az állományról. Kiválaszthatja a statisztika feltételét (pl. Kiadó, Kiadás éve, Kiadás évszázada, stb.) illetve feltételét, majd szűrhet egy adott értékre vagy a hiányzó adatokra (\"Nincs kitöltve\").\n  A találatokat lehetősége van cím, szűrési szempont vagy az állomány aktuális rendezési szempontja szerint rendezni, valamint azokra a fő listát leszűrni.\n  Ha a fő listát leszűri a statisztikai jelentés találataira, a program a jelentésnél kiválasztott rendezési szempont szerint rendezi a listát.\n  A szűrés törléséhez kattintson a szűrés törlése gombra, ekkor visszaáll a teljes lista a korábban kiválasztott alapértelmezett rendezés szerint.\n  Fontos: Amennyiben szűrt nézetben megváltoztatja a rendezést, a szűrés törlésekor ez lesz az alapértelmezett, vagyis érvényben marad!\n\n"
                "2. Összehasonlítás és exportálás:\n"
                "  Az állománystatisztikában lehetősége van kereszttáblás összehasonlítást készíteni második szempont hozzáadásával, illetve ennek a szempontnak is választhat értéket.\n  Az elkészült jelentéseket az ablakban olvashatja, vagy PDF formátumba exportálhatja.\n"
                ),
            (
                "Keresés a gyűjteményekben dialog",
                "A KÖZÖS KERESŐABLAK HASZNÁLATA\n\n"
                "  Az Eszközök -> Keresés a gyűjteményekben menüponttal vagy a Ctrl + Shift + F billentyűkombinációval megnyitható keresőablakban (mely a Dezideráta-kezelőből is elérhető) közösen kereshet az állományban és a deziderátában. A keresőablak felső részén először a beállítások találhatók: a Keresés helye lenyíló lista (Mindenhol, Dezideráta, Állomány) és a Csak teljes szó jelölőnégyzet. Alattuk áll a keresett kifejezés mezője a Keresés törlése és a Keresés gombbal, majd a Keresés ezekben az oszlopokban jelölőnégyzetes lista (amelynek első sora az Összes oszlop). A keresést a Keresés gombbal vagy a kifejezés mezőben leütött Entert kezdeményezheti. A Keresés törlése gomb alapértelmezetten le van tiltva, és csak akkor érhető el, ha a mezőben szöveg van, vagy a listában található találat. Megnyomásával a mező és a találati lista is kiürül, a fókusz pedig a keresőmezőre kerül. Az ablak megnyitásakor a fókusz a keresett kifejezés mezőjén áll. A Tab billentyűvel a következő sorrendben haladhat végig a vezérlőkön: Keresés helye, Csak teljes szó, Keresett kifejezés, Keresés törlése, Keresés, Keresés ezekben az oszlopokban, Találatok, Részletek, Törlés, Bezárás. A keresés után (0 találat esetén is) a fókusz a találati listára kerül, így a képernyőolvasó azonnal felolvassa a találatok számát. A találati listából a kívánt tételre duplán kattintva, az Entert lenyomva vagy a Részletek gombot használva azonnal megtekintheti annak részletes adatlapját anélkül, hogy a főablak listáját felülírná, a Delete billentyűvel vagy a Törlés gombbal pedig (megerősítés után) törölheti a kijelölt tételt. A kijelölt találat adatait a Ctrl + C billentyűparancs másolja a vágólapra. A vezérlők Alt billentyűs gyorsbillentyűkkel is elérhetők, a felirataikban az aláhúzott betű jelzi őket. A teljes lista a Billentyűparancsok fülön található.\n"
                ),
                (
                "Adatmentés",
                "PDF ÉS JSON FÁJLOK KEZELÉSE\n\n"
                "1. Könyvadatlap exportálása PDF fájlba:\n"
                "  A kijelölt könyv(ek)ről nyomtatható PDF adatlapot generálhat a Fájl -> Exportálás -> Könyvadatlap menüpontban vagy a Ctrl + Shift + E billentyűkombinációval. Egyetlen könyv esetén egyedi fájlnevet adhat meg, több könyv kijelölése esetén pedig egy kiválasztott mappába tömegesen exportálhatja az adatlapokat. A program alapértelmezetten a könyv címét és kiadásának évét használja a pdf fájlneveként egyedi és tömeges exportnál is. Ha a könyv kiadási éve nincs kitöltve, a zárójelben a \"nincs_ev_megadva\" felirat szerepel.\n\n"
                "2. Könyvadatlap importálása PDF-ből:\n"
                "  A korábban exportált PDF adatlapokból lehetőség van a könyvadatok visszatöltésére a Fájl -> Importálás almenü PDF könyvadatlap importálása menüpontban (Ctrl + Shift + I).\n  A program felismeri az adatmezőket, kiszűri a már állományban lévő duplikált köteteket, és jelzi az eredményt.\n  Hasonlóan a JSON import-hoz, ha egy már állományban lévő kötetnek van kiegészíthető adata, megjelenik egy párbeszédablak ezek pótlására.\n\n"
                "3. Állományjegyzék mentése JSON-ba (Biztonsági mentés):\n"
                "  A teljes állományjegyzék exportálható szerkeszthető, SHA integritásvédelem nélküli JSON fájlba a Fájl -> Állományjegyzék mentése JSON fájlba menüpontban (Ctrl + S). Ez kiválóan alkalmas biztonsági mentésre. A JSON fájl alapértelmezetten az \"allomanyjegyzek.json\" nevet kapja.\n\n"
                "4. Állományjegyzék betöltése JSON-ból:\n"
                "  Egy korábban exportált (nyers, HMAC-védelem nélküli) JSON fájl importálásához használja a Fájl -> Importálás almenü Állományjegyzék importálása menüpontot (Ctrl + I). Az importálás előtt a program elemzi a fájlt: egy választó párbeszédablakban megjeleníti az új könyveket és a meglévő könyvek kiegészíthető adatait, amelyekből tetszőlegesen kiválaszthatja, mit szeretne importálni. A program mappájába, tehát a futtatható (exe) fájl mellé helyezett nyers JSON fájlok a program megnyitásakor nem kerülnek beolvasásra.\n\n"
                "5. Katalóguslap mentése PDF fájlba:\n"
                "  A program főablakában megjelenő listát a látható oszlopokkal PDF fájlba mentheti.\nEhhez kattintson az eszköztár Katalógus export gombjára, vagy a menüből válassza a Fájl -> Exportálás -> Katalóguslap lehetőséget.\nHasználhatja a Ctrl + K billentyűparancsot is.\nHa nagyon sok oszlop van a listában, a program automatikusan csökkenti a PDF betűméretét.\n"
            ),
                        (
                "Dezideráta-kezelő",
                "A DEZIDERÁTA-KEZELŐ HASZNÁLATA\n\n"
                "1. A Dezideráta-kezelő megnyitása:\n"
                "  A beszerzendő vagy hiányzó könyvek nyilvántartására szolgáló modult az Eszközök -> Dezideráta-kezelő menüpontból vagy a Ctrl + D billentyűkombinációval nyithatja meg.\n\n"
                "2. Új tétel hozzáadása:\n"
                "  Új beszerzendő könyv felvételéhez nyomja meg az 'Új tétel' gombot vagy a Ctrl + N billentyűket. A megnyíló ablakban töltse ki a könyv adatait. Az alapadatok (cím, összeállító, egyéb személyek, kiadó, kiadás helye és éve) mellett megadhatja a tétel prioritását, státuszát (kapható, nem kapható, illetve beszerzés alatt).\n  Kapható státusz esetén aktívvá válik három további mező, ahol a megvásárolható tétel lelőhelyét, jelenlegi vagy becsült árát és webes hivatkozását (link) is rögzítheti.\n  Ha a könyv státuszát Nem kapható-ra állítja, az utóbbi három mező inaktívvá válik, és mentéskor tartalmuk törlődik a könyv adatlapjáról.\n  Beszerzés alatt státusz választása esetén az ár, lelőhely és link mellett megadhatja a könyv oldalszámát, méretét, a kötés típusát és a példány rövid leírását.\n  Állományba emeléskor a program automatikusan kitölti a főablak megfelelő mezőit az itt megadott adatokkal.\n  Ha a tétel státuszát kaphatóra vagy nem kaphatóra állítja, a fenti négy mező tartalma mentéskor törlődik, hasonlóan az ár, link és lelőhely mezőkhöz.\n  Amikor végzett az adatok kitöltésével, kattintson a Mentés gombra, vagy nyomja meg a Ctrl+S billentyűt.\n\n"
                "3. Tételek megtekintése és szerkesztése:\n"
                "  A kijelölt tétel részleteit az Enter billentyűvel vagy dupla kattintással tekintheti meg. Ha a tétel kapható vagy beszerzés alatt státuszban van, és van megadva link, megjelenik a link megnyitására szolgáló gomb. A gombra kattintva a program megnyitja a megadott linket az alapértelmezett böngészőben.\nTétel szerkesztéséhez használja a 'Szerkesztés' gombot vagy a Ctrl + E billentyűparancsot. Az adatok módosítása után kattintson a Mentés gombra, vagy nyomja meg a Ctrl+S billentyűt.\n\n"
                "4. Tételek törlése:\n"
                "  A már nem kívánt tételeket a Delete billentyűvel vagy a Törlés gombbal távolíthatja el.\n\n"
                "5. Tétel felvétele a fő könyvállományba:\n"
                "  Ha egy beszerzendő könyvet sikerült megvásárolni/megszerezni, a kijelölt tételt a Ctrl + Shift + F billentyűkombinációval, a Fájl -> Felvétel az állományba menüponttal vagy az 'Állományba vétel' gombbal közvetlenül átemelheti a fő katalógusba.\n  Átemeléskor a program megkérdezi, hogy biztosan át szeretné e emelni a tételt. Amennyiben ezt szeretné, kattintson az Igen gombra.\n\n"
                "6. Dezideráta adatok mentése és betöltése:\n"
                "  A dezideráta jegyzék exportálható szerkeszthető, azaz SHA integritásvédelem nélküli JSON fájlba (Ctrl + S) és bármikor visszatölthető (Ctrl + I) a Fájl menüből. JSON fájl betöltése esetén a program elemzi az importált fájlt: a választó párbeszédablakban megjeleníti az új tételeket és a meglévő tételek kiegészíthető adatait, amelyekből kiválaszthatja az importálandókat. Mentéskor a fájl neve alapértelmezetten \"deziderata.json\"\n\n"
                "7. Katalóguslap mentése:\n"
                "  Az állományhoz hasonlóan a Deziderátáról is készíthető PDF katalóguslap.\nEhhez a főablakban megszokott módon használhatja a Ctrl + K billentyűparancsot, az eszköztár Katalógus export gombját, vagy a megfelelő menüpontot.\n\n"
                "8. Visszavonás és ismétlés:\n"
                "  A legutóbbi művelet visszavonásához használja a Szerkesztés menü Visszavonás parancsát, vagy a Ctrl+Z billentyűparancsot.\nA művelet ismételt végrehajtásához válassza a menü Mégis menüpontját, vagy használja a Ctrl+Y billentyűket.\n\n"
                "9. Másolás a vágólapra:\n"
                "  A lista kijelölt elemeit vágólapra másolhatja tabulátorral elválasztott szövegként, hasonlóan a KönyvTárnok-keresőhöz.\nA kijelölt elemek másolásához használja a Szerkesztés menü Másolás menüpontját, vagy nyomja meg a Ctrl + C billentyűparancsot.\n"
            ),
            (
                "KönyvTárnok kereső",
                "A KÖNYVTÁRNOK KERESŐ HASZNÁLATA\n\n"
                "1. A KönyvTárnok-kereső megnyitása:\n"
                "  A keresőablak megnyitásához válassza az Eszközök -> KönyvTárnok-kereső menüpontot, vagy nyomja meg a Ctrl + Shift + K billentyűkombinációt.\n\n"
                "2. Adatbázis megnyitása:\n"
                "  A kereső indításkor automatikusan betölti a legutoljára megnyitott adatbázist (ha volt). Új JSON adatbázis megnyitásához válassza a Fájl -> Adatbázis megnyitása menüpontot, vagy nyomja meg a Ctrl + O billentyűkombinációt. Az adatbázis elérési útját a Beállítások ablak KönyvTárnok-kereső fülén is lehetőség van megadni. Az adatbázis egy tetszőleges JSON fájl lehet, amelynek minden eleme egy könyv adatait tartalmazó rekord (\"mező: érték\" szerkezetű dict). Sikeres megnyitás után az ablak címe és az állapotsor jelzi az aktív adatbázis nevét és a benne lévő kötetek számát.\n\n"
                "3. Keresés:\n"
                "  Írja be a keresendő szót vagy kifejezést a keresőmezőbe, majd nyomja meg a Keresés gombot vagy az Enter billentyűt a találatok megjelenítéséhez. Amint gépelni kezd, a Keresés törlése gomb aktívvá válik, ennek segítségével kiürítheti a keresőmezőt, valamint keresés után a találatok listáját is. A mező melletti Csak teljes szó jelölőnégyzettel megadhatja, hogy a keresett kifejezés csak egész szóként egyezzen (ne részszövegként). A lenti Keresés ezekben az oszlopokban jelölőnégyzetes listában kiválaszthatja, mely oszlopokban szeretne keresni; az első sorban lévő Összes oszlop kijelölésével vagy a pipa kivételével az összes oszlopot egyszerre jelölheti ki, illetve szüntetheti meg. A találatokban a Státusz oszlop jelzi, ha egy tétel már szerepel az állományban (zöld háttér) vagy a deziderátában (sárga háttér).\n\n"
                "4. Találatok kijelölése és másolása:\n"
                "  Az összes találatot kijelölheti a Ctrl + A billentyűparanccsal. A kijelölt sorok adatait a Ctrl + C gombokkal másolhatja a vágólapra.\n\n"
                "5. Találat átemelése a Deziderátába vagy az Állományba:\n"
                "  A kiválasztott találat(ok)at az erre szolgáló gombokkal, a jobbklikkre felugró helyi menüből és billentyűparancsokkal is átemelheti a deziderátába vagy az állományba.\nAdott találatnak a deziderátába való átemeléséhez  használja a Ctrl + Shift + D billentyűkombinációt.\n  Ha a találatot az állományba szeretné felvenni, nyomja meg a Ctrl + Shift + F billentyűkombinációt.\n  A másolást, valamint az átemeléseket a felugró menüből is elvégezheti. A menü előhívásához kattintson duplán a kívánt találatra, vagy nyomja meg rajta az Enter billentyűt.\n\n"
                "6. Gyorsbillentyűk a keresőablakban:\n"
                "  A keresőablak vezérlői Alt billentyűs gyorsbillentyűvel is elérhetők, a feliratokban az aláhúzott betű jelzi őket. A használandó billentyűket lásd a billentyűparancsok listájában.\n"
            ),
            (
                "Beállítások",
                "BEÁLLÍTÁSOK ÉS TESTRESZABÁS\n\n"
                "1. A Beállítások ablak megnyitása:\n"
                "  Az alkalmazás testreszabásához válassza az Eszközök -> Beállítások menüpontot vagy nyomja meg a Ctrl + B billentyűkombinációt.\n\n"
                "2. Vizuális téma váltása:\n"
                "  A Megjelenés fülön beállíthatja az alkalmazás megjelenési témáját (pl. Világos vagy Sötét téma), amely mentés után azonnal érvényesül a főablakon, a párbeszédablakokon és a segédmodulokon is. Ehhez válassza ki a kívánt témát, majd kattintson az OK gombra. A témaválasztó görgetésekor a kijelölt téma előnézete megjelenik a beállítások ablakon, így mentés nélkül is láthatja annak kinézetét.\n  A Rendszer téma a Windowsban beállított témához igazítja az alkalmazás kinézetét.\n\n"
                "3. Az állománykezelő beállításai:\n"
                "  Az állománykezelő fülön kiválaszthatja, hogy a főablak könyvlistájában mely oszlopok jelenjenek meg. A Cím oszlop nem jelenik meg a listában, ez ugyanis mindig aktív.\n  Továbbá ugyanitt megadhatja a könyvadatlapok, katalóguslapok és statisztikai jelentések exportálásakor, valamint az állományjegyzék importálásakor és exportálásakor használni kívánt mappákat.\n  FONTOS: az itt megadott mappák kizárólag a nyers json fájlok betöltésére és mentésére szolgálnak, a hmac adatintegritásvédelemmel ellátott, alapértelmezett fájlokat a program a saját mappájában keresi!\n\n"
                "4. A Dezideráta-kezelő beállításai:\n"
                "  A Dezideráta-kezelő fülön kiválaszthatja, hogy a Dezideráta-modul listájában mely oszlopok jelenjenek meg. A Cím oszlop nem jelenik meg a listában, ez ugyanis mindig aktív.\n  Továbbá ugyanitt megadhatja a katalóguslapok exportálásakor, valamint a dezideráta-jegyzék importálásakor és exportálásakor használni kívánt mappákat.\n  FONTOS: az itt megadott mappák kizárólag a nyers json fájlok betöltésére és mentésére szolgálnak, a hmac adatintegritásvédelemmel ellátott, alapértelmezett fájlokat a program a saját mappájában keresi!\n\n"
                "5. A KönyvTárnok-kereső beállításai:\n"
                "  A KönyvTárnok-kereső fülön megadhatja a program listájának viselkedését üres keresőmező esetén (üres lista vagy az adatbázis összes tételének listázása), továbbá a használni kívánt JSON adatbázis útvonalát.\n\n"
                "6. Frissítések keresése:\n"
                "  A frissítések fülön megadhatja, hogy a program milyen gyakran ellenőrizze a frissítést.\n  Amennyiben a Soha opciót választja, a program nem ellenőrzi automatikusan az új verzió meglétét.\n  Amennyiben manuálisan szeretné ellenőrizni, hogy van e új frissítés a KönyvTárnok-hoz, kattintson a kombinált listamező melletti Frissítések keresése most gombra.\n\n"
                "7. Beállítások mentése:\n"
                "  Ha végzett a beállítások módosításával, a mentéshez kattintson az ok gombra, vagy nyomja meg a CTRL + S billentyűket.\n  Amennyiben a mentés meghiúsul, a program felugró üzenetben tájékoztat erről.\n  Ekkor a módosítások csak a program bezárásáig maradnak érvényben.\n"
            ),
            (
                "Frissítés",
                "FRISSÍTÉSEK KERESÉSE\n\n"
                "1. Új verzió ellenőrzése:\n"
                "  Új verzió ellenőrzéséhez használja a Súgó menü Frissítések keresése menüpontját, vagy nyomja meg a Ctrl+U billentyűkombinációt.\n  A program alapértelmezés szerint minden indításkor ellenőrzi a frissítéseket, ezt a beállítások ablakban módosíthatja.\n  Ha van elérhető új verzió, a felugró ablakban megjelenik annak leírása, valamint a letöltésre, a GitHub kiadási oldal megnyitására, és a frissítés elhalasztására szolgáló gombok.\n  Ha nincs elérhető frissítés, manuális ellenőrzés esetén a program felugró ablakban tájékoztat erről.\n\n"
                "2. Frissítés letöltése, elhalasztása vagy figyelmen kívül hagyása:\n"
                "  Az új verzió letöltéséhez kattintson a frissítés most gombra.\n  Ekkor a program automatikusan letölti és megnyitja az új verziót.\n  Amennyiben később szeretné letölteni a frissítést, kattintson a frissítés elhalasztása gombra.\n  Az Önnek megfelelő időpontban futtassa újra a frissítés keresését a fenti módon, és válassza a frissítés most opciót.\n  Amennyiben azt szeretné, hogy a program ne figyelmeztesse újra a következő frissítés megjelenéséig, jelölje be az Ezt a verziót ne jelezze többet jelölőnégyzetet, majd kattintson a frissítés elhalasztása gombra.\n  Ekkor a program megjegyzi a kihagyott verziót, és csak a következő elérhető frissítésről fog értesítést küldeni.\n Amennyiben mégis le szeretné tölteni a frissítést, végezze el a frissítés keresését a fenti módon, majd a felugró értesítésben vegye ki a pipát a négyzetből, és kattintson a frissítés most gombra.\n"
            )
        ]

        self.text_ctrls = []

        for tab_title, content in pages_data:
            page = wx.Panel(self.notebook)
            sizer = wx.BoxSizer(wx.VERTICAL)
            txt = wx.TextCtrl(page, style=wx.TE_MULTILINE | wx.TE_READONLY)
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
                "  Ctrl + E              - Kijelölt könyv szerkesztése\n"
                "  Ctrl + S          - Mentés (párbeszédablakokban a módosításokat, a listában az állományjegyzéket menti JSON-ként)\n"
                "  Ctrl + A              - Összes elem kijelölése a listában\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Delete                - Kijelölt könyv(ek) törlése\n"
                "  Ctrl + Shift + I      - Egy vagy több könyvadatlap importálása PDF fájlból\n"
                "  Ctrl + Shift + E      - Egy vagy több könyvadatlap exportálása PDF fájlba\n"
                "  Ctrl + I      - Állományjegyzék betöltése JSON fájlból\n"
                "  Ctrl + K                - Katalóguslap mentése PDF fájlba\n"
                "  Ctrl + C            - Kijelölt könyv vágólapra másolása a látható oszlopokkal\n"
                "  Ctrl + F              - Élő keresősáv fókuszba helyezése\n"
                "  Ctrl + Shift + S      - Keresés a gyűjteményekben párbeszédablak megnyitása\n"
                "  Ctrl + T              - Állománystatisztika megnyitása\n"
                "  Ctrl + D              - Dezideráta-kezelő megnyitása\n"
                "  Ctrl + Shift + K      - KönyvTárnok kereső megnyitása\n"
                "  Ctrl + B              - Beállítások ablak megnyitása\n"
                "  Alt + C               - Rendezés cím szerint\n"
                "  Alt + S               - Rendezés összeállító szerint\n"
                "  Alt + K               - Rendezés kiadó szerint\n"
                "  Alt + E               - Rendezés a kiadás éve szerint\n"
                "  Alt + O               - Rendezés oldalszám szerint\n"
                "  Alt + M               - Rendezés méret szerint\n"
                "  Alt + D               - Rendezés bekerülés dátuma szerint\n"
                "  Alt + T               - Szűrés törlése\n"
                "  F1                    - Súgó megnyitása\n"
                "  Ctrl + Shift + B        - Billentyűparancsok megnyitása\n"
                "  Ctrl + Shift + U      - Újdonságok megjelenítése\n"
                "  Ctrl + Shift + N      - Névjegy megjelenítése\n"
                "  Ctrl + U      - Frissítések keresése\n"
                "  ESC                   - Párbeszédablakok bezárása, élő keresősávban a mező ürítése és szűrés törlése\n"
                "  Ctrl + Z        - Utolsó művelet visszavonása.\n"
                "  Ctrl + Y        - Visszavont művelet ismételt végrehajtása.\n"
                "  Ctrl + W              - Ablak bezárása\n\n"
                ),
            (
                "Dezideráta-kezelő",
                "A DEZIDERÁTA-KEZELŐ BILLENTYŰPARANCSAI\n\n"
                "  Enter                 - Kijelölt tétel adatlapjának megnyitása\n"
                "  Ctrl + N              - Új tétel hozzáadása\n"
                "  Ctrl + E              - Kijelölt tétel szerkesztése\n"
                "  Ctrl + S              - Módosítások mentése (párbeszédablakokban, listában a a jegyzék mentése json fájlba)\n"
                "  Ctrl + A              - Összes tétel kijelölése\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Delete                - Kijelölt tétel(ek) törlése\n"
                "  Ctrl + Shift + F              - Kijelölt tétel(ek) felvétele a fő könyvállományba\n"
                "  Alt + C               - Rendezés cím szerint\n"
                "  Alt + S               - Rendezés összeállító szerint\n"
                "  Alt + K               - Rendezés kiadó szerint\n"
                "  Alt + E               - Rendezés a kiadás éve szerint\n"
                "  Ctrl + K                - Katalóguslap mentése PDF fájlba\n"
                "  Ctrl + C            - Kijelölt könyv vágólapra másolása\n"
                "  Ctrl + I      - Dezideráta-jegyzék betöltése JSON fájlból\n"
                "  Ctrl + Z        - Utolsó művelet visszavonása.\n"
                "  Ctrl + Y        - Visszavont művelet ismételt végrehajtása.\n"
                "  Ctrl + F              - Élő keresősáv fókuszba helyezése\n"
                "  Ctrl + Shift + S      - Keresés a gyűjteményekben párbeszédablak megnyitása\n"
                "  F1                    - Súgó megnyitása\n"
                "  Ctrl + Shift + K      - KönyvTárnok kereső megnyitása\n"
                "  Ctrl + B        - A beállítások ablak megnyitása.\n"
                "  Ctrl + W        - Ablak bezárása\n\n"
                ),
            (
                "KönyvTárnok-kereső",
                "A KÖNYVTÁRNOK-KERESŐ BILLENTYŰPARANCSAI\n\n"
                "  Ctrl + O              - Adatbázis megnyitása\n"
                "  Enter a keresőmezőben - Találatok keresése és megjelenítése\n"
                "  Enter a találati listán - Helyi menü megnyitása\n"
                "  Ctrl + A              - Összes találat kijelölése\n"
                "  Ctrl + Shift + A      - Kijelölés törlése\n"
                "  Ctrl + C              - Kijelölt találat(ok) másolása a vágólapra\n"
                "  Ctrl + D              - Dezideráta-kezelő megnyitása\n"
                "  Ctrl + Shift + D              - Kijelölt találat(ok) felvétele a Dezideráta-jegyzékbe\n"
                "  Ctrl + Shift + F              - Kijelölt találat(ok) felvétele a fő könyvállományba\n"
                "  Ctrl + Z              - Utolsó átemelés visszavonása\n"
                "  Ctrl + Y              - Visszavont átemelés ismételt végrehajtása\n"
                "  Alt + F               - Ugrás a keresendő kifejezés mezőjére\n"
                "  Alt + T               - Keresés törlése\n"
                "  Alt + R               - Keresés indítása\n"
                "  Alt + O               - Ugrás a Keresés ezekben az oszlopokban listára\n"
                "  Alt + A               - Csak teljes szó\n"
                "  Alt + L               - Ugrás a találatok listájára\n"
                "  F1                    - Súgó megnyitása\n"
                "  Alt + C               - Találatok rendezése cím szerint\n"
                "  Alt + S               - Találatok rendezése összeállító szerint\n"
                "  Alt + K               - Találatok rendezése kiadó szerint\n"
                "  Alt + E               - Találatok rendezése a kiadás éve szerint\n"
                "  Ctrl + B        - A beállítások ablak megnyitása.\n"
                "  Ctrl + W        - Ablak bezárása\n\n"
                ),
            (
                "Kereső-dialog",
                "A KERESÉS A GYŰJTEMÉNYEKBEN DIALOG BILLENTYŰPARANCSAI\n\n"
                "  Enter a keresőmezőben - Keresés indítása\n"
                "  Enter a találati listán - Kijelölt tétel adatlapjának megnyitása\n"
                "  Delete a találati listán - Kijelölt tétel törlése\n"
                "  Ctrl + C              - Kijelölt találat másolása a vágólapra\n"
                "  Alt + H               - Keresés helye (Mindenhol, Dezideráta, Állomány)\n"
                "  Alt + A               - Csak teljes szó\n"
                "  Alt + F               - Ugrás a keresett kifejezés mezőjére\n"
                "  Alt + T               - Keresés törlése\n"
                "  Alt + R               - Keresés indítása\n"
                "  Alt + O               - Ugrás a Keresés ezekben az oszlopokban listára\n"
                "  Alt + L               - Ugrás a találatok listájára\n"
                "  ESC                   - Ablak bezárása\n"
            )
        ]

        self.text_ctrls = []

        for tab_title, content in pages_data:
            page = wx.Panel(self.notebook)
            sizer = wx.BoxSizer(wx.VERTICAL)
            txt = wx.TextCtrl(page, style=wx.TE_MULTILINE | wx.TE_READONLY)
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

def sugo_megnyitasa(parent, ful=0):
    dlg = HelpNotebookDialog(parent)
    dlg.notebook.SetSelection(ful)
    wx.CallAfter(dlg.fokusz_szovegmezore)
    dlg.ShowModal()
    dlg.Destroy()

def billentyuparancsok_megnyitasa(parent, ful=0):
    dlg = BillentyuparancsokNotebookDialog(parent)
    dlg.notebook.SetSelection(ful)
    wx.CallAfter(dlg.fokusz_szovegmezore)
    dlg.ShowModal()
    dlg.Destroy()
