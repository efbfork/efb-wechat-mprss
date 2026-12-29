# efb-wechat-mprss

Generate RSS feeds for WeChat public accounts from EFB message logs.

An item holds the whole article where [efb-mp-instantview-middleware](https://github.com/efbfork/efb-mp-instantview-middleware)
has made a reading page of it: the server reads that page from telegra.ph and asks WeChat for nothing. Without a page,
an item holds the summary and cover; an article whose page the
middleware is going to try again is left out until then. The pictures are on WeChat's servers, which show another picture to a foreign
`Referer`; the reader has to send none, as Miniflux's web pages do.

## Installation

```bash
pip install -U git+https://github.com/Ovler-Young/efb-wechat-mprss
```

## Configuration

Create a configuration directory under your EFB profile:

```bash
mkdir -p ~/.ehforwarderbot/profiles/default/ovler.mprss
```

Then create `config.yaml` in that directory:

```bash
nano ~/.ehforwarderbot/profiles/default/ovler.mprss/config.yaml
```

Example configuration:

```yaml
wxpy_pkl_path: "../blueset.wechat/wxpy.pkl"
wxpy_puid_pkl_path: "../blueset.wechat/wxpy_puid.pkl"
postgres_dsn: "host=127.0.0.1 port=5432 dbname=efb_telegram user=etm_ro passfile=pgpass"
server:
  host: "0.0.0.0"
  port: 23185
```

> **Note**: Paths are relative to the configuration directory.

`postgres_dsn` is the [connection string](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING)
of the PostgreSQL database EFB Telegram Master logs to. The service only reads the `msglog` table, so an account with
`SELECT` on it is enough. The [password file](https://www.postgresql.org/docs/current/libpq-pgpass.html) named by
`passfile` keeps the password out of `config.yaml`; it must have mode 600.

## Usage

Start the server from your configuration directory:

```bash
cd ~/.ehforwarderbot/profiles/default/ovler.mprss
python -m mprss.app
```

Then open `http://localhost:23185` in your browser.

## Development

```bash
uv sync
uv run pytest
uv run pyrefly check
```
