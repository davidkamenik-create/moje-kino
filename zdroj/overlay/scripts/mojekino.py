# -*- coding: utf-8 -*-
"""Pomocník skinu Moje kino.

Skin si drží řady hlavní stránky a zdroje vyhledávání v Skin.String:
    mk.rowN.label / mk.rowN.path / mk.rowN.type        (N = 1..ROWS)
    mk.searchN.label / mk.searchN.path                 (N = 1..SEARCHES, path končí na "q=")
Tenhle skript je jen upravuje (dialogy v Nastavení skinu) a spouští hledání.
Spouští se z XML skinu: RunScript(special://skin/scripts/mojekino.py,<akce>[,<číslo>])

Další doplněk přidáš dvěma způsoby:
  1. kdokoli: Nastavení → Přidat řadu → Jiný doplněk → proklikat se ke složce,
  2. natrvalo: doplnit záznam do PROVIDERS níže (výchozí řady + adresy hledání).
"""
import json
import sys
import urllib.parse

import xbmc
import xbmcgui

ROWS = 12
SEARCHES = 6
SEARCH_WINDOW = 1120
TYPES = (("movie", "Filmy"), ("series", "Seriály"), ("mixed", "Filmy i seriály"))

# Známé doplňky: výchozí řady a hledání. Přehrává se vždy přes doplněk samotný
# (u Nokturna tedy zůstává Pokračovat ve sledování, synchronizace i Home Assistant).
PROVIDERS = {
    "plugin.video.nokturno": {
        "name": "Nokturno",
        "rows": (
            ("Pokračovat ve sledování", "plugin://plugin.video.nokturno/?action=continue", "mixed"),
            ("Můj seznam", "plugin://plugin.video.nokturno/?action=favourites", "mixed"),
            ("Nejsledovanější filmy",
             "plugin://plugin.video.nokturno/?action=catalog&type=movie&catalog=nejsledovanejsi&src=trend", "movie"),
            ("Pro tebe – filmy", "plugin://plugin.video.nokturno/?action=foryou&type=movie", "movie"),
            ("Nejsledovanější seriály",
             "plugin://plugin.video.nokturno/?action=catalog&type=series&catalog=nejsledovanejsi&src=trend", "series"),
            ("Pro tebe – seriály", "plugin://plugin.video.nokturno/?action=foryou&type=series", "series"),
        ),
        "search": (
            ("Filmy", "plugin://plugin.video.nokturno/?action=search_run&type=movie&q="),
            ("Seriály", "plugin://plugin.video.nokturno/?action=search_run&type=series&q="),
        ),
    },
}

DIALOG = xbmcgui.Dialog()
HOME = xbmcgui.Window(10000)


def log(msg):
    xbmc.log("[skin.mojekino] %s" % msg, xbmc.LOGINFO)


# ------------------------------------------------------------------ Skin.String

def _quote(value):
    return '"%s"' % str(value).replace("\\", "\\\\").replace('"', '\\"')


def get(name):
    return xbmc.getInfoLabel("Skin.String(%s)" % name)


def put(name, value):
    if value:
        xbmc.executebuiltin("Skin.SetString(%s,%s)" % (name, _quote(value)), True)
    else:
        xbmc.executebuiltin("Skin.Reset(%s)" % name, True)


def read(kind):
    """kind = "row" | "search" → seznam dictů (jen vyplněné, v pořadí)."""
    count = ROWS if kind == "row" else SEARCHES
    fields = ("label", "path", "type") if kind == "row" else ("label", "path")
    out = []
    for n in range(1, count + 1):
        item = {f: get("mk.%s%d.%s" % (kind, n, f)) for f in fields}
        if item["path"]:
            out.append(item)
    return out


def write(kind, items):
    count = ROWS if kind == "row" else SEARCHES
    fields = ("label", "path", "type") if kind == "row" else ("label", "path")
    for n in range(1, count + 1):
        item = items[n - 1] if n <= len(items) else {}
        for f in fields:
            put("mk.%s%d.%s" % (kind, n, f), item.get(f, ""))


def add(kind, item):
    items = read(kind)
    limit = ROWS if kind == "row" else SEARCHES
    if any(i["path"] == item["path"] for i in items):
        return False
    if len(items) >= limit:
        DIALOG.notification("Moje kino", "Víc už se nevejde (maximum je %d)." % limit, xbmcgui.NOTIFICATION_WARNING)
        return False
    items.append(item)
    write(kind, items)
    return True


# ------------------------------------------------------------------ doplňky

def has_addon(addon_id):
    return bool(xbmc.getCondVisibility("System.HasAddon(%s)" % addon_id))


def rpc(method, **params):
    req = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    res = json.loads(xbmc.executeJSONRPC(json.dumps(req)))
    if "error" in res:
        log("JSON-RPC %s: %s" % (method, res["error"]))
        return {}
    return res.get("result", {})


def video_addons():
    res = rpc("Addons.GetAddons", type="xbmc.addon.video", enabled=True, properties=["name"])
    return sorted(((a["addonid"], a.get("name") or a["addonid"]) for a in res.get("addons", [])),
                  key=lambda a: a[1].lower())


def apply_preset(addon_id, quiet=False):
    prov = PROVIDERS.get(addon_id)
    if not prov or not has_addon(addon_id):
        return 0
    added = 0
    for label, path, ctype in prov["rows"]:
        added += add("row", {"label": label, "path": path, "type": ctype})
    for label, path in prov.get("search", ()):
        added += add("search", {"label": "%s – %s" % (label, prov["name"]), "path": path})
    if not quiet:
        DIALOG.notification("Moje kino", "%s: přidáno %d položek" % (prov["name"], added))
    return added


def pick_type(default="mixed"):
    labels = [t[1] for t in TYPES]
    pre = [t[0] for t in TYPES].index(default) if default in [t[0] for t in TYPES] else 2
    i = DIALOG.select("Co řada obsahuje?", labels, preselect=pre)
    return TYPES[i][0] if i >= 0 else None


def browse(addon_id, addon_name):
    """Proklikání složek doplňku; vrátí (název, cesta) vybrané složky nebo None."""
    stack = [(addon_name, "plugin://%s/" % addon_id)]
    while stack:
        label, path = stack[-1]
        busy = xbmcgui.DialogProgressBG()
        busy.create("Moje kino", "Načítám %s…" % label)
        try:
            res = rpc("Files.GetDirectory", directory=path, media="files", properties=["title"])
        finally:
            busy.close()
        folders = [f for f in res.get("files", []) if f.get("filetype") == "directory"]
        options = ["[B]+ Přidat „%s“ jako řadu[/B]" % label] + [f.get("label") or f.get("title") or "?" for f in folders]
        i = DIALOG.select(label, options)
        if i < 0:
            stack.pop()
            continue
        if i == 0:
            return label, path
        f = folders[i - 1]
        stack.append((f.get("label") or f.get("title") or "?", f["file"]))
    return None


# ------------------------------------------------------------------ akce

def act_init():
    """Výchozí řady při prvním spuštění. Dokud žádný známý doplněk (Nokturno) není
    nainstalovaný, nic se neuloží a zkusí se to při dalším otevření hlavní stránky znovu."""
    if get("mk.init"):
        return
    added = sum(apply_preset(addon_id, quiet=True) for addon_id in PROVIDERS)
    if added or read("row"):
        xbmc.executebuiltin("Skin.SetString(mk.init,1)", True)
    else:
        xbmc.executebuiltin("SetFocus(9001)")


def act_addrow():
    known = [(a, PROVIDERS[a]["name"]) for a in PROVIDERS if has_addon(a)]
    options = ["%s – výchozí řady" % name for _, name in known] + ["Vybrat složku z doplňku…"]
    i = DIALOG.select("Přidat řadu", options)
    if i < 0:
        return
    if i < len(known):
        addon_id = known[i][0]
        current = {r["path"] for r in read("row")}
        rows = [r for r in PROVIDERS[addon_id]["rows"] if r[1] not in current]
        if not rows:
            DIALOG.notification("Moje kino", "Všechny výchozí řady už máš.")
            return
        sel = DIALOG.multiselect("Které řady přidat?", [r[0] for r in rows], preselect=list(range(len(rows))))
        for j in sel or []:
            add("row", {"label": rows[j][0], "path": rows[j][1], "type": rows[j][2]})
        return
    addons = video_addons()
    if not addons:
        DIALOG.ok("Moje kino", "Nemáš nainstalovaný žádný video doplněk.")
        return
    j = DIALOG.select("Z kterého doplňku?", [a[1] for a in addons])
    if j < 0:
        return
    picked = browse(*addons[j])
    if not picked:
        return
    label = DIALOG.input("Název řady", picked[0]) or picked[0]
    ctype = pick_type()
    if ctype and add("row", {"label": label, "path": picked[1], "type": ctype}):
        DIALOG.notification("Moje kino", "Řada „%s“ přidána" % label)


def act_addsearch():
    presets = []
    for addon_id, prov in PROVIDERS.items():
        if has_addon(addon_id):
            presets += [("%s – %s" % (label, prov["name"]), path) for label, path in prov.get("search", ())]
    current = {s["path"] for s in read("search")}
    presets = [p for p in presets if p[1] not in current]
    options = [p[0] for p in presets] + ["Zadat adresu ručně…"]
    i = DIALOG.select("Přidat vyhledávání", options)
    if i < 0:
        return
    if i < len(presets):
        add("search", {"label": presets[i][0], "path": presets[i][1]})
        return
    path = DIALOG.input("Adresa hledání (hledaný text se připojí na konec)", "plugin://")
    if not path or path == "plugin://":
        return
    label = DIALOG.input("Název (např. Filmy – Můj doplněk)")
    add("search", {"label": label or path, "path": path})


def act_edit(kind, n):
    items = read(kind)
    if not 1 <= n <= len(items):
        return
    item = items[n - 1]
    options = ["Přejmenovat", "Posunout výš", "Posunout níž", "Odebrat"]
    if kind == "row":
        options.insert(1, "Změnit typ (teď: %s)" % dict(TYPES).get(item.get("type"), "?"))
    i = DIALOG.select(item["label"], options)
    if i < 0:
        return
    choice = options[i]
    if choice == "Přejmenovat":
        item["label"] = DIALOG.input("Nový název", item["label"]) or item["label"]
    elif choice.startswith("Změnit typ"):
        item["type"] = pick_type(item.get("type")) or item.get("type")
    elif choice == "Posunout výš" and n > 1:
        items[n - 2], items[n - 1] = items[n - 1], items[n - 2]
    elif choice == "Posunout níž" and n < len(items):
        items[n], items[n - 1] = items[n - 1], items[n]
    elif choice == "Odebrat":
        if not DIALOG.yesno("Moje kino", "Odebrat „%s“?" % item["label"]):
            return
        items.pop(n - 1)
    write(kind, items)


def act_reset():
    if not DIALOG.yesno("Moje kino", "Vrátit řady a vyhledávání na výchozí nastavení?"):
        return
    write("row", [])
    write("search", [])
    xbmc.executebuiltin("Skin.Reset(mk.init)", True)
    act_init()
    DIALOG.notification("Moje kino", "Hotovo")


def act_search():
    if not read("search"):
        DIALOG.ok("Moje kino", "Nemáš nastavené žádné vyhledávání. Přidej ho v Nastavení → Přidat vyhledávání.")
        return
    query = DIALOG.input("Hledat film nebo seriál", HOME.getProperty("mk.querylabel"))
    if query and query.strip():
        query = query.strip()
        HOME.setProperty("mk.querylabel", query)
        HOME.setProperty("mk.query", urllib.parse.quote_plus(query))
    if not xbmc.getCondVisibility("Window.IsActive(%d)" % SEARCH_WINDOW) and HOME.getProperty("mk.query"):
        xbmc.executebuiltin("ActivateWindow(%d)" % SEARCH_WINDOW)


def main(args):
    action = args[0] if args else ""
    num = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
    if action == "init":
        act_init()
    elif action == "preset" and len(args) > 1:
        apply_preset(args[1])
    elif action == "addrow":
        act_addrow()
    elif action == "addsearch":
        act_addsearch()
    elif action == "editrow":
        act_edit("row", num)
    elif action == "editsearch":
        act_edit("search", num)
    elif action == "reset":
        act_reset()
    elif action == "search":
        act_search()
    else:
        log("neznámá akce: %r" % (args,))


if __name__ == "__main__":
    main(sys.argv[1:])
