"""wxPython-függő, kisebb segédfüggvények (a utils.py wx-mentes marad)."""
import wx

def bind_selection_arrow_behavior(ctrl: wx.TextCtrl) -> None:
    """Kijelöléskor a Fel/Le nyíl a kijelölés elejére/végére ugratja a kurzort."""
    def on_key_down(event: wx.KeyEvent) -> None:
        key = event.GetKeyCode()
        if key in (wx.WXK_UP, wx.WXK_DOWN) and not event.HasAnyModifiers():
            start, end = ctrl.GetSelection()
            if start != end:
                target = min(start, end) if key == wx.WXK_UP else max(start, end)
                ctrl.SetInsertionPoint(target)
                ctrl.SetSelection(target, target)
                return
        event.Skip()

    ctrl.Bind(wx.EVT_KEY_DOWN, on_key_down)