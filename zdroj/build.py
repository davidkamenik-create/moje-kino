#!/usr/bin/env python3
"""Moje kino – skin pro Kodi 21 ve stylu streamovacích aplikací.

Vezme Estuary (výchozí skin Kodi 21, připnutý commit) a postaví z něj samostatný
skin `skin.mojekino`. Ostatní okna (přehrávač, dialogy, nastavení Kodi) zůstávají
z Estuary, mění se:

- hlavní stránka: nahoře velký náhled vybraného titulu, pod ním řady plakátů,
  záložky Domů / Filmy / Seriály / Hledat / Nastavení,
- vlastní okno Hledat (1120): jeden dotaz, výsledky ze všech zapnutých doplňků,
- vlastní okno Nastavení (1121): řady a vyhledávání se nastavují tady, z libovolného
  video doplňku (výchozí řady pro Nokturno),
- barvy (černá a červená).

Obsah řad i přehrávání jde vždy přes samotný doplněk (plugin://…), takže u Nokturna
zůstává Pokračovat ve sledování, synchronizace mezi televizemi i Home Assistant.

    python3 build.py                 # zip do dist/
    python3 build.py --dir /tmp/sk   # jen rozbalený skin
    python3 build.py --src ~/xbmc/addons/skin.estuary
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VERSION = "1.0.4"
ADDON_ID = "skin.mojekino"
NAME = "Moje kino"
GUI_VERSION = "5.17.0"   # Kodi 21 Omega
ESTUARY_COMMIT = "f8815ee40f49a700c047982d752be4b2a61420e2"   # xbmc/xbmc Omega, Estuary 4.0.0
HERE = Path(__file__).resolve().parent
OVERLAY = HERE / "overlay"

ROWS = 12          # řady na hlavní stránce (Skin.String mk.rowN.*)
SEARCHES = 6       # zdroje hledání (mk.searchN.*)
SEARCH_WIN = 1120
SETTINGS_WIN = 1121
SCRIPT = "special://skin/scripts/mojekino.py"
RED = "FFE50914"
TYPE_LABELS = {"movie": "Filmy", "series": "Seriály", "mixed": "Filmy i seriály"}

COLORS = {
    "primary_background": "FF141414",
    "secondary_background": "33E50914",
    "dialog_tint": "FF181818",
    "background": "FF000000",
    "bg_image": "FF808080",
    "bg_overlay": "20FFFFFF",
    "black": "FF000000",
    "white": "FFF0F0F0",
    "grey": "FFA0A0A0",
    "blue": "FFE50914",
    "red": "FFE50914",
    "button_focus": "FFE50914",
    "button_alt_focus": "80E50914",
    "text_shadow": "22000000",
    "border_alpha": "60FFFFFF",
    "disabled": "40FFFFFF",
    "selected": "FFFFFFFF",
    "invalid": "FFFF0000",
}


def run(*a, cwd=None):
    subprocess.run(a, cwd=cwd, check=True, capture_output=True)


def fetch_estuary(dest):
    run("git", "init", "-q", cwd=dest)
    run("git", "remote", "add", "origin", "https://github.com/xbmc/xbmc.git", cwd=dest)
    run("git", "sparse-checkout", "set", "addons/skin.estuary", cwd=dest)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", ESTUARY_COMMIT, cwd=dest)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=dest)
    return Path(dest) / "addons" / "skin.estuary"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# ---------------------------------------------------------------- obrázky

def make_media(skin):
    m = skin / "media" / "mojekino"
    m.mkdir(parents=True, exist_ok=True)
    w, h = 1920, 1080
    # zleva doprava: černá → průhledná (pod textem náhledu)
    g = Image.new("RGBA", (w, 1))
    for x in range(w):
        t = min(1.0, x / (w * 0.62))
        g.putpixel((x, 0), (0, 0, 0, int(255 * (1 - t) ** 1.4 * 0.95)))
    g.resize((w, 8)).save(m / "grad_left.png")
    # zdola nahoru: černá → průhledná (pod řadami)
    g = Image.new("RGBA", (1, h))
    for y in range(h):
        t = y / h
        a = 0 if t < 0.35 else min(1.0, (t - 0.35) / 0.3)
        g.putpixel((0, y), (0, 0, 0, int(255 * a)))
    g.resize((8, h)).save(m / "grad_bottom.png")
    # nahoře pod lištou
    g = Image.new("RGBA", (1, 200))
    for y in range(200):
        g.putpixel((0, y), (0, 0, 0, int(200 * (1 - y / 200))))
    g.resize((8, 200)).save(m / "grad_top.png")
    # zaoblený obdélník (tlačítka, rámeček plakátu)
    def rounded(name, size, radius, fill=None, outline=None, width=0):
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle((0, 0, size - 1, size - 1), radius, fill=fill,
                                              outline=outline, width=width)
        img.save(m / name)
    rounded("btn.png", 64, 14, fill=(255, 255, 255, 255))
    rounded("frame.png", 64, 12, outline=(255, 255, 255, 255), width=5)
    rounded("poster_bg.png", 64, 10, fill=(255, 255, 255, 255))
    mask = Image.new("RGBA", (POSTER_W * 2, POSTER_H * 2), (0, 0, 0, 0))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, POSTER_W * 2 - 1, POSTER_H * 2 - 1), 20, fill=(255, 255, 255, 255))
    mask.save(m / "poster_mask.png")
    Image.new("RGBA", (8, 8), (255, 255, 255, 255)).save(m / "white.png")


def make_icon(skin):
    res = skin / "resources"
    for f in res.glob("screenshot-*.jpg"):
        f.unlink()
    size = 512
    img = Image.new("RGB", (size, size), (12, 12, 12))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 60, 452, 452), 60, fill=(229, 9, 20))
    d.polygon([(205, 160), (205, 352), (365, 256)], fill=(255, 255, 255))
    img.save(res / "icon.png")
    fan = Image.new("RGB", (1920, 1080), (0, 0, 0))
    dd = ImageDraw.Draw(fan)
    for x in range(1920):
        c = int(60 * max(0, 1 - x / 1300))
        dd.line([(x, 0), (x, 1080)], fill=(c, 0, 0))
    fan.save(res / "fanart.jpg", quality=85)


# ---------------------------------------------------------------- XML

HERO_VARS = {
    # název: [(podmínka nebo None, hodnota)], "C" = Container(id) řady
    "Backdrop": [("!String.IsEmpty(C.ListItem.Art(fanart))", "$INFO[C.ListItem.Art(fanart)]"),
                 ("!String.IsEmpty(C.ListItem.Art(tvshow.fanart))", "$INFO[C.ListItem.Art(tvshow.fanart)]"),
                 (None, "$INFO[C.ListItem.Art(thumb)]")],
    "Clearlogo": [("!String.IsEmpty(C.ListItem.Art(clearlogo))", "$INFO[C.ListItem.Art(clearlogo)]"),
                  (None, "$INFO[C.ListItem.Art(tvshow.clearlogo)]")],
    "Heading": [("!String.IsEmpty(C.ListItem.TVShowTitle)", "$INFO[C.ListItem.TVShowTitle]"),
                (None, "$INFO[C.ListItem.Label]")],
    "Sub": [("!String.IsEmpty(C.ListItem.TVShowTitle) + !String.IsEmpty(C.ListItem.Episode)",
             "$INFO[C.ListItem.Season,S,]$INFO[C.ListItem.Episode, E,] · $INFO[C.ListItem.Title]")],
    "Meta": [(None, "[COLOR FF46D369]$INFO[C.ListItem.Year][/COLOR]$INFO[C.ListItem.Rating,   ★ ,]"
                    "$INFO[C.ListItem.Duration(mins),   , min]$INFO[C.ListItem.Genre,   ,]")],
    "Plot": [(None, "$INFO[C.ListItem.Plot]")],
}


def _c(text, i):
    return text.replace("C.", f"Container({i}).")


def _vis(i):
    """Řada je vidět (skupina řady podle záložky a seznam s obsahem)."""
    return f"Control.IsVisible({i + 100}) + Control.IsVisible({i})"


def hero_variables(prefix, ids):
    """Proměnné pro velký náhled: z řady, která má fokus; bez fokusu v řadách (horní lišta)
    z první řady, která je v aktuální záložce vidět."""
    out = ""
    branches = [(i, f"Control.HasFocus({i})") for i in ids] + [(i, _vis(i)) for i in ids]
    for name, rules in HERO_VARS.items():
        vals = ""
        for i, gate in branches:
            for cond, value in rules:
                parts = [gate] + ([_c(cond, i)] if cond else [])
                vals += f'\n\t\t<value condition="{esc(" + ".join(parts))}">{esc(_c(value, i))}</value>'
            if all(cond for cond, _ in rules):
                # vybraná řada hodnotu nemá (film nemá číslo dílu) → prázdno, ne hodnota z jiné řady
                vals += f'\n\t\t<value condition="{esc(gate)}"></value>'
        out += f'\t<variable name="{prefix}{name}">{vals}\n\t</variable>\n'
    return out


def has_logo(ids):
    """Podmínka „titul v náhledu má logo“ (proměnná se v podmínce použít nedá)."""
    logo = lambda i: f"!String.IsEmpty(Container({i}).ListItem.Art(clearlogo))"
    focus = [f"[Control.HasFocus({i}) + {logo(i)}]" for i in ids]
    none = " + ".join(f"!Control.HasFocus({i})" for i in ids)
    first = []
    for k, i in enumerate(ids):
        before = "".join(f" + ![{_vis(j)}]" for j in ids[:k])
        first.append(f"[{none}{before} + {_vis(i)} + {logo(i)}]")
    return " | ".join(focus + first)


def hero(prefix, has_items, ids):
    """Pozadí a texty velkého náhledu (pod ním leží řady)."""
    return f"""
		<control type="image">
			<left>0</left><top>0</top><width>1920</width><height>1080</height>
			<texture>mojekino/white.png</texture>
			<colordiffuse>FF000000</colordiffuse>
		</control>
		<control type="image">
			<left>560</left><top>0</top><width>1360</width><height>765</height>
			<aspectratio>scale</aspectratio>
			<fadetime>350</fadetime>
			<texture background="true">$VAR[{prefix}Backdrop]</texture>
		</control>
		<control type="image">
			<left>560</left><top>0</top><width>1360</width><height>765</height>
			<texture>mojekino/grad_left.png</texture>
		</control>
		<control type="image">
			<left>0</left><top>0</top><width>1920</width><height>1080</height>
			<texture>mojekino/grad_bottom.png</texture>
		</control>
		<control type="image">
			<left>0</left><top>0</top><width>1920</width><height>200</height>
			<texture>mojekino/grad_top.png</texture>
		</control>
		<control type="group">
			<left>90</left><top>150</top>
			<visible>{has_items}</visible>
			<control type="image">
				<left>0</left><top>0</top><width>640</width><height>170</height>
				<aspectratio aligny="bottom" align="left">keep</aspectratio>
				<fadetime>200</fadetime>
				<texture background="true">$VAR[{prefix}Clearlogo]</texture>
				<visible>{esc(has_logo(ids))}</visible>
			</control>
			<control type="textbox">
				<left>0</left><top>40</top><width>1000</width><height>130</height>
				<font>font52_title</font>
				<textcolor>FFFFFFFF</textcolor>
				<shadowcolor>A0000000</shadowcolor>
				<aligny>bottom</aligny>
				<label>$VAR[{prefix}Heading]</label>
				<visible>![{esc(has_logo(ids))}]</visible>
			</control>
			<control type="label">
				<left>0</left><top>185</top><width>1000</width><height>40</height>
				<font>font27</font>
				<textcolor>FFFFFFFF</textcolor>
				<label>$VAR[{prefix}Sub]</label>
			</control>
			<control type="label">
				<left>0</left><top>225</top><width>1100</width><height>40</height>
				<font>font27</font>
				<textcolor>FFB3B3B3</textcolor>
				<label>$VAR[{prefix}Meta]</label>
			</control>
			<control type="textbox">
				<left>0</left><top>275</top><width>900</width><height>150</height>
				<font>font27</font>
				<textcolor>FFE5E5E5</textcolor>
				<shadowcolor>A0000000</shadowcolor>
				<label>$VAR[{prefix}Plot]</label>
				<autoscroll delay="8000" time="3000" repeat="10000">true</autoscroll>
			</control>
		</control>"""


POSTER_W, POSTER_H, GAP = 210, 315, 22


def poster_row(list_id, label, path, visible, up, down):
    w = POSTER_W + GAP
    return f"""
				<control type="group" id="{list_id + 100}">
					<height>440</height>
					<visible>{visible}</visible>
					<control type="label">
						<left>90</left><top>0</top><width>1500</width><height>50</height>
						<font>font32_title</font>
						<textcolor>FFE5E5E5</textcolor>
						<label>{label}</label>
					</control>
					<control type="label">
						<left>90</left><top>150</top><width>800</width><height>50</height>
						<font>font27</font>
						<textcolor>FF808080</textcolor>
						<label>Načítám…</label>
						<visible>Container({list_id}).IsUpdating + Integer.IsEqual(Container({list_id}).NumItems,0)</visible>
					</control>
					<control type="fixedlist" id="{list_id}">
						<left>75</left><top>55</top><width>1845</width><height>380</height>
						<orientation>horizontal</orientation>
						<onup>{up}</onup>
						<ondown>{down}</ondown>
						<focusposition>0</focusposition>
						<movement>0</movement>
						<scrolltime tween="cubic" easing="out">260</scrolltime>
						<preloaditems>2</preloaditems>
						<visible>Integer.IsGreater(Container({list_id}).NumItems,0) | Container({list_id}).IsUpdating</visible>
						<itemlayout width="{w}" height="380">
							<include content="MKPoster"><param name="focused" value="false"/></include>
						</itemlayout>
						<focusedlayout width="{w}" height="380">
							<include content="MKPoster"><param name="focused" value="true"/></include>
						</focusedlayout>
						<content target="videos" limit="40">{path}</content>
					</control>
				</control>"""


def includes_xml():
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<includes>
	<variable name="MKPosterArt">
		<value condition="!String.IsEmpty(ListItem.Art(poster))">$INFO[ListItem.Art(poster)]</value>
		<value condition="!String.IsEmpty(ListItem.Art(tvshow.poster))">$INFO[ListItem.Art(tvshow.poster)]</value>
		<value condition="!String.IsEmpty(ListItem.Art(thumb))">$INFO[ListItem.Art(thumb)]</value>
		<value>$INFO[ListItem.Icon]</value>
	</variable>
	<include name="MKPoster">
		<definition>
			<control type="group">
				<left>15</left><top>18</top>
				<animation effect="zoom" start="100" end="106" center="{POSTER_W // 2},{POSTER_H // 2}" time="160" condition="$PARAM[focused]">Conditional</animation>
				<control type="image">
					<width>{POSTER_W}</width><height>{POSTER_H}</height>
					<texture border="10">mojekino/poster_bg.png</texture>
					<colordiffuse>FF262626</colordiffuse>
				</control>
				<control type="label">
					<left>12</left><top>12</top><width>{POSTER_W - 24}</width><height>{POSTER_H - 24}</height>
					<font>font27</font>
					<align>center</align><aligny>center</aligny>
					<wrapmultiline>true</wrapmultiline>
					<textcolor>FFB3B3B3</textcolor>
					<label>$INFO[ListItem.Label]</label>
				</control>
				<control type="image">
					<width>{POSTER_W}</width><height>{POSTER_H}</height>
					<aspectratio>scale</aspectratio>
					<texture background="true" diffuse="mojekino/poster_mask.png">$VAR[MKPosterArt]</texture>
				</control>
				<control type="progress">
					<left>14</left><top>{POSTER_H - 18}</top><width>{POSTER_W - 28}</width><height>6</height>
					<texturebg colordiffuse="90808080">mojekino/white.png</texturebg>
					<midtexture colordiffuse="{RED}">mojekino/white.png</midtexture>
					<info>ListItem.PercentPlayed</info>
					<visible>Integer.IsGreater(ListItem.PercentPlayed,0)</visible>
				</control>
				<control type="image">
					<left>{POSTER_W - 44}</left><top>10</top><width>34</width><height>34</height>
					<texture>overlays/watched/OverlayWatched.png</texture>
					<visible>ListItem.IsPlaying | Integer.IsGreater(ListItem.PlayCount,0)</visible>
				</control>
				<control type="image">
					<left>-6</left><top>-6</top><width>{POSTER_W + 12}</width><height>{POSTER_H + 12}</height>
					<texture border="12">mojekino/frame.png</texture>
					<colordiffuse>FFFFFFFF</colordiffuse>
					<visible>$PARAM[focused] + Control.HasFocus($PARAM[list])</visible>
				</control>
				<control type="label">
					<left>-6</left><top>{POSTER_H + 8}</top><width>{POSTER_W + 12}</width><height>36</height>
					<font>font12</font>
					<align>center</align>
					<textcolor>FFE5E5E5</textcolor>
					<label>$INFO[ListItem.Label]</label>
					<visible>$PARAM[focused] + Control.HasFocus($PARAM[list])</visible>
				</control>
			</control>
		</definition>
	</include>
	<include name="MKNavButton">
		<param name="onclick2">noop</param>
		<definition>
			<control type="button" id="$PARAM[id]">
				<width>auto</width><height>60</height>
				<font>font27</font>
				<textoffsetx>26</textoffsetx>
				<textcolor>FFB3B3B3</textcolor>
				<focusedcolor>FF000000</focusedcolor>
				<align>center</align><aligny>center</aligny>
				<texturefocus border="14" colordiffuse="FFFFFFFF">mojekino/btn.png</texturefocus>
				<texturenofocus />
				<label>$PARAM[label]</label>
				<onclick>$PARAM[onclick]</onclick>
				<onclick>$PARAM[onclick2]</onclick>
			</control>
		</definition>
	</include>
	<include name="MKTopBar">
		<definition>
			<control type="label">
				<left>90</left><top>32</top><width>400</width><height>60</height>
				<font>font45_title</font>
				<textcolor>{RED}</textcolor>
				<label>[B]MOJE KINO[/B]</label>
			</control>
			<control type="label">
				<right>90</right><top>36</top><width>300</width><height>50</height>
				<font>font_clock</font>
				<align>right</align>
				<textcolor>FFE5E5E5</textcolor>
				<label>$INFO[System.Time]</label>
			</control>
		</definition>
	</include>
	<include name="MKSettingsButton">
		<definition>
			<control type="button" id="$PARAM[id]">
				<width>1100</width><height>72</height>
				<font>font27</font>
				<textoffsetx>30</textoffsetx>
				<textcolor>FFE5E5E5</textcolor>
				<focusedcolor>FF000000</focusedcolor>
				<aligny>center</aligny>
				<texturefocus border="14" colordiffuse="FFFFFFFF">mojekino/btn.png</texturefocus>
				<texturenofocus border="14" colordiffuse="FF262626">mojekino/btn.png</texturenofocus>
				<label>$PARAM[label]</label>
				<label2>$PARAM[label2]</label2>
				<onclick>$PARAM[onclick]</onclick>
				<visible>$PARAM[visible]</visible>
			</control>
		</definition>
	</include>
	<include name="MKSettingsHeader">
		<definition>
			<control type="label" id="$PARAM[id]">
				<width>1100</width><height>80</height>
				<font>font32_title</font>
				<aligny>bottom</aligny>
				<textcolor>{RED}</textcolor>
				<label>$PARAM[label]</label>
			</control>
		</definition>
	</include>
</includes>
"""


def fix_poster_include(xml, list_id):
    """MKPoster potřebuje id své řady (rámeček jen u řady s fokusem)."""
    return xml.replace('<param name="focused" value="true"/></include>',
                       f'<param name="focused" value="true"/><param name="list" value="{list_id}"/></include>', 1) \
              .replace('<param name="focused" value="false"/></include>',
                       f'<param name="focused" value="false"/><param name="list" value="{list_id}"/></include>', 1)


def home_xml():
    ids = [5000 + n for n in range(1, ROWS + 1)]
    rows = ""
    for n, lid in enumerate(ids, 1):
        t = f"Skin.String(mk.row{n}.type)"
        tab = "Window(home).Property(mk.tab)"
        vis = (f"!String.IsEmpty(Skin.String(mk.row{n}.path)) + [String.IsEmpty({tab})"
               f" | [String.IsEqual({tab},movie) + String.IsEqual({t},movie)]"
               f" | [String.IsEqual({tab},series) + String.IsEqual({t},series)]]")
        up = lid - 1 if n > 1 else 9000
        down = lid + 1 if n < ROWS else "noop"
        rows += fix_poster_include(poster_row(lid, f"$INFO[Skin.String(mk.row{n}.label)]",
                                              f"$INFO[Skin.String(mk.row{n}.path)]", vis, up, down), lid)
    any_rows = " | ".join(f"[Control.IsVisible({i + 100}) + Control.IsVisible({i})]" for i in ids)
    nav_xml = ""
    for nid, label, click, active in NAV:
        nav_xml += f"""
				<include content="MKNavButton">
					<param name="id" value="{nid}"/>
					<param name="label" value="$VAR[MKNav{nid}]"/>
					<param name="onclick" value="{esc(click)}"/>
					<param name="onclick2" value="{'SetFocus(5000)' if nid in (9001, 9002, 9003) else 'noop'}"/>
				</include>"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<window>
	<defaultcontrol always="true">5000</defaultcontrol>
	<onload condition="String.IsEmpty(Skin.String(mk.init))">RunScript({SCRIPT},init)</onload>
	<onload condition="String.IsEmpty(Skin.String(mk.row1.path))">SetFocus(9001)</onload>
	<backgroundcolor>FF000000</backgroundcolor>
	<controls>
		{hero("MKH", any_rows, ids)}
		<control type="grouplist" id="5000">
			<left>0</left><top>600</top><width>1920</width><height>480</height>
			<orientation>vertical</orientation>
			<itemgap>0</itemgap>
			<scrolltime tween="cubic" easing="out">300</scrolltime>
			<onup>9000</onup>
			<onback>9001</onback>
			<onleft>noop</onleft>
			{rows}
		</control>
		<control type="group">
			<visible>![{any_rows}]</visible>
			<visible>!Container(5001).IsUpdating</visible>
			<control type="label">
				<left>90</left><top>330</top><width>1500</width><height>60</height>
				<font>font45_title</font>
				<textcolor>FFFFFFFF</textcolor>
				<label>$VAR[MKEmptyTitle]</label>
			</control>
			<control type="textbox">
				<left>90</left><top>410</top><width>1200</width><height>200</height>
				<font>font27</font>
				<textcolor>FFB3B3B3</textcolor>
				<label>$VAR[MKEmptyText]</label>
			</control>
		</control>
		<include>MKTopBar</include>
		<control type="grouplist" id="9000">
			<left>460</left><top>32</top><width>1100</width><height>60</height>
			<orientation>horizontal</orientation>
			<itemgap>6</itemgap>
			<ondown>5000</ondown>
			{nav_xml}
		</control>
	</controls>
</window>
"""


def search_xml():
    ids = [6000 + n for n in range(1, SEARCHES + 1)]
    rows = ""
    for n, lid in enumerate(ids, 1):
        path = f"$INFO[Skin.String(mk.search{n}.path)]$INFO[Window(home).Property(mk.query)]"
        vis = f"!String.IsEmpty(Skin.String(mk.search{n}.path)) + !String.IsEmpty(Window(home).Property(mk.query))"
        up = lid - 1 if n > 1 else 100
        down = lid + 1 if n < SEARCHES else "noop"
        rows += fix_poster_include(poster_row(lid, f"$INFO[Skin.String(mk.search{n}.label)]", path, vis, up, down), lid)
    any_rows = " | ".join(f"[Control.IsVisible({i + 100}) + Control.IsVisible({i})]" for i in ids)
    updating = " | ".join(f"Container({i}).IsUpdating" for i in ids)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<window type="window" id="{SEARCH_WIN}">
	<defaultcontrol always="true">100</defaultcontrol>
	<onload condition="String.IsEmpty(Window(home).Property(mk.query))">RunScript({SCRIPT},search)</onload>
	<backgroundcolor>FF000000</backgroundcolor>
	<controls>
		{hero("MKS", any_rows, ids)}
		<control type="grouplist" id="6000">
			<left>0</left><top>600</top><width>1920</width><height>480</height>
			<orientation>vertical</orientation>
			<itemgap>0</itemgap>
			<scrolltime tween="cubic" easing="out">300</scrolltime>
			<onup>100</onup>
			{rows}
		</control>
		<control type="group">
			<visible>![{any_rows}] + ![{updating}]</visible>
			<control type="label">
				<left>90</left><top>330</top><width>1700</width><height>60</height>
				<font>font45_title</font>
				<textcolor>FFFFFFFF</textcolor>
				<label>$INFO[Window(home).Property(mk.querylabel),„,“: nic jsme nenašli]</label>
				<visible>!String.IsEmpty(Window(home).Property(mk.query))</visible>
			</control>
			<control type="label">
				<left>90</left><top>410</top><width>1500</width><height>50</height>
				<font>font27</font>
				<textcolor>FFB3B3B3</textcolor>
				<label>Zkus jiný název, nebo přidej další vyhledávání v Nastavení.</label>
			</control>
		</control>
		<include>MKTopBar</include>
		<control type="button" id="100">
			<left>460</left><top>32</top><width>1000</width><height>60</height>
			<font>font27</font>
			<textoffsetx>26</textoffsetx>
			<textcolor>FFE5E5E5</textcolor>
			<focusedcolor>FF000000</focusedcolor>
			<aligny>center</aligny>
			<texturefocus border="14" colordiffuse="FFFFFFFF">mojekino/btn.png</texturefocus>
			<texturenofocus border="14" colordiffuse="FF333333">mojekino/btn.png</texturenofocus>
			<label>$INFO[Window(home).Property(mk.querylabel),,]$VAR[MKSearchHint]</label>
			<onclick>RunScript({SCRIPT},search)</onclick>
			<ondown>6000</ondown>
		</control>
	</controls>
</window>
"""


def settings_xml():
    items = ""
    items += '\n\t\t\t\t<include content="MKSettingsHeader"><param name="id" value="191"/><param name="label" value="Řady na hlavní stránce"/></include>'
    for n in range(1, ROWS + 1):
        items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="{200 + n}"/>
					<param name="label" value="{n}.  $INFO[Skin.String(mk.row{n}.label)]"/>
					<param name="label2" value="$VAR[MKRowType{n}]"/>
					<param name="onclick" value="RunScript({SCRIPT},editrow,{n})"/>
					<param name="visible" value="!String.IsEmpty(Skin.String(mk.row{n}.path))"/>
				</include>"""
    items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="300"/>
					<param name="label" value="[B]+  Přidat řadu[/B]"/>
					<param name="label2" value="z Nokturna nebo jiného doplňku"/>
					<param name="onclick" value="RunScript({SCRIPT},addrow)"/>
					<param name="visible" value="String.IsEmpty(Skin.String(mk.row{ROWS}.path))"/>
				</include>"""
    items += '\n\t\t\t\t<include content="MKSettingsHeader"><param name="id" value="391"/><param name="label" value="Vyhledávání"/></include>'
    for n in range(1, SEARCHES + 1):
        items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="{400 + n}"/>
					<param name="label" value="$INFO[Skin.String(mk.search{n}.label)]"/>
					<param name="label2" value=""/>
					<param name="onclick" value="RunScript({SCRIPT},editsearch,{n})"/>
					<param name="visible" value="!String.IsEmpty(Skin.String(mk.search{n}.path))"/>
				</include>"""
    items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="500"/>
					<param name="label" value="[B]+  Přidat vyhledávání[/B]"/>
					<param name="label2" value=""/>
					<param name="onclick" value="RunScript({SCRIPT},addsearch)"/>
					<param name="visible" value="String.IsEmpty(Skin.String(mk.search{SEARCHES}.path))"/>
				</include>"""
    items += '\n\t\t\t\t<include content="MKSettingsHeader"><param name="id" value="591"/><param name="label" value="Doplňky"/></include>'
    extra = [
        (601, "Nastavení Nokturna", "", "Addon.OpenSettings(plugin.video.nokturno)", "System.HasAddon(plugin.video.nokturno)"),
        (602, "Otevřít Nokturno", "celé menu doplňku", "ActivateWindow(Videos,plugin://plugin.video.nokturno/,return)",
         "System.HasAddon(plugin.video.nokturno)"),
        (603, "Nainstalované doplňky", "", "ActivateWindow(AddonBrowser,addons://user/,return)", "true"),
        (604, "Instalovat doplněk", "ze ZIP nebo repozitáře", "ActivateWindow(AddonBrowser)", "true"),
    ]
    for i, label, label2, click, visible in extra:
        items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="{i}"/>
					<param name="label" value="{label}"/>
					<param name="label2" value="{label2}"/>
					<param name="onclick" value="{esc(click)}"/>
					<param name="visible" value="{visible}"/>
				</include>"""
    items += '\n\t\t\t\t<include content="MKSettingsHeader"><param name="id" value="691"/><param name="label" value="Ostatní"/></include>'
    other = [
        (701, "Nastavení Kodi", "", "ActivateWindow(Settings)"),
        (702, "Správce souborů", "", "ActivateWindow(FileManager)"),
        (703, "Obnovit výchozí řady a vyhledávání", "", f"RunScript({SCRIPT},reset)"),
    ]
    for i, label, label2, click in other:
        items += f"""
				<include content="MKSettingsButton">
					<param name="id" value="{i}"/>
					<param name="label" value="{label}"/>
					<param name="label2" value="{label2}"/>
					<param name="onclick" value="{esc(click)}"/>
					<param name="visible" value="true"/>
				</include>"""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<window type="window" id="{SETTINGS_WIN}">
	<defaultcontrol always="true">9000</defaultcontrol>
	<backgroundcolor>FF000000</backgroundcolor>
	<controls>
		<control type="image">
			<left>0</left><top>0</top><width>1920</width><height>1080</height>
			<texture>mojekino/white.png</texture>
			<colordiffuse>FF0B0B0B</colordiffuse>
		</control>
		<include>MKTopBar</include>
		<control type="label">
			<left>460</left><top>32</top><width>800</width><height>60</height>
			<font>font45_title</font>
			<textcolor>FFFFFFFF</textcolor>
			<label>Nastavení</label>
		</control>
		<control type="grouplist" id="9000">
			<left>90</left><top>120</top><width>1100</width><height>940</height>
			<orientation>vertical</orientation>
			<itemgap>10</itemgap>
			<scrolltime tween="cubic" easing="out">200</scrolltime>
			<onright>noop</onright>
			{items}
		</control>
		<control type="textbox">
			<left>1270</left><top>200</top><width>560</width><height>760</height>
			<font>font27</font>
			<textcolor>FFB3B3B3</textcolor>
			<label>[B][COLOR FFFFFFFF]Jak to funguje[/COLOR][/B][CR][CR]Každá řada na hlavní stránce je složka z některého doplňku. Klikem na řadu ji přejmenuješ, posuneš nebo odebereš.[CR][CR][B]Přidat řadu[/B] nabídne výchozí řady Nokturna, nebo tě provede složkami jakéhokoli video doplňku.[CR][CR]Typ řady určuje záložku: Filmy, nebo Seriály. Řady „Filmy i seriály“ (třeba Pokračovat ve sledování) jsou jen na stránce Domů.[CR][CR]Přehrávání vždy obstarává doplněk sám, takže Pokračovat ve sledování a Home Assistant fungují jako dřív.</label>
		</control>
	</controls>
</window>
"""


NAV = [
    (9001, "Domů", "ClearProperty(mk.tab,home)", "String.IsEmpty(Window(home).Property(mk.tab))"),
    (9002, "Filmy", "SetProperty(mk.tab,movie,home)", "String.IsEqual(Window(home).Property(mk.tab),movie)"),
    (9003, "Seriály", "SetProperty(mk.tab,series,home)", "String.IsEqual(Window(home).Property(mk.tab),series)"),
    (9004, "Hledat", f"RunScript({SCRIPT},search)", None),
    (9005, "Nastavení", f"ActivateWindow({SETTINGS_WIN})", None),
    (9006, "Vypnout", "ActivateWindow(shutdownmenu)", None),
]


_FOCUSABLE = [9001 + i for i in range(6)] + [5000 + n for n in range(1, ROWS + 1)]
# Pojistka: když na hlavní stránce nemá fokus žádný ovládací prvek (žádné řady, řady se
# nenačetly…), ovladač by nikam nevedl. Timer pak vrátí fokus na horní lištu.
TIMER = f"""    <timer>
        <name>mk_focusfix</name>
        <description>Moje kino: vrátí fokus na horní lištu, když na hlavní stránce nic nemá fokus</description>
        <start reset="true">Window.IsActive(home) + !System.HasActiveModalDialog + !System.HasVisibleModalDialog + !Window.IsVisible(contextmenu) + {" + ".join(f"!Control.HasFocus({i})" for i in _FOCUSABLE)}</start>
        <stop>Integer.IsGreaterOrEqual(Skin.TimerElapsedSecs(mk_focusfix),1)</stop>
        <onstop condition="Window.IsActive(home) + !System.HasActiveModalDialog + !System.HasVisibleModalDialog">SetFocus(9001)</onstop>
    </timer>
"""


def variables_xml():
    out = ""
    for nid, label, _click, active in NAV:
        first = (f'\n\t\t<value condition="{active} + Control.HasFocus({nid})">[B]{label}[/B]</value>'
                 f'\n\t\t<value condition="{active}">[B][COLOR FFFFFFFF]{label}[/COLOR][/B]</value>') if active else ""
        out += f'\t<variable name="MKNav{nid}">{first}\n\t\t<value>{label}</value>\n\t</variable>\n'
    out += hero_variables("MKH", [5000 + n for n in range(1, ROWS + 1)])
    out += hero_variables("MKS", [6000 + n for n in range(1, SEARCHES + 1)])
    for n in range(1, ROWS + 1):
        vals = "".join(f'\n\t\t<value condition="String.IsEqual(Skin.String(mk.row{n}.type),{k})">{v}</value>'
                       for k, v in TYPE_LABELS.items())
        out += f'\t<variable name="MKRowType{n}">{vals}\n\t</variable>\n'
    out += """	<variable name="MKEmptyTitle">
		<value condition="String.IsEqual(Window(home).Property(mk.tab),movie)">Ve Filmech zatím nic není</value>
		<value condition="String.IsEqual(Window(home).Property(mk.tab),series)">V Seriálech zatím nic není</value>
		<value>Vítej v Mém kině</value>
	</variable>
	<variable name="MKEmptyText">
		<value condition="!System.HasAddon(plugin.video.nokturno)">Zatím tu nejsou žádné řady, protože není nainstalovaný doplněk Nokturno. Na horní liště vyber [B]Nastavení[/B] → Instalovat doplněk. Po instalaci Nokturna se řady přidají samy při dalším otevření hlavní stránky.</value>
		<value>Zatím tu nejsou žádné řady. Na horní liště vyber [B]Nastavení[/B] → Přidat řadu. Typ řady (Filmy, Seriály) určuje, ve které záložce se ukáže.</value>
	</variable>
	<variable name="MKSearchHint">
		<value condition="String.IsEmpty(Window(home).Property(mk.querylabel))">Hledat film nebo seriál…</value>
	</variable>
"""
    return out


# ---------------------------------------------------------------- sestavení

def patch_addon_xml(skin):
    p = skin / "addon.xml"
    s = p.read_text(encoding="utf-8")
    s = re.sub(r'<addon id="skin.estuary"[^>]*>',
               f'<addon id="{ADDON_ID}" version="{VERSION}" name="{NAME}" provider-name="Moje kino (na základě Estuary)">', s)
    s = re.sub(r'<import addon="xbmc.gui" version="[^"]*"/>', f'<import addon="xbmc.gui" version="{GUI_VERSION}"/>', s)
    s = re.sub(r"\s*<summary [^>]*>.*?</summary>", "", s, flags=re.S)
    s = re.sub(r"\s*<description [^>]*>.*?</description>", "", s, flags=re.S)
    s = re.sub(r"\s*<disclaimer [^>]*>.*?</disclaimer>", "", s, flags=re.S)
    s = re.sub(r"\s*<screenshot>.*?</screenshot>", "", s)
    meta = (
        '\n\t\t<summary lang="cs_CZ">Moje kino – filmy a seriály z tvých doplňků na jedné obrazovce</summary>'
        '\n\t\t<summary lang="en_GB">Moje kino – movies and series from your add-ons on one screen</summary>'
        '\n\t\t<description lang="cs_CZ">Vzhled ve stylu streamovacích aplikací. Na hlavní stránce jsou jen řady '
        'filmů a seriálů z doplňků, které si vybereš v nastavení vzhledu (výchozí řady pro Nokturno), a jedno '
        'společné vyhledávání. Ostatní okna jsou z Estuary.</description>'
        '\n\t\t<description lang="en_GB">Streaming-app style skin. The home screen shows rows of movies and series '
        'from the add-ons you choose in the skin settings, plus one global search. Other windows are from Estuary.'
        '</description>'
    )
    s = s.replace('<extension point="xbmc.addon.metadata">', '<extension point="xbmc.addon.metadata">' + meta, 1)
    p.write_text(s, encoding="utf-8")


def build(src, out_dir):
    skin = out_dir / ADDON_ID
    if skin.exists():
        shutil.rmtree(skin)
    shutil.copytree(src, skin, ignore=shutil.ignore_patterns(".git*", "*.psd"))
    patch_addon_xml(skin)
    # barvy
    colors = "\n".join(f'\t<color name="{k}">{v}</color>' for k, v in COLORS.items())
    (skin / "colors" / "defaults.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<colors>\n{colors}\n</colors>\n', encoding="utf-8")
    xml = skin / "xml"
    (xml / "Home.xml").write_text(home_xml(), encoding="utf-8")
    (xml / f"Custom_{SEARCH_WIN}_MKSearch.xml").write_text(search_xml(), encoding="utf-8")
    (xml / f"Custom_{SETTINGS_WIN}_MKSettings.xml").write_text(settings_xml(), encoding="utf-8")
    (xml / "Includes_MojeKino.xml").write_text(includes_xml(), encoding="utf-8")
    inc = xml / "Includes.xml"
    s = inc.read_text(encoding="utf-8")
    s = s.replace('<include file="Includes_Home.xml" />',
                  '<include file="Includes_Home.xml" />\n\t<include file="Includes_MojeKino.xml" />', 1)
    inc.write_text(s, encoding="utf-8")
    timers = xml / "Timers.xml"
    s = timers.read_text(encoding="utf-8")
    s = s.replace("</timers>", TIMER + "</timers>")
    timers.write_text(s, encoding="utf-8")
    var_file = xml / "Variables.xml"
    s = var_file.read_text(encoding="utf-8")
    s = s.replace("</includes>", variables_xml() + "</includes>")
    var_file.write_text(s, encoding="utf-8")
    shutil.copytree(OVERLAY, skin, dirs_exist_ok=True)
    make_media(skin)
    make_icon(skin)
    return skin


def zip_dir(skin, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(skin.rglob("*")):
            if f.is_file():
                z.write(f, Path(ADDON_ID) / f.relative_to(skin))
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="rozbalený skin.estuary (jinak se stáhne)")
    ap.add_argument("--dir", help="jen rozbalený skin do této složky")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(args.src).expanduser() if args.src else fetch_estuary(tmp)
        if args.dir:
            print(build(src, Path(args.dir)))
            return
        skin = build(src, Path(tmp) / "out")
        print(zip_dir(skin, HERE / "dist" / f"{ADDON_ID}-{VERSION}.zip"))


if __name__ == "__main__":
    main()
