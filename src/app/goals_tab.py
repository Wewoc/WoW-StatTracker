#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# goals_tab.py
# StatTracker - the Goals tab of the window: add and remove the personal goals of a game version (config.goals). The tab only edits the
# settings; the numbers are calculated and shown by the stats page (page_payload.goals_payload, pages/blocks/goals.py). What a goal may
# name (statistics, characters) is what the Top 5 tab reads (actions.tile_choices); the window hands it over with show().

from PyQt6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget, QPushButton, QSpinBox,
                             QVBoxLayout, QWidget)

from app import dialogs
from app.suggest_list import SuggestionDelegate
from core import config
from core import i18n
from core.i18n import t
from rules import goal_rules
from rules import numfmt

FACTION = "faction:"             # marks a faction in the box "for"; a character key has no colon
UNITS = {"gold": 10000, "played": 3600}         # what one typed gold or hour is in the stored value (copper, seconds)


class GoalsTab(QWidget):
    def __init__(self, window, picker):
        super().__init__()
        self.window = window
        self.choices, self.variant = None, None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 8)
        intro = window._text(QLabel(), "setText", "goals_intro")
        intro.setObjectName("hint")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        pick_row = QHBoxLayout()
        pick_row.addWidget(picker)
        pick_row.addStretch()
        lay.addLayout(pick_row)

        box = QGroupBox()
        window._text(box, "setTitle", "goals_new")
        form = QFormLayout(box)
        self.cmb_kind = QComboBox()
        self.cmb_kind.currentIndexChanged.connect(lambda _i: self._kind_changed())
        self.cmb_stat = window._searchable(QComboBox(), two_lines=True)
        self.cmb_stat.currentIndexChanged.connect(lambda _i: self._kind_changed())
        self.cmb_char = QComboBox()
        self.spin_target = QDoubleSpinBox()
        self.spin_target.setDecimals(0)
        self.spin_target.setRange(0, 10 ** 12)
        self.spin_target.setGroupSeparatorShown(True)
        self.lbl_unit = QLabel()
        target = QHBoxLayout()
        target.addWidget(self.spin_target, 1)
        target.addWidget(self.lbl_unit)
        self.spin_days = QSpinBox()
        self.spin_days.setRange(1, 365)
        self.spin_days.setValue(goal_rules.DEFAULT_DAYS)
        for key, widget in (("goals_lbl_kind", self.cmb_kind), ("goals_lbl_stat", self.cmb_stat), ("goals_lbl_for", self.cmb_char),
                            ("goals_lbl_target", target), ("goals_lbl_days", self.spin_days)):
            form.addRow(window._text(QLabel(), "setText", key), widget)
        self.btn_add = window._text(QPushButton(), "setText", "goals_btn_add")
        self.btn_add.setObjectName("primary")
        self.btn_add.clicked.connect(lambda _checked=False: self.add())
        form.addRow(self.btn_add)
        lay.addWidget(box)

        self.lst = QListWidget()
        lay.addWidget(self.lst, 1)
        bar = QHBoxLayout()
        self.btn_remove = window._text(QPushButton(), "setText", "goals_btn_remove")
        self.btn_remove.clicked.connect(lambda _checked=False: self.remove())
        bar.addWidget(self.btn_remove)
        self.lbl_status = QLabel()
        self.lbl_status.setObjectName("hint")
        self.lbl_status.setWordWrap(True)
        bar.addWidget(self.lbl_status, 1)
        lay.addLayout(bar)
        window.action_buttons += [self.btn_add, self.btn_remove]
        self.label_kinds()

    def label_kinds(self):
        """The names of the kinds of goal in the language of the program (the choice stays)."""
        keep = self.cmb_kind.currentData()
        self.cmb_kind.blockSignals(True)
        self.cmb_kind.clear()
        for kind, text in (("stat", t("goals_kind_stat")), ("played", t("goals_kind_played")), ("level", t("goals_kind_level")),
                           ("gold", t("goals_kind_gold"))):
            self.cmb_kind.addItem(text, kind)
        self.cmb_kind.setCurrentIndex(max(0, self.cmb_kind.findData(keep)))
        self.cmb_kind.blockSignals(False)
        self._kind_changed()

    def _factor(self, kind, stat):
        """What one typed unit is in the stored value."""
        if kind == "stat" and stat in (self.choices or {}).get("coin", ()):
            return UNITS["gold"]
        return UNITS.get(kind, 1)

    def _kind_changed(self):
        kind = self.cmb_kind.currentData()
        self.cmb_stat.setEnabled(kind == "stat")
        factor = self._factor(kind, self.cmb_stat.currentData())
        self.lbl_unit.setText(t("goals_unit_gold") if factor == UNITS["gold"] else t("goals_unit_hours") if kind == "played" else "")

    def show_choices(self, variant, choices):
        """The statistics and characters of a game version (None: no data) and its goals."""
        if (variant, choices) != (self.variant, self.choices):
            self.variant, self.choices = variant, choices
            self.cmb_stat.blockSignals(True)
            self.cmb_stat.clear()
            for stat_id, label in (choices or {}).get("stats", []):
                self.cmb_stat.addItem(label, stat_id)
                name, category = choices.get("parts", {}).get(stat_id, (None, ""))
                if name is not None:
                    self.cmb_stat.setItemData(self.cmb_stat.count() - 1, name, SuggestionDelegate.NAME)
                    self.cmb_stat.setItemData(self.cmb_stat.count() - 1, category, SuggestionDelegate.DETAIL)
            self.cmb_stat.blockSignals(False)
            self.cmb_char.clear()
            self.cmb_char.addItem(t("goals_account"), "")
            for value, label in (choices or {}).get("values", {}).get("faction", []):
                if value:                                           # not the group "unknown"
                    self.cmb_char.addItem(t("goals_faction", name=label), FACTION + value)
            for key, label in (choices or {}).get("values", {}).get("char", []):
                self.cmb_char.addItem(label, key)
            self.lbl_status.setText("" if choices else t("top5_no_data"))
            self._kind_changed()
        self._fill_list()

    def _row_text(self, goal):
        choices = self.choices or {}
        kind = goal["kind"]
        if kind == "stat":
            name = choices.get("parts", {}).get(goal.get("stat"), (f"#{goal.get('stat')}", ""))[0]
        else:
            name = self.cmb_kind.itemText(self.cmb_kind.findData(kind))
        key = goal.get("char") or ""
        values = choices.get("values", {})
        faction = goal.get("faction")
        if key:
            who = dict(values.get("char", [])).get(key, key)
        elif faction:
            who = t("goals_faction", name=dict(values.get("faction", [])).get(faction, faction))
        else:
            who = t("goals_account")
        factor = self._factor(kind, goal.get("stat"))
        target = numfmt.number(goal["target"] / factor, i18n.get_language())
        unit = t("goals_unit_gold") if factor == UNITS["gold"] else t("goals_unit_hours") if kind == "played" else ""
        return t("goals_row", name=name, who=who, target=f"{target} {unit}".strip(), days=goal["days"])

    def _fill_list(self):
        self.lst.clear()
        for goal in self.window.cfg["goals"].get(self.variant, []):
            self.lst.addItem(self._row_text(goal))

    def add(self):
        """Adds the goal the fields describe to the settings of the shown game version and writes its page again."""
        if self.window._busy:
            return
        if self.choices is None or self.variant is None:
            dialogs.info(self.window, t("top5_no_data"))
            return
        kind, stat = self.cmb_kind.currentData(), None
        if kind == "stat":
            index = self.window._resolve(self.cmb_stat)
            if index < 0:
                self.lbl_status.setText(t("goals_need_stat"))
                return
            self.cmb_stat.setCurrentIndex(index)
            stat = self.cmb_stat.itemData(index)
        if self.spin_target.value() <= 0:
            self.lbl_status.setText(t("goals_need_target"))
            return
        who = self.cmb_char.currentData() or ""
        faction = who[len(FACTION):] if who.startswith(FACTION) else ""
        goal = {"kind": kind, "char": "" if faction else who, "faction": faction, "target": round(self.spin_target.value()) * self._factor(kind, stat),
                "days": self.spin_days.value()}
        if kind == "stat":
            goal["stat"] = stat
        self._store(self.window.cfg["goals"].get(self.variant, []) + config.clean_goals([goal]))
        self.spin_target.setValue(0)

    def remove(self):
        """Takes the marked goal out of the settings and writes the page again."""
        goals = list(self.window.cfg["goals"].get(self.variant, []))
        row = self.lst.currentRow()
        if self.window._busy or not 0 <= row < len(goals):
            return
        del goals[row]
        self._store(goals)

    def _store(self, goals):
        if goals:
            self.window.cfg["goals"][self.variant] = goals
        else:
            self.window.cfg["goals"].pop(self.variant, None)
        self.window.save()
        self._fill_list()
        self.lbl_status.setText(t("log_goals_saved", variant=self.variant, count=len(goals)))
        self.window.write(self.lbl_status.text(), "ok")
        self.window.goals_changed(self.variant)
