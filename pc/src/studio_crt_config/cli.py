import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import cyclopts
from cyclopts import Parameter, Token, validators

import studio_crt_config
from studio_crt_config.display import (
  CONTROLS,
  DEGAUSS,
  POWER,
  POWER_STATES,
  SAVE,
  V_FREQ,
  Display,
  DisplayError,
)
from studio_crt_config.tui import Tui


def _int(_type: type, tokens: Sequence[Token]) -> int:
  return int(tokens[0].value, 0)


Code = Annotated[int, Parameter(converter=_int, validator=validators.Number(gte=0, lte=0xFF))]
Value = Annotated[int, Parameter(converter=_int, validator=validators.Number(gte=0, lte=0xFFFF))]

app = cyclopts.App(name="studio-crt-config", help=studio_crt_config.__doc__)


@app.default
def tui() -> None:
  """Adjust the controls with sliders in the terminal."""
  with Display() as d:
    Tui(d).run()


@app.command(name="list")
def list_controls() -> None:
  """Show each control and its value."""
  with Display() as d:
    for c in CONTROLS:
      print(f"{c.code:#04x}  {c.name:<24} {d.get(c.code):>3} / {c.maximum}")
    power = d.get(POWER)
    print(f"{POWER:#04x}  {'Power state':<24} {POWER_STATES.get(power, power)}")
    print(f"{V_FREQ:#04x}  {'Vertical frequency':<24} {d.get(V_FREQ)}")


@app.command
def get(code: Code) -> None:
  """Show the value of one control.

  Parameters
  ----------
  code
    VCP code, for example 0x22.
  """
  with Display() as d:
    print(d.get(code))


@app.command(name="set")
def set_value(code: Code, value: Value) -> None:
  """Set one control. The display keeps it until a power cycle or a mode change, unless you save.

  Parameters
  ----------
  code
    VCP code, for example 0x22.
  value
    New value.
  """
  with Display() as d:
    d.set(code, value)


@app.command
def save() -> None:
  """Store the current values in the display."""
  with Display() as d:
    d.set(SAVE, 1)


@app.command
def degauss() -> None:
  """Degauss the tube."""
  with Display() as d:
    d.set(DEGAUSS, 1)


@app.command
def edid(out: Path) -> None:
  """Write the 128-byte EDID of the display to a file.

  Parameters
  ----------
  out
    Output file.
  """
  with Display() as d:
    out.write_bytes(d.edid())


def main() -> None:
  try:
    app()
  except (OSError, DisplayError, OverflowError) as e:
    sys.exit(f"error: {e}")
