"the results panel: displays the results"

import re
import tkinter as tk
from enum import Enum
from tkinter import E, N, S, W, filedialog, messagebox, ttk

import gendata as dat
from enums import LOG, SINGLE, State, table
from ListTitlePanelABC import ListTitlePanelABC
from PanelCom import PanelCom
import util
from util import int_nun


class Widgets(Enum):
    "enums to define which widgets to grid and ungrid at any point in time"
    ROLL = "ROLL"
    FORM = "FORM"


class ResultsPanel(ListTitlePanelABC):  # pylint: disable=too-many-ancestors,too-many-instance-attributes,too-many-public-methods
    """
    generates the result panel frame
    displays results
    buttons:
        log results
        reroll results
        generate xls
        copy to clip board
    editing
        lists
        formulas
        metaformulas
    """

    def __init__(self, parent: PanelCom, **kwargs):  # pylint: disable=too-many-statements
        "initialize the results panel, create and grid the widgets"
        # initialize ...
        super().__init__(parent, drag=True, **kwargs)  #  .. our super class
        self._parent: PanelCom = parent

        # state variables
        self.num = SINGLE
        self.path = ""
        self.item = None
        self.item_name = ""
        self.logfile = LOG
        self.table_sep_pat = re.compile(f"({{{self.safe_set}+)}}")

        # maybe open this up so we can have tuples as well
        self.label_pat = re.compile(
            f"(?P<label>{self.safe_set}+); *(?P<table>{{{self.safe_set}+}})"
        )
        self.semi = re.compile(r";")
        self.backtick = re.compile(r"`")

        # add double click.
        self.lbox.bind("<Double-1>", self.do_double_select)
        self.lbox.bind("<F2>", self.do_double_select)
        self.lbox.bind("<Return>", self.do_add_event)

        self.title_var.set("Results")

        # Create and grid our child members; some members will also be grid_removed()ed

        # holds the roll buttons, it can be swaped with a different frame
        self.roll_button_frame = ttk.Frame(self)
        self.roll_button_frame.grid(column=0, row=self.ROW, sticky=(E, W))
        self.roll_button_frame.grid_remove()

        # buttons for roll mode
        self.roll_buttons = {}

        self.roll_buttons["reroll"] = ttk.Button(
            self.roll_button_frame,
            text="Re-Roll",
            command=self.do_reroll
        )
        self.roll_buttons["reroll"].grid(column=0, row=0, sticky=(N, S, E, W))

        self.roll_buttons["num_pages_label"] = ttk.Label(self.roll_button_frame, text="No. Pages")
        self.roll_buttons["num_pages_label"].grid(column=0, row=1, sticky=(N, S, E, W))

        self.num_pages_var = tk.StringVar()
        self.num_pages_var.set(f"{SINGLE}")
        self.roll_buttons["num_pages"] = ttk.Entry(
            self.roll_button_frame,
            textvariable=self.num_pages_var
        )
        self.roll_buttons["num_pages"].grid(column=1, row=1, sticky=(N, S, E, W))
        self.roll_buttons["num_pages"].bind("<Return>", self.do_reroll_event)

        self.roll_buttons["clip_copy"] = ttk.Button(
            self.roll_button_frame, text="Copy to clipboard",
            command=self._copy_clip
        )
        self.roll_buttons["clip_copy"].grid(column=1, row=0, sticky=(N, S, E, W))

        self.roll_buttons["gen_xls"] = ttk.Button(
            self.roll_button_frame,
            text="Generate .xls file",
            command=self.do_xls
        )
        self.roll_buttons["gen_xls"].grid(column=2, row=1, sticky=(N, S, E, W))

        self.roll_buttons["get_path"] = ttk.Button(
            self.roll_button_frame,
            text="Choose path",
            command=self.do_path
        )
        self.roll_buttons["get_path"].grid(column=2, row=0, sticky=(N, S, E, W))

        self.roll_buttons["set_log"] = ttk.Button(
            self.roll_button_frame,
            text="Set log file",
            command=self.do_set_log
        )
        self.roll_buttons["set_log"].grid(column=0, row=2, sticky=(N, S, E, W))

        self.roll_buttons["log_roll"] = ttk.Button(
            self.roll_button_frame,
            text="Reroll & log",
            command=self.do_logroll
        )
        self.roll_buttons["log_roll"].grid(column=1, row=2, sticky=(N, S, E, W))

        self.roll_buttons["log"] = ttk.Button(
            self.roll_button_frame,
            text="Log the roll",
            command=self.do_log
        )
        self.roll_buttons["log"].grid(column=2, row=2, sticky=(N, S, E, W))

        # holds the edit buttons; swapped in during edit mode.
        self.edit_button_frame = ttk.Frame(self)
        self.edit_button_frame.grid(column=0, row=self.ROW, sticky=(E, W))
        self.edit_button_frame.grid_remove()

        # buttons for edit mode
        self.edit_buttons = {}

        self.edit_buttons["add_item"] = ttk.Button(
            self.edit_button_frame,
            text="Add Item",
            command=self.do_add
        )
        self.edit_buttons["add_item"].grid(column=0, row=0, sticky=(N, S, E, W))

        self.edit_buttons["edit_item"] = ttk.Button(
            self.edit_button_frame,
            text="Edit Item",
            command=self.do_edit
        )
        self.edit_buttons["edit_item"].grid(column=0, row=1, sticky=(N, S, E, W))

        self.edit_buttons["done"] = ttk.Button(
            self.edit_button_frame,
            text="Done Editing",
            command=self.do_done
        )
        self.edit_buttons["done"].grid(column=1, row=1, sticky=(N, S, E, W))

        # configure the grids

        for i in range(3):  # 3x3 grid
            self.roll_button_frame.rowconfigure(i, weight=1)
            self.roll_button_frame.columnconfigure(i, weight=1)

        for i in range(2):  # 2x2 grid
            self.edit_button_frame.columnconfigure(i, weight=1)
            self.edit_button_frame.rowconfigure(i, weight=1)

    def get_effective_len(self, item):
        "metaformulas are actually one space bigger."
        match(item):
            case dat.MetaFormula():
                return len(item)+1
            case list() | dat.Formula():
                return len(item)

        return len(item) if item else 0

    def convert(self, text: str) -> str | table | tuple:
        "converts a string to a table or tuple of strings and tables, returns empty string if not safe"
        if self._is_safe(text): # if it is safe, it doesn't have any thing to convert inside it ...
            return text  # ... so we just return the text
        # the above if will take care of strings that don't have {} in them
        if text.count("{") == text.count("}") and text.count("{") != 0: # check that we have pairs of {} # pylint: disable=R1702
            out = [x for x in self.table_sep_pat.split(text) if x] # filter empty strings; sep_pat filters out '}'
            #assert len(out) > 0 # due to our pattern and that we have at least one {} pair inside
            if len(out) == 1:
                #assert out[0][0] == "{" # due to our pattern
                if self._is_safe(tab := out[0][1:]):
                    return self._parent.get_name_index(tab)[1] # return table reference.
            else:  # we need to make a tuple
                put = []  # [out]`put
                for item in out:
                    if item[0]=="{":
                        if self._is_safe(tab := item[1:]):
                            namidx = self._parent.get_name_index(tab)
                            if all(item is not None for item in namidx):
                                put.append(namidx[1])
                            else:
                                messagebox.showerror(
                                    title="Not Found",
                                    text=f"the table {{{tab}}} couldn't be found!"
                                )
                                return None
                    elif self._is_safe(item):
                        put.append(item)
                return tuple(put)

        messagebox.showerror(
            title="mismatched {}",
            text="it seems that you have unballanced {} in your entry"
        )
        return None

    def convert_meta(self, text: str) -> str | table | tuple:
        "converts a string to a table or tuple of tables, returns empty string if not safe"
        # only meta formuala's use this list format!
        out = []
        for txt in self.backtick.split(text):
            if txt:
                ret = self.convert(txt.strip())
                if ret is not None:
                    out.append(ret)
        return out

    def accept_edit(self, newtext: str): # pylint: disable=too-many-branches,too-many-statements
        "verify accept and execute edit"
        if self.last_selection is None:
            return

        if self.last_selection > self.get_effective_len(self.item):
            return

        if len(newtext) == 0:
            match(self.item):
                case dat.Formula() | dat.MetaFormula():
                    del self.item.formula[self.last_selection]
                    del self.item.labels[self.last_selection]
                case list():
                    del self.item[self.last_selection]
            self.set_item_edit()
            return

        match (self.item):
            case dat.MetaFormula():
                if self.last_selection == 0:
                    self.item.labels = list(
                        s.strip() for s in self.semi.split(newtext)
                    )
                else:
                    if txt := self.convert_meta(newtext):
                        self.item.formula[self.last_selection-1] = dat.Formula(
                            txt,
                            self.item.labels,
                            self.item.name
                        )

            case dat.Formula():
                if newtext.count(';') != 1:
                    messagebox.showerror(
                        title="Formula syntax error",
                        message="Formulas entries must be of the form\n"
                                "\t\t'Name;{Table}'",
                    )
                    return
                if mat := self.label_pat.match(newtext):
                    label, text = mat.groups()
                    if self._is_safe(label):
                        if txt := self.convert(text):
                            self.item.formula[self.last_selection] = txt
                            self.item.labels[self.last_selection] = label.strip()
            case list():
                if txt := self.convert(newtext):
                    self.item[self.last_selection] = txt

        self.set_item_edit()

    def drag(self, start, end):
        "do the drag"
        if start == end:
            return

        if self._parent.state != State.EDIT:
            return

        if self.item is None:
            return

        if isinstance(self.item, dat.MetaFormula):
            if (start == 0 or end == 0):
                return

        match(self.item):
            case dat.MetaFormula() | dat.Formula():
                self.item.formula.insert(end, self.item.formula[start])
                self.item.labels.insert(end, self.item.labels[start])
                if end < start:
                    start += 1 # we inserted before our index so we must add one to compensate
                del self.item.formula[start]
                del self.item.labels[start]
            case list():
                self.item.insert(end, self.item[start])
                if end < start:
                    start += 1 # we inserted before our index so we must add one to compensate
                del self.item[start]

        self.set_item_edit()

    def set_item(self, form: tuple[str, dat.Formula] | tuple[str, table]):
        "dispatches based on mode"
        name, item = form
        if name:
            self.item_name, self.item = name, item

            match self._parent.state:
                case State.ROLL:
                    self.title_var.set(f'Rolling "{name}"')
                    self.set_item_roll()
                case State.EDIT:
                    self.title_var.set(f'Editing "{name}"')
                    self.set_item_edit()
                case _:
                    pass

            self.grid_set()
        else:
            self.item_name, self.item = "", []
            self.title_var.set("Results")
            self.set_result([])
            self.ungrid_set()

    def set_item_edit(self):
        "sets the item to edit"
        if self.item is not None:
            self.choices = []
            match self.item:
                case dat.MetaFormula():
                    self.choices = [";".join(self.item.labels)] + ["`".join(
                        self.get_name(itm) for itm in item.formula
                        ) for item in self.item.formula
                    ]
                case dat.Formula():
                    self.choices = [
                        f"{label};{self.get_name(item)}"
                        for item, label in zip(self.item.formula, self.item.labels)
                    ]
                case list():
                    self.choices = [self.get_name(item) for item in self.item]
            self.set_result()

    def set_item_roll(self):
        "sets the formula or table to roll on and rolls it."
        self.ungrid_set()
        self.grid_set()
        self.do_reroll()

    def set_state(self):
        "set state handler called when _parent changes state"
        # clear panel
        # self.item_name, self.item = "", None
        # self.set_result([])

        match self._parent.state:
            case State.ROLL:
                self.edit_button_frame.grid_remove()
                self.roll_button_frame.grid()
            case State.EDIT:
                self.roll_button_frame.grid_remove()
                self.edit_button_frame.grid()
            case _:
                pass

        self.ungrid_set()
        self.grid_set()

        self.set_item((self.item_name, self.item))

    def set_result(self, lst: list | None = None):
        "sets the results list, used for setting and clearing the list"
        # use results_list as is if called without a parameter
        if lst is not None:  # empty lists are allowed
            self.choices = lst
        self.update_lbox()

    def ungrid_set(self):
        "removes widgets from the grid bassed on mode"
        match self._parent.state:
            case State.ROLL:
                self.roll_button_frame.grid_remove()
                self.edit_button_frame.grid_remove()
            case State.EDIT:
                self.edit_button_frame.grid_remove()
                self.roll_button_frame.grid_remove()
            case _:
                pass

    def grid_set(self):
        "adds widgets bassed on mode"
        match self._parent.state:
            case State.EDIT:
                self.edit_button_frame.grid()
            case State.ROLL:
                self.roll_button_frame.grid()
                match(self.item):
                    case list():
                        self.roll_buttons["num_pages_label"].configure(text="No. of rolls (& pages)")
                    case dat.MetaFormula() | dat.Formula():
                        self.roll_buttons["num_pages_label"].configure(text="No. pages")

    def do_reroll_event(self, *args):  # pylint: disable=W0613
        "passthrough to strip args"
        self.do_reroll()

    def do_reroll(self):
        "handles the re-roll button, generates and populates the results column"
        if self._parent.state == State.ROLL:
            if self.item:
                match(self.item):
                    case list():
                        self._update_num()
                        self.choices = [self.item_name] + [dat.gen_list(self.item) for _ in range(self.num)]
                    case dat.MetaFormula() | dat.Formula():
                        self.choices = [f"{type(self.item).__name__}: {self.item_name}"] + [
                            b + ": " + o  # label: object format for formulas
                            for b, o in zip(
                                self.item.labels,
                                dat.gen_form(self.item)
                            )
                        ]
            else:
                self.choices = []  # clear the list
            self.set_result()

    def reroll_one(self, idx: int):
        """
        reroll one part of a formula or meta formula;
        Assert self.item is dat.MetaFormula() | dat.Formula()
        """
        self.choices[idx] = f"{
            self.item.labels[idx-1]   # we subtract one for label and ...
        }: {
            dat.gen_list(self.item.formula[idx-1])  # formula indexing; rerolling here
        }"
        self.set_result() # show the result

    def do_path(self):
        "gets the path"
        self.path = filedialog.askdirectory(initialdir=self.path if self.path else None)
        if self.path:
            self.path += "/"  # prepare for appending to later

    def do_xls(self):
        "Handles the Generate .xls button, currently makes double sided three hole punched 8 1/2 x 11 pages."
        self._update_num()
        if not self.path:  # if the user hasn't chosen a filename yet, ask them to do so
            self.do_path()

        match(self.item):
            case list():
                # make temporary formual for list
                form = dat.Formula([self.item], [self.item_name], self.item_name)
            case dat.Formula() | dat.MetaFormula():
                form = self.item

        if self.path:  # the user could have cancelled the dialog
            dat.manufacture(form, self.path, self.item_name, self.num)

            messagebox.showinfo(
                title="Success",
                message="Your .xls files have been created."
            )

    def do_done(self):
        "handle the done editing button"
        # clear the panel
        self.item, self.item_name = None, ""
        self.set_result([])
        self.ungrid_set()

    def do_add_event(self, *args): # pylint: disable=W0613
        "for bind to call, calls do_add"
        return self.do_add()

    def do_add(self):
        "add item to item button"
        if self._parent.state != State.EDIT:
            return "continue"

        if self.item is not None:
            nw = ""
            match(self.item):
                case dat.MetaFormula():
                    nw = "{}`{}"
                    self.item.formula.append(dat.Formula([], self.item.labels, self.item.name))
                case dat.Formula():
                    nw = "Name; {}"
                    self.item.formula.append([])
                    self.item.labels.append("Name")
                case list():
                    nw = "Item Name"
                    self.item.append(nw)

            self.set_item_edit()
            self.last_selection = len(self.choices)-1
            self.look()
            return self._start_edit(nw)

        return "continue"

    def do_lbox_sel(self, *args):  # pylint: disable=unused-argument
        "selection clicking"
        self.do_sel(args[0].y)

    def do_sel(self, y):
        "conditionally call _sel()"
        nearest = self.lbox.nearest(y)

        if bbox := self.lbox.bbox(nearest):
            bottom = bbox[1] + bbox[3]
            if y > bottom:
                self.last_selection = None
            else:
                self._sel()

    def do_double_select(self, *args):  # pylint: disable=unused-argument
        "selection double clicking"
        self.do_sel(args[0].y)
        match self._parent.state:
            case State.EDIT:
                return self.do_edit()
            case State.ROLL:
                return self.do_double_roll()
        return "return"

    def do_double_roll(self):
        "event subhandler that handles what to do with a double click in roll mode."
        if not self.last_selection:  #should fire on 0 and None
            return "return"

        match(self.item):
            case list():
                return "return"
            case dat.MetaFormula() | dat.Formula():
                self.reroll_one(self.last_selection)

        return "return"

    def do_edit(self):
        "popup an edit window in place"
        if self.last_selection is not None:
            self._start_edit(self.choices[self.last_selection])
        else:
            self.do_add()

    def do_set_log(self):
        "set log file button"
        if log := filedialog.asksaveasfilename(
            confirmoverwrite=False,
            initialdir=self.path if self.path else None,
            defaultextension=".log",
            filetypes=[("Log files", "*.log"), ("All files", "*.*")]
        ):
            self.logfile = log
            if not self.path:
                _, path, _ = util.get_title_path_ext_from_file(log)
                self.path = path + "/"
        else:
            self.logfile = LOG


    def do_logroll(self):
        "reroll and log the results button"
        self.do_reroll()
        self.do_log()

    def do_log(self):
        "log the results button"
        if not self.logfile:
            self.do_set_log()

        if self.logfile:  # make sure something was chosen.
            with open(self.logfile, "a", encoding="utf-8") as f:
                print(f"rolling {self.item_name}", *self.choices, sep='\n', end='\n\n', file=f)
        else:
            messagebox.showerror(
                title="Missing file name",
                message="You must choose a file name for your log."
            )

    def _copy_clip(self):
        "copy the results to the clipboard"
        self._parent.do_clipboard("\n".join(self.choices))

    def _update_num(self):
        "updates self.num"
        num = int_nun(self.num_pages_var.get())  # try to get the number
        self.num = num if num else SINGLE  # if we don't have a number num is None

    def get_name(self, item: dat.MetaFormula | dat.Formula | list | tuple | str) -> str:
        """
        get a translated name from an item

        for dat.MetaFormula, dat.Formula, list
            the name is looked up via parent
            and returned in braces {}

        for tuples
            the name of each item in in the tuple is looked up by calling this function recursively
            in the form of (name1name2...namen)
            strings can be concatenated together, so each tuple can not have more than one string in
            a row, a table must be between any strings in the tuple, one can have multiple tables.

            ex. "pre{table1} {table2}mid{table3} post"

        strings are passed unchanged
        """
        match item:
            case dat.MetaFormula() | dat.Formula() | list():
                _, name = self._parent.get_table_index(item)
                return f"{{{name}}}"
            case tuple():
                return f"{"".join(self.get_name(itm) for itm in item)}"
            case str():
                return item
