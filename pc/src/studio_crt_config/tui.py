"""Terminal UI with a slider for each control."""

from functools import partial

from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.screen import ModalScreen
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Button, Footer, Header, Label

from studio_crt_config.display import CONTROLS, DEGAUSS, SAVE, Control, Display, DisplayError

SEND_DELAY = 0.15


class Slider(Widget, can_focus=True):
  COMPONENT_CLASSES = {"slider--fill", "slider--track"}
  DEFAULT_CSS = """
  Slider { height: 1; width: 1fr; }
  Slider > .slider--fill { color: $accent; }
  Slider > .slider--track { color: $foreground 30%; }
  Slider:focus > .slider--fill { color: $accent-lighten-2; text-style: bold; }
  """
  BINDINGS = [
    Binding("left", "step(-1)", "−1", show=False),
    Binding("right", "step(1)", "+1", show=False),
    Binding("shift+left,pagedown", "step(-10)", "−10", show=False),
    Binding("shift+right,pageup", "step(10)", "+10", show=False),
  ]

  value = reactive(0)

  class Changed(Message):
    def __init__(self, slider: "Slider") -> None:
      super().__init__()
      self.slider = slider

  def __init__(self, control: Control, value: int) -> None:
    super().__init__(id=f"vcp-{control.code:02x}")
    self.control = control
    self._dragging = False
    self.set_reactive(Slider.value, value)

  def validate_value(self, value: int) -> int:
    return max(0, min(self.control.maximum, value))

  def watch_value(self) -> None:
    self.post_message(self.Changed(self))

  def render(self) -> Text:
    span = max(self.size.width - 1, 1)
    knob = round(self.value / self.control.maximum * span)
    fill = self.get_component_rich_style("slider--fill")
    track = self.get_component_rich_style("slider--track")
    return Text.assemble(("━" * knob + "●", fill), ("─" * (span - knob), track))

  def action_step(self, delta: int) -> None:
    self.value += delta

  def _seek(self, x: int) -> None:
    self.value = round(x / max(self.size.width - 1, 1) * self.control.maximum)

  def on_mouse_down(self, event: events.MouseDown) -> None:
    self._dragging = True
    self.capture_mouse()
    self._seek(event.x)

  def on_mouse_move(self, event: events.MouseMove) -> None:
    if self._dragging:
      self._seek(event.x)

  def on_mouse_up(self, _event: events.MouseUp) -> None:
    self._dragging = False
    self.release_mouse()


class Confirm(ModalScreen[bool]):
  DEFAULT_CSS = """
  Confirm { align: center middle; }
  Confirm > Vertical { width: 64; height: auto; border: thick $primary; background: $surface; padding: 1 2; }
  Confirm Horizontal { height: auto; margin-top: 1; align-horizontal: right; }
  Confirm Button { margin-left: 2; }
  """
  BINDINGS = [Binding("escape", "dismiss(False)", "Cancel")]

  def __init__(self, question: str) -> None:
    super().__init__()
    self.question = question

  def compose(self) -> ComposeResult:
    with Vertical():
      yield Label(self.question)
      with Horizontal():
        yield Button("Cancel", id="no")
        yield Button("Save", id="yes", variant="primary")

  def on_button_pressed(self, event: Button.Pressed) -> None:
    self.dismiss(event.button.id == "yes")


class Tui(App[None]):
  TITLE = "Studio Display"
  CSS = """
  VerticalScroll { padding: 1 2; }
  .row { height: 1; margin-bottom: 1; }
  .name { width: 26; }
  .value { width: 5; text-align: right; }
  """
  BINDINGS = [
    Binding("up", "focus_previous", "Previous", show=False),
    Binding("down", "focus_next", "Next", show=False),
    Binding("s", "save", "Save"),
    Binding("r", "revert", "Revert"),
    Binding("l", "reload", "Read again"),
    Binding("d", "degauss", "Degauss"),
    Binding("q", "quit", "Quit"),
  ]

  def __init__(self, monitor: Display) -> None:
    super().__init__()
    self.monitor = monitor
    self.start = {c.code: monitor.get(c.code) for c in CONTROLS}
    self.sent = dict(self.start)
    self.timers: dict[int, Timer] = {}

  def compose(self) -> ComposeResult:
    yield Header()
    with VerticalScroll():
      for c in CONTROLS:
        with Horizontal(classes="row"):
          yield Label(c.name, classes="name")
          yield Slider(c, self.start[c.code])
          yield Label(str(self.start[c.code]), id=f"value-{c.code:02x}", classes="value")
    yield Footer()

  def slider(self, code: int) -> Slider:
    return self.query_one(f"#vcp-{code:02x}", Slider)

  def on_slider_changed(self, event: Slider.Changed) -> None:
    code = event.slider.control.code
    self.query_one(f"#value-{code:02x}", Label).update(str(event.slider.value))
    if timer := self.timers.pop(code, None):
      timer.stop()
    self.timers[code] = self.set_timer(SEND_DELAY, partial(self.send, code))

  def send(self, code: int) -> None:
    self.timers.pop(code, None)
    value = self.slider(code).value
    if self.sent.get(code) == value:
      return
    try:
      self.monitor.set(code, value)
      back = self.monitor.get(code)
    except (OSError, DisplayError) as e:
      self.notify(f"Set {code:#04x} failed: {e}", severity="error")
      return
    self.sent[code] = back
    if back != value:
      self.notify(f"{code:#04x}: sent {value}, the display reads back {back}", severity="warning")

  def flush(self) -> None:
    for code in list(self.timers):
      self.timers.pop(code).stop()
      self.send(code)

  def action_save(self) -> None:
    def done(confirmed: bool | None) -> None:
      if not confirmed:
        return
      self.flush()
      try:
        self.monitor.set(SAVE, 1)
      except (OSError, DisplayError) as e:
        self.notify(f"Save failed: {e}", severity="error")
        return
      self.start = dict(self.sent)
      self.notify("Saved in the display.")

    self.push_screen(
      Confirm("Store the current values in the display? They then stay after a power cycle."),
      done,
    )

  def action_revert(self) -> None:
    for code, value in self.start.items():
      self.slider(code).value = value
    self.notify("Sent the start values (not saved in the display).")

  def action_reload(self) -> None:
    try:
      for c in CONTROLS:
        value = self.monitor.get(c.code)
        self.sent[c.code] = value
        self.slider(c.code).value = value
    except (OSError, DisplayError) as e:
      self.notify(f"Read failed: {e}", severity="error")

  def action_degauss(self) -> None:
    try:
      self.monitor.set(DEGAUSS, 1)
    except (OSError, DisplayError) as e:
      self.notify(f"Degauss failed: {e}", severity="error")
