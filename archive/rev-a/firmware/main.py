"""Entry point. Ctrl-C on the UART console (header J6) gives a REPL; `bridge.status()` prints state.

The watchdog cannot be stopped once started on the RP2040, so set USE_WATCHDOG = False in
config.py while you are debugging at the REPL.
"""
import machine

import bridge as _b
import config

wdt = machine.WDT(timeout=8000) if config.USE_WATCHDOG else None
bridge = _b.Bridge(wdt)
bridge.run()
