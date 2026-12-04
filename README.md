# Keep My App Up

The keepmyappup.com website, served by Cloudflare.

- `website/public/`: the site files Cloudflare publishes.
- `wrangler.jsonc`: tells Cloudflare to serve website/public as the keep-my-app-up Worker.
- `website/tests/check_site.py`: checks prices, links and wording before any change goes live. Run `python3 website/tests/check_site.py`.
