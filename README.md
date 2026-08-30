# 🧱 Schem Checklist

Malá self-hosted webovka: nahraješ minecraftí schematik a dostaneš **checklist
materiálu**, který na stavbu potřebuješ — počty, stacky, shulkery, odškrtávání
s ukládáním postupu (v prohlížeči, per soubor) — a **3D náhled** modelu
s režimem prohlížení po vrstvách.

Žádná databáze, žádné účty, soubory se nikam neposílají — všechno se spočítá
na tvém serveru a zapomene.

## Podporované formáty

| Formát | Přípona | Odkud |
|---|---|---|
| Litematica | `.litematic` | mod Litematica |
| Sponge v1/v2/v3 | `.schem` | WorldEdit (1.13+) |
| MCEdit | `.schematic` | WorldEdit ≤1.12, MCEdit (best‑effort mapování legacy ID) |
| Structure block | `.nbt` | vanilla structure block |

## Nejjednodušší spuštění: stáhni .exe (Windows)

1. Stáhni `SchemChecklist.exe` z [Releases](https://github.com/Jirka135/schem-checklist/releases/latest)
2. Dvojklik → v konzoli naskočí server a otevře se prohlížeč. Hotovo.

Zavřením okna server vypneš. Přepínače: `--port 8091`, `--lan` (přístup
pro ostatní v síti), `--no-browser`.

> Windows SmartScreen může u nepodepsané .exe vyskočit s varováním —
> „Další informace" → „Přesto spustit". Exe si můžeš postavit i sám:
> `.\build_exe.ps1` (potřebuje Python), výsledek je v `dist\`.

## Spuštění v Dockeru (server / NAS)

```bash
docker compose up -d --build
```

Poběží na <http://localhost:8091> (port změníš v `docker-compose.yml`).

Bez Dockeru (na vývoj):

```bash
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

## Za reverse proxy (vlastní doména)

Aplikace je jeden obyčejný HTTP backend, stačí na něj namířit proxy. Caddy:

```
schem.tvoje-domena.cz {
    reverse_proxy localhost:8091
}
```

V Nginx Proxy Manageru / Traefiku analogicky — žádné speciální hlavičky nejsou potřeba.
Jen pozor: na čistém HTTP (bez HTTPS) prohlížeč nemá `crypto.subtle`, takže se
postup checklistu ukládá pod klíčem `jméno+velikost souboru` místo hashe — funguje
to taky, jen hůř pozná přejmenovaný soubor.

## 3D náhled

Po nahrání souboru se pod souhrnem vykreslí model (three.js, bundlované
ve `app/static/vendor/`, MIT):

- **tvary bloků** — schody, desky, ploty, zdi, výplně, dveře, poklopy,
  pochodně, lucerny, koberce, sníh po vrstvách, kytky/plodiny jako kříž,
  voda se sníženou hladinou…
- **ambient occlusion** + jemný šum barev, ať to vypadá minecraftově
- najetí myší ukáže **jméno bloku, souřadnice a vrstvu**
- **celý model / po vrstvu / jen vrstva** + slider vrstev — ideální na stavění
  po vrstvách (k tomu tlačítko **Shora** pro půdorys aktuální vrstvy)
- **PNG** uloží aktuální pohled jako obrázek

Barvy bloků jsou přibližné (heuristika v `app/colors.py`), žádné originální
textury se nepoužívají. Modely nad ~16 M bloků 3D náhled přeskočí (checklist
funguje dál).

## Jak se počítá materiál

- dveře, postele a vysoké květiny zabírají 2 bloky → počítají se **1×**
- double slab → **2×** slab
- svíčky / sea pickle / želví vejce / vrstvy sněhu → podle počtu v bloku
- waterlogged bloky a zdrojové bloky vody/lávy → sekce **Kbelíky**
- plodiny → semínka (wheat → seeds, …), farmland/dirt path → dirt,
  redstone wire → redstone, tripwire → string, wall varianty → normální item
- květináče → květináč + kytka
- neumístitelné bloky (oheň, portály, hlava pístu, …) → sekce **Ignorované**
- item frame, armor stand, obrazy apod. → sekce **Entity**
- mod bloky se ukážou pod plným ID (`mod:blok`)

## Vývoj a testy

```bash
python tests/gen_samples.py   # vygeneruje testovací schematiky + demo
python tests/test_all.py      # spustí asserty nad všemi 4 formáty
```

`tests/gen_samples.py` také vytváří `app/static/demo.litematic` („Chaloupka"),
který si můžeš v UI načíst tlačítkem **Zkusit demo**.

## Omezení

- legacy `.schematic` mapování je best‑effort (vanilla 1.12); neznámá ID
  skončí viditelně v sekci Ignorované jako `legacy id:data`
- velké litematiky (miliony bloků) se parsují pár sekund — je to čistý Python
- 3D náhled používá zjednodušené tvary a barvy místo textur; exotické bloky
  spadnou na plnou kostku
- počty jsou „co je potřeba položit", ne crafting rozpad (jako materiálovka
  v Litematice, ne crafting kalkulačka)
