# Glass Studio OS updates

The public home for everything the Glass Studio OS panel downloads. New versions are under **Releases**.

| File | What it does |
|---|---|
| `glass.json` | Glass prices, from version 0.16.0 on. Firsts, odds and seconds, from version 0.17.0 on. GitHub reads the stores on the 1st of each month and saves changes here |
| `stock.json` | What each store is sold out of. GitHub checks twice a day |
| `report.md` | What the last price check found |
| `prices.json` | The older price list, for panels before 0.16.0. It no longer changes |

## Stores

| Store | What it's used for |
|---|---|
| ABR Imagery | Northstar, Trautman and Chinese color, frit, color tubing, Simax and Schott |
| Asheville Glass Supply | Northstar color and frit, Simax, Chinese color |
| Lampwork Supply | Northstar, Glass Alchemy, Trautman and Chinese color, frit, Simax and Schott. Regular prices, not sale prices |
| Glass Alchemy | Their own color and frit |
| Molten Aura Labs | Their own color: first quality, by the full pound |
| Eastboro Glass | Their own color rod and frit |

## Set it up
1. Open **Settings > Actions > General**. Under **Workflow permissions**, choose **Read and write permissions** and save.
2. Open the **Actions** tab, pick **Check store stock** and press **Run workflow**. It takes about 6 minutes.

After that both checks run by themselves. To check sooner, press **Run workflow** any time. **Check glass prices** takes about 12 minutes.

If you're uploading by hand, include the `.github` folder, because it holds the schedules.

## How it protects your prices
- If a store can't be reached, or a price is missing or $0.00, the last good price stays. The same goes for what is sold out.
- If a price moves more than 40%, it isn't used. It's listed in `report.md` so you can check it.
- To set a price by hand, edit it in `glass.json`. Color is per pound, and `4` after a store's name is a 4 oz jar of frit. `_o` after a store's name is odds, and `_s` is seconds. Clear glass is per 59-inch length, Chinese tubing per 48-inch length.

## Good to know
- Nothing here needs a password or key, so don't add any. The repository is public.
- Prices belong to the stores. This is meant for your own shop. Ask each store before using it in something you sell.
