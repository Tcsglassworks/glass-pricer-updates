# Glass Pricer updates

The public home for everything a Glass Pricer device downloads.

| File | What it does |
|---|---|
| `prices.json` | Glass prices. GitHub checks the stores on the 1st of each month and saves changes here |
| `report.md` | What the last price check found, once it has run |
| `firmware/latest.json` | The newest software version. Devices read it at startup and ask before updating. Version 0.0.0 means nothing is out yet |

## Stores

| Store | What it's used for |
|---|---|
| ABR Imagery | Northstar, Lunar and Momka color, every Simax tube and rod |
| Asheville Glass Supply | Northstar and Lunar color, Simax tubes and rods |
| Glass Alchemy | Their own color |
| Molten Aura Labs | Their own color: first quality, by the full pound |
| Eastboro Glass | Their own color rod: the best grade they list, 1st, then B+, then B. Never odds or seconds |

## Set it up
1. Open **Settings > Actions > General**. Under **Workflow permissions**, choose **Read and write permissions** and save.
2. Open the **Actions** tab, pick **Check glass prices** and press **Run workflow**.
3. When it finishes, open `report.md` to see what it found.

After that it runs by itself on the 1st of each month. To check sooner, press **Run workflow** any time. To change the schedule, edit the `cron` line in `.github/workflows/prices.yml`. GitHub may pause the schedule if the repository sits unused for a couple of months. If so, press the button on the Actions tab to turn it back on.

If you're uploading by hand, include the `.github` folder, because it holds the schedule. If your computer hides it, turn on hidden files (Mac: Command + Shift + period).

To add colors and Simax sizes the stores have started selling, tick **Also add colors that aren't on the list yet** when you press **Run workflow**.

## How it protects your prices
- If a store can't be reached, or a price is missing or $0.00, the last good price stays.
- If a price moves more than 40%, it isn't used. It's listed in `report.md` so you can check it.
- Clear glass sold only by the case is divided by the number in a case. If that number can't be right for its weight, the price is left out.
- If Asheville's price for a Simax size is far from ABR's, it's left out and listed in `report.md`.
- To set a price by hand, edit it in `prices.json`. Color is per pound. Clear glass is per 59-inch length.

## Good to know
- Nothing here needs a password or key, so don't add any. The repository is public.
- Prices belong to the stores. This is meant for your own shop. Ask each store before using it in something you sell.
