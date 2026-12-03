import wx


class OszlopValaszto(wx.ListCtrl):
    """Natív jelölőnégyzetes lista a keresési oszlopok kiválasztásához.

    A lista első sora az „Összes oszlop”: bejelölése minden oszlopot
    bejelöl, a pipa kivétele mindegyikből kiveszi; ha pedig valamelyik
    oszlopból kiveszik a pipát (vagy mind be van jelölve), az „Összes oszlop”
    sor követi az állapotot. A lista egyetlen tabulátor-megálló: nyilakkal
    lehet benne lépkedni, szóközzel jelölni.

    Használat:
        lista = OszlopValaszto(szulo)
        lista.feltoltes([(kulcs, megjelenitett_nev), ...])
        kulcsok = lista.kijeloltek()

    A „felirat” (wx.StaticText) közvetlenül a lista előtt jöjjön létre, hogy
    a képernyőolvasó és a gyorsbillentyű is helyesen párosítsa őket.

    Ha a wxPython nem támogatja az EnableCheckBoxes-t (4.1 előtti verzió), a
    „tamogatott” jellemző False: ilyenkor a hívó elrejtheti a listát, és a
    kijeloltek() az összes oszlopot adja vissza.
    """

    OSSZES_CIMKE = "Összes oszlop"
    MAX_LATHATO_SOR = 7

    def __init__(self, parent, nev="Keresési oszlopok"):
        super().__init__(
            parent, style=wx.LC_REPORT | wx.LC_NO_HEADER | wx.LC_SINGLE_SEL
        )
        self.SetName(nev)
        self._kulcsok = []
        self._szinkron = False
        self.tamogatott = hasattr(wx.ListCtrl, "EnableCheckBoxes")

        self.InsertColumn(0, "Oszlopok", width=150)
        if self.tamogatott:
            self.EnableCheckBoxes(True)

        self.Bind(wx.EVT_LIST_ITEM_CHECKED, self._on_jeloles)
        self.Bind(wx.EVT_LIST_ITEM_UNCHECKED, self._on_jeloles)
        self.Bind(wx.EVT_SIZE, self._on_size)

    # ------------------------------------------------------------------
    # Nyilvános felület
    # ------------------------------------------------------------------

    def feltoltes(self, oszlopok):
        """Újratölti a listát. „oszlopok”: (kulcs, megjelenített név) párok.

        Az „Összes oszlop” sor az első; minden sor bejelölve indul, az
        első sor kapja a fókuszt. Üres bemenetnél a lista üres marad.
        """
        oszlopok = list(oszlopok)
        self._szinkron = True
        try:
            self.DeleteAllItems()
            self._kulcsok = [kulcs for kulcs, _ in oszlopok]
            if oszlopok:
                self.InsertItem(0, self.OSSZES_CIMKE)
                for _, nev in oszlopok:
                    self.InsertItem(self.GetItemCount(), str(nev))
                if self.tamogatott:
                    for i in range(self.GetItemCount()):
                        self.CheckItem(i, True)
                self.Select(0)
                self.Focus(0)
        finally:
            self._szinkron = False
        self._meret_beallitasa()
        self._oszlop_szelesseg()

    def kijeloltek(self):
        """A bejelölt oszlopok kulcsai a feltöltés sorrendjében."""
        if not self.tamogatott:
            return list(self._kulcsok)
        return [
            kulcs
            for i, kulcs in enumerate(self._kulcsok, start=1)
            if self.IsItemChecked(i)
        ]

    # ------------------------------------------------------------------
    # Belső működés
    # ------------------------------------------------------------------

    def _on_jeloles(self, event):
        """Az „Összes oszlop” sor és az oszlopok állapotának szinkronja.
        A _szinkron jelző védi a kódból végzett CheckItem hívásokat."""
        event.Skip()
        if self._szinkron:
            return
        db = self.GetItemCount()
        self._szinkron = True
        try:
            if event.GetIndex() == 0:
                ertek = self.IsItemChecked(0)
                for i in range(1, db):
                    self.CheckItem(i, ertek)
            else:
                self.CheckItem(
                    0, all(self.IsItemChecked(i) for i in range(1, db))
                )
        finally:
            self._szinkron = False

    def _dip(self, ertek):
        return self.FromDIP(ertek) if hasattr(self, "FromDIP") else ertek

    def _meret_beallitasa(self):
        """A lista méretét a tartalomhoz igazítja: a szélesség a leghosszabb
        sorból adódik (150–260 DIP között), a magasság legfeljebb
        MAX_LATHATO_SOR sor; efölött görgetősáv jelenik meg."""
        sorok = self.GetItemCount()
        if sorok == 0:
            return
        legszelesebb = max(
            self.GetTextExtent(self.GetItemText(i)).width for i in range(sorok)
        )
        szelesseg = min(
            max(legszelesebb + self._dip(60), self._dip(150)), self._dip(260)
        )
        sor_magassag = self.GetItemRect(0).height
        if sor_magassag <= 0:
            sor_magassag = self.GetCharHeight() + self._dip(6)
        magassag = min(sorok, self.MAX_LATHATO_SOR) * sor_magassag + self._dip(8)
        self.SetMinSize((szelesseg, magassag))
        self.InvalidateBestSize()

    def _on_size(self, event):
        event.Skip()
        self._oszlop_szelesseg()

    def _oszlop_szelesseg(self):
        """Az egyetlen oszlop kitölti a lista szélességét."""
        szeles = self.GetClientSize().width
        if szeles > 0:
            self.SetColumnWidth(0, max(szeles - 4, 50))
