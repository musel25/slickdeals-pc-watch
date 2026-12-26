# Slickdeals PC watch

Checks Slickdeals Frontpage offers for desktops, mini PCs, PC parts, and laptops. Sends selected offers to a private Telegram chat. The monitor does not purchase products.

## What qualifies

The monitor reads the [Slickdeals Frontpage RSS feed](https://feeds.feedburner.com/SlickdealsnetFP) every five minutes. Frontpage placement is the quality signal: Slickdeals uses community votes and deal review to select these offers. The monitor then keeps titles that name a desktop, mini PC, laptop, or PC part. It includes common mini PC makers and CPU model names, even when the title omits a product type. It excludes accessories, software, and offers marked for select stores or pickup only. Open-box and uncertain-stock offers can be sent as candidates; their availability needs a manual check.

There is no price limit. This is a list of deals to review, not a claim that each offer is the lowest available price. The monitor cannot confirm ZIP-code delivery or final checkout price. Each Telegram message asks you to verify delivery to San Diego and the final price before buying. The first run records current feed entries without alerting on old offers.

## VPS setup

The job uses the existing `@gusviado_bot` token in `~/.config/tgvmax-watch/secrets.env`. Create `~/.config/slickdeals-pc-watch/config.env` with one line and set its mode to `600`:

```sh
SLICKDEALS_TELEGRAM_CHAT_ID=<your private chat ID>
```

Install dependencies and run one check:

```sh
uv sync --locked
bash scripts/cron.sh
```

Add this cron entry:

```cron
*/5 * * * * /home/ubuntu/slickdeals-pc-watch/scripts/cron.sh
```

The job writes `state.json` and `cron.log` under `~/.local/state/slickdeals-pc-watch/`.

Each successful feed check updates `last-success.txt`. A separate systemd user timer checks it every five minutes. If checks fail for 15 minutes, the timer sends one Telegram warning. A successful check resets that warning. The timer cannot send warnings if the VPS or Telegram is unavailable.

```sh
mkdir -p ~/.config/systemd/user
ln -s /home/ubuntu/slickdeals-pc-watch/deploy/slickdeals-pc-watchdog.service ~/.config/systemd/user/
ln -s /home/ubuntu/slickdeals-pc-watch/deploy/slickdeals-pc-watchdog.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now slickdeals-pc-watchdog.timer
```

## Development

```sh
uv sync --locked
uv run pytest -q
```
