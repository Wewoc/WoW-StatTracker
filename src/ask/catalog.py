#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# catalog.py
# StatTracker - the tools as a model is offered them (name, description, JSON schema of the arguments) and the one way to
# call them: call() checks the arguments and always returns a dict, an "error" entry instead of a raised exception for
# anything a model can get wrong. Needs access and answers.

from ask import access
from ask import answers
from rules import group_rules

_VERSION = ("version", "game version, only if the user names one")
_CHARACTER = ("character", "name of one character; leave out for all characters")


def _tool(name, function, description, required=(), optional=(), choices=None):
    properties = {}
    for argument, text in (*required, *optional):
        properties[argument] = {"type": "string", "description": text}
        if argument in (choices or {}):
            properties[argument]["enum"] = list(choices[argument])
    return {"name": name, "function": function, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": [argument for argument, _ in required]}}


TOOLS = (
    _tool("list_characters", answers.list_characters,
          "Lists the player's characters with class, level, race, faction and the date of the last scan.",
          optional=(_VERSION,)),
    _tool("find_stats", answers.find_stats,
          "Finds statistics by words of their name or category and returns their ids. " + answers.NAMES_NOTE + ".",
          required=(("query", "words to search for"),), optional=(_VERSION,)),
    _tool("stat_history", answers.stat_history,
          "The value of one statistic of one character at every scan, oldest first.",
          required=(("character", "name of the character"), ("stat", "name or id of the statistic")), optional=(_VERSION,)),
    _tool("compare_characters", answers.compare_characters,
          "The newest value of one statistic for every character, highest first. Use it for who has the most or the least of "
          "something.",
          required=(("stat", "name or id of the statistic"),), optional=(_VERSION,)),
    _tool("changes_since", answers.changes_since,
          "What changed since a day, already computed. Without stat: level, played time and how many statistics changed per "
          "category. With stat (words of a name or category): before, now and difference.",
          required=(("since", "the day, YYYY-MM-DD"),),
          optional=(_CHARACTER, ("stat", "statistic or category to look at"), _VERSION,
                    ("combine", "only if the user asks for one figure over several characters; never for 'highest ...' statistics with sum")),
          choices={"combine": group_rules.AGGREGATES}),
    _tool("sessions", answers.sessions,
          "Play sessions: number, time, AFK time and money, for a period if since or until are given.",
          optional=(_CHARACTER, ("since", "first day, YYYY-MM-DD"), ("until", "last day, YYYY-MM-DD"), _VERSION)),
)
BY_NAME = {tool["name"]: tool for tool in TOOLS}


def call(sources, name, arguments=None):
    """The answer of one tool call as a dict. `sources` are access.Source, `arguments` what the model sent."""
    tool = BY_NAME.get(name)
    if tool is None:
        return {"error": f"there is no tool {name!r}", "tools": list(BY_NAME)}
    if arguments is not None and not isinstance(arguments, dict):
        return {"error": "the arguments have to be an object"}
    known = tool["parameters"]["properties"]
    given = {key: value for key, value in (arguments or {}).items() if value not in (None, "")}
    unknown = sorted(set(given) - set(known))
    if unknown:
        return {"error": f"unknown argument {', '.join(unknown)}", "arguments": list(known)}
    missing = [key for key in tool["parameters"]["required"] if key not in given]
    if missing:
        return {"error": f"missing argument {', '.join(missing)}", "arguments": list(known)}
    wrong = [key for key, value in given.items() if isinstance(value, bool) or not isinstance(value, (str, int))]
    if wrong:
        return {"error": f"{', '.join(wrong)} has to be text"}
    try:
        return tool["function"](sources, **{key: str(value) for key, value in given.items()})
    except access.Refusal as exc:
        return {"error": str(exc), **exc.details}
