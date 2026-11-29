# Moje kino

Kodi skin ve stylu Netflixu pro Google TV (Kodi 21 Omega), postavený na Estuary.
Domovská obrazovka ukazuje jen řady filmů a seriálů z doplňků, jedno globální hledání a nastavení doplňků ve skinu.

## Instalace přes repozitář (doporučeno, jednou a pak se aktualizuje samo)

1. Kodi › Nastavení › Systém › Doplňky: zapnout **Neznámé zdroje**.
2. Kodi › Nastavení › **Správce souborů** › Přidat zdroj › `<Žádné>` a napsat
   `https://davidkamenik-create.github.io/moje-kino/`, pojmenovat třeba `kino`.
3. Doplňky › ikona krabice › **Instalovat ze souboru ZIP** › `kino` › `repository.mojekino-….zip`.
4. Doplňky › ikona krabice › **Instalovat z repozitáře** › *Moje kino – repozitář* › Vzhled › Moje kino › Instalovat.

Nové verze se pak v Kodi stáhnou samy.

Přímý odkaz na repozitář (např. do aplikace Downloader):
https://github.com/davidkamenik-create/moje-kino/raw/main/repository.mojekino-1.0.0.zip

Podrobnosti ke skinu: [NAVOD.md](NAVOD.md).

## Vydání nové verze doplňku

1. Zvýšit `version` v `addon.xml` doplňku a dát hotový ZIP do `doplnky/`.
2. `python3 tools/build_repo.py`
3. Commitnout všechno (`repo/`, `index.html`, `repository.mojekino-*.zip`, `doplnky/`) do `main`.

## Náhledy

![Hlavní stránka](nahledy/hlavni-stranka.jpg)
![Hledání](nahledy/hledani.jpg)
![Nastavení](nahledy/nastaveni.jpg)

## Zdroj

`zdroj/build.py` sestaví skin z Estuary, `zdroj/overlay/scripts/mojekino.py` je pomocný skript skinu.
`repository.mojekino/` je zdroj Kodi repozitáře, `tools/build_repo.py` z něj a z `doplnky/` generuje `repo/`.
