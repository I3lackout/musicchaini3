# MusicChain Application Kernel

## Canonical split system: `app_clean.py`

Route modularization, blueprint registration, Socket.IO, scheduler, and CLUB
features already live in **`app_clean.py`**. The `application/` package does **not**
duplicate that work — it only attaches the Economic VM kernel on top.

```
app_clean.py          ← Flask app, blueprints, thermo field BP, Proof Explorer UI
application/          ← RuntimeContext + SystemRegistry + audit autostart
app.py                ← WSGI shim (db/mail re-exports for legacy route imports)
main_app.py           ← entry: app_clean + bootstrap_kernel()
app_monolith.py       ← historical 40k-line monolith (escape hatch only)
```

## Flow

```
app.py / start_app.py
    → main_app.create_app()
        → import app_clean.app          # outsourced split system
        → bootstrap_kernel(app)         # CFCM, audit worker, thermo registry
```

## Environment

| Variable | Default | Meaning |
|----------|---------|---------|
| `MUSICCHAIN_LEGACY_MONOLITH` | `0` | `1` = use `app_monolith.py` |
| `MUSICCHAIN_AUTOSTART_RUNTIME` | `1` | Background audit + thermo touch |
| `MUSICCHAIN_AUDIT_AUTOSTART` | `1` | 301s economic VM audit worker |

## Server

```bash
python start_app.py
# Proof Explorer: /proof-explorer/
```
