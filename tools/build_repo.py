#!/usr/bin/env python3
"""Sestaví Kodi repozitář z doplňků v tomto repozitáři.

Použití (z kořene repozitáře):  python3 tools/build_repo.py

Vstupy:
  repository.mojekino/   zdroj doplňku repozitáře (addon.xml, icon.png)
  doplnky/*.zip          hotové ZIPy doplňků (např. skin.mojekino-1.0.1.zip);
                         z každého ID se bere jen nejvyšší verze

Výstupy (vše generované, needitovat ručně):
  repo/<id>/<id>-<verze>.zip + ikona/fanart   pro Kodi (datadir)
  repo/addons.xml, repo/addons.xml.md5        index doplňků
  repository.mojekino-<verze>.zip             ke stažení / instalaci ze ZIP
  index.html                                  výpis pro Kodi zdroj (GitHub Pages)

Nová verze doplňku: zvyš version v jeho addon.xml, dej ZIP do doplnky/,
spusť tento skript a commitni vše. Kodi si aktualizaci stáhne samo.
"""
import hashlib
import io
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_SRC = os.path.join(ROOT, "repository.mojekino")
INPUT = os.path.join(ROOT, "doplnky")
OUT = os.path.join(ROOT, "repo")


def vkey(v):
    return [int(p) if p.isdigit() else p for p in re.split(r"[.\-~]", v)]


def zip_dir(src, addon_id):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(src):
            for f in sorted(files):
                full = os.path.join(base, f)
                rel = os.path.relpath(full, src)
                z.write(full, f"{addon_id}/{rel}")
    return buf.getvalue()


def read_addon_xml(zdata):
    with zipfile.ZipFile(io.BytesIO(zdata)) as z:
        names = [n for n in z.namelist() if re.fullmatch(r"[^/]+/addon\.xml", n)]
        if len(names) != 1:
            raise SystemExit("ZIP musí obsahovat právě jeden <id>/addon.xml")
        raw = z.read(names[0])
        root = ET.fromstring(raw)
        assets = {}
        for tag in ("icon", "fanart"):
            el = root.find(f".//extension[@point='xbmc.addon.metadata']/assets/{tag}")
            if el is not None and el.text:
                member = f"{root.get('id')}/{el.text.strip()}"
                if member in z.namelist():
                    assets[el.text.strip()] = z.read(member)
        return root, raw, assets


def main():
    addons = {}  # id -> (version, zipbytes)

    tree = ET.parse(os.path.join(REPO_SRC, "addon.xml"))
    rid, rver = tree.getroot().get("id"), tree.getroot().get("version")
    addons[rid] = (rver, zip_dir(REPO_SRC, rid))

    for f in sorted(os.listdir(INPUT)) if os.path.isdir(INPUT) else []:
        if not f.endswith(".zip"):
            continue
        data = open(os.path.join(INPUT, f), "rb").read()
        root, _, _ = read_addon_xml(data)
        aid, ver = root.get("id"), root.get("version")
        if aid not in addons or vkey(ver) > vkey(addons[aid][0]):
            addons[aid] = (ver, data)

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)

    parts = []
    for aid in sorted(addons):
        ver, data = addons[aid]
        root, raw, assets = read_addon_xml(data)
        d = os.path.join(OUT, aid)
        os.makedirs(d)
        open(os.path.join(d, f"{aid}-{ver}.zip"), "wb").write(data)
        for rel, content in assets.items():
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(content)
        text = raw.decode("utf-8")
        text = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", text)
        parts.append(text.strip())
        print(f"  {aid} {ver}")

    xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n' + "\n".join(parts) + "\n</addons>\n"
    open(os.path.join(OUT, "addons.xml"), "w", encoding="utf-8").write(xml)
    open(os.path.join(OUT, "addons.xml.md5"), "w").write(hashlib.md5(xml.encode("utf-8")).hexdigest())

    for f in os.listdir(ROOT):
        if re.fullmatch(r"repository\.mojekino-.*\.zip", f):
            os.remove(os.path.join(ROOT, f))
    repo_zip = f"{rid}-{rver}.zip"
    open(os.path.join(ROOT, repo_zip), "wb").write(addons[rid][1])

    links = [repo_zip]
    html = "<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>Moje kino</title></head><body>\n"
    html += "<h1>Moje kino – Kodi repozitář</h1>\n"
    html += "\n".join(f'<a href="{l}">{os.path.basename(l)}</a><br>' for l in links)
    html += "\n</body></html>\n"
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(html)
    print("Hotovo. Commitni repo/, index.html a " + repo_zip)


if __name__ == "__main__":
    sys.exit(main())
