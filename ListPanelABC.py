"ListPanel: abstract base class for lists with inplace editing"

import re
import tkinter as tk
from tkinter import E, N, S, W, ttk
from typing import Literal
from autoScrollBar import AutoScrollBar

from enums import HEIGHT, WIDTH

class ListPanelABC(ttk.Frame):  # pylint: disable=too-many-ancestors,too-many-instance-attributes,invalid-name
    """
    Abstract base class ListPanel has:
        a list box, and behavior for a sublasses to use
        .is_safe() - a regex check for safe text
        inplace editing
        drag and drop reordering
    Subclasses must implement:
        do_lbox_sel() - called when the listbox selection changes
        accept_edit() - called when an inplace edit is accepted
    Subclasses may implement:
        cancel_edit() - called when an inplace edit is canceled
        drag() - called when a drag and drop reordering is completed
    """
    def __init__(
        self,
        parent,
        safe=r"\w.,'|&:+()[\]_ -",  # we want to preserve ';{}`' for delimiter use
        drag=False,
        **kwargs
    ):
        "initialize parent frame and grid ouselves"
        super().__init__(parent, borderwidth=5, relief="ridge", **kwargs)
        self.TOP_ROW = 0
        self.LIST_ROW = 1
        self.ROW = self.LIST_ROW + 2 # make room for scrollbar
        self.last_click = (0,0)
        self.drag_dist = 10
        self.last_selection = None
        self.edit = None  # to allow out of band exit, i.e. .widget.destroy()
        # safe text patterns
        self.safe_set = f"[{safe}]"
        self.safe_inv = f"[^{safe}]"
        self.safepat = re.compile(f"{self.safe_set}+")
        # self.splitmakesafepat = re.compile(f"{self.safe_inv}+")
        self._drag_start = None

        # listbox choices
        self.choices: list[str] = []
        self.choice_var = tk.StringVar()

        # listbox
        self.lbox = tk.Listbox(
            self,
            listvariable=self.choice_var,
            width=int(WIDTH/5),
            height=HEIGHT
        )
        self.lbox.grid(column=0, row=self.LIST_ROW, sticky=(N, S, E, W))
        self.lbox.bind("<<ListboxSelect>>", self._do_lbox_sel)

        if drag: # we only bind drag events if we are a drag enabled listbox
            self.lbox.bind("<ButtonPress-1>", self._drag_begin)
            self.lbox.bind("<ButtonRelease-1>", self._drag_end)
            # self.lbox.bind("<Shift-ButtonPress-1>", self._drag_begin)
            # self.lbox.bind("<Shift-ButtonRelease-1>", self._drag_end)

        self.scrolly = AutoScrollBar(self, command=self.lbox.yview)
        self.lbox.configure(yscrollcommand=self.scrolly.set)
        self.scrolly.grid(row=self.LIST_ROW, column=1, sticky=(N, S))

        self.scrollx = AutoScrollBar(self, orient="horizontal", command=self.lbox.xview)
        self.lbox.configure(xscrollcommand=self.scrollx.set)
        self.scrollx.grid(row=self.LIST_ROW+1, column=0, sticky=(E, W))

        #configure ourselves
        self.rowconfigure(self.LIST_ROW, weight=1)
        # self.rowconfigure(self.ROW, weight=1)
        self.columnconfigure(0, weight=1)

    def update_lbox(self):
        """
        Updates the what_choice_var to self.choices
        should be called by subclasses to update self.choice_var
        """
        self.choice_var.set(self.choices)

    def _sel(self):
        "current->last selection logic; helper function"
        sel = self.lbox.curselection()
        if len(sel) == 1:
            self.last_selection = sel[0]
            return self.last_selection

        return None

    def _do_lbox_sel(self, *args):
        self.do_lbox_sel(*args)

    def _drag_begin(self, e):
        "begin a drag"
        # x, y = e.x, e.y
        self.last_click = (e.x, e.y)
        self._drag_start = self.lbox.index(f"@{e.x},{e.y}")

    def _drag_end(self, e):
        "end drag"
        end = self.lbox.index(f"@{e.x},{e.y}")

        if self._drag_start == end:
            return

        x2, y2 = e.x, e.y
        x1, y1 = self.last_click
        dist = (x2-x1)**2 + (y2-y1)**2

        # must move a distance before we count it as a drag
        if dist < self.drag_dist:
            return

        if self._drag_start is not None and end is not None:
            if 0 <= self._drag_start < len(self.choices):
                if 0 <= end < len(self.choices):
                    self.drag(self._drag_start, end)

    def drag(self, start, end):
        "does completes the drag, may be overridden"

        self.choices.insert(end, self.choices[start])
        if end < start:
            start += 1 # we inserted before our index so we must add one to compensate
        del self.choices[start]

        self.update_lbox()

    def look(self):
        "activates and scrolls to the last selection"
        self.lbox.see(self.last_selection)
        self.lbox.activate(self.last_selection)

    def look_at(self, newtext):
        "look at a string"
        for idx, st in enumerate(self.choices):
            if newtext == st:
                self.last_selection = idx
                self.look()
                return

    def do_lbox_sel(self, *args):
        "Must be overridden by subclass; subclasses have different behavior."
        raise NotImplementedError

    def accept_edit(self, newtext: str) -> bool:
        "Must be overridden to edit; subclasses have different behavior."
        raise NotImplementedError

    def cancel_edit(self):
        "override to add behavior on cancel"

    def _is_safe(self, newtext: str) -> bool:
        "returns true if the text is 'safe'"
        mat = self.safepat.fullmatch(newtext)
        return mat is not None

    # optional string instead of looking up by index
    def _start_edit(self, text: str | None = None) -> Literal["break"]:
        "start an in place edit for an item in our list box"
        #assert(self.last_selection is not None)
        if text is None:
            text = self.lbox.get(self.last_selection)

        entry = tk.Entry(self.lbox, borderwidth=0, highlightthickness=1)
        self.edit = entry # allow's external cancelation

        entry.bind("<Return>", self._accept_edit)
        entry.bind("<Escape>", self._cancel_edit)

        entry.insert(0, text)
        entry.select_from(0)
        entry.select_to("end")
        entry.place(relx=0, y=self.lbox.bbox(self.last_selection)[1], relwidth=1, width=-1)
        entry.focus_set()
        entry.grab_set()

        return "break"

    def _accept_edit(self, event):
        "accept and finish an in place edit"
        self.accept_edit(event.widget.get())  # subclass accept
        event.widget.destroy()  # close edit
        self.update_lbox()  # update the listbox
        self.edit = None
        self.lbox.focus_set()

    def _cancel_edit(self, event):
        "cancel an in place edit"
        self.cancel_edit()
        event.widget.destroy()  # close edit
        self.edit = None
        self.lbox.focus_set()
