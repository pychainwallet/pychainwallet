"""Send form. Preview and send are daemon jobs. Status lives on the board."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.markup import escape
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

from .header import WalletHeader

from ..walletcore import Holding
from ..walletcore.runtime.journal import log_screen, log_screen_error

_ASSEMBLING = "Building the transaction. This may take a moment."
_SENDING = "Sending the transaction…"
_NEED_PREVIEW = "Press Preview to build the transaction."
_FIELDS_CHANGED = "Address or amount changed. Press Preview again."


class SendScreen(Screen):
    BINDINGS = [
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, row: Holding, wallet_id: str | int = 0, account_number: int = 1) -> None:
        super().__init__()
        self.row = row
        self.wallet_id = wallet_id
        self.account_number = account_number
        self._busy = False
        self._waiting_gen = None
        self._listener = self._on_status

    @property
    def board(self):
        return self.app.core.ctx.board

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("Send", id="title")
        form = self.app.core.send_form(self.row)
        hint, example, to_hint = form.hint, form.example, form.to_hint
        yield Static(hint, id="hint", markup=False)
        yield Static(self._available(), id="available", markup=False)
        yield Input(placeholder=to_hint, id="to")
        yield Static(
            f"amount {escape(self.row.symbol)}, for example {escape(example)} "
            f"([#CD7800]empty means max[/])",
            id="amount-caption",
        )
        yield Input(placeholder="", id="amount")
        yield Button("Preview", id="build", variant="primary")
        yield Static(_NEED_PREVIEW, id="preview", markup=False)
        yield Button("Confirm", id="confirm", variant="error", disabled=True)
        yield Footer()

    def _available(self) -> str:
        """Known amount without dollars."""
        amount = self.app.core.available_amount(self.row)
        return f"Available: {amount} {self.row.symbol}"

    def on_mount(self) -> None:
        log_screen("SendScreen", f"opened {self.row.symbol} {self.row.address}")
        self.board.watch(self._listener)
        saved = self.board.get(self._key())
        if saved is not None:
            self._paint(saved.text, saved.failed)
            # Generation lives on the board so returning to the form restores Confirm.
            if saved.text == _ASSEMBLING:
                self._waiting_gen = saved.generation
                self._busy = True
            elif saved.text == _SENDING:
                # Send still in flight.
                self._busy = True
            elif saved.ready and not saved.failed:
                self._waiting_gen = saved.generation
                self.query_one("#confirm", Button).disabled = False
        self.query_one("#to", Input).focus()

    def on_unmount(self) -> None:
        self.board.unwatch(self._listener)

    def on_input_changed(self) -> None:
        """Field change invalidates the preview."""
        if self._waiting_gen is None:
            return
        self._waiting_gen = None
        self.query_one("#confirm", Button).disabled = True
        self.board.put(
            self._key(),
            self.board.generation(self._key()),
            _FIELDS_CHANGED,
        )

    def on_input_submitted(self) -> None:
        log_screen("SendScreen", "Enter in field → build, no send")
        self._start_build()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "build":
            log_screen("SendScreen", "Preview button")
            self._start_build()
        elif event.button.id == "confirm":
            log_screen("SendScreen", "Confirm send button")
            self._start_send()

    def action_back(self) -> None:
        log_screen("SendScreen", "escape → pop, fields cleared, send status kept")
        self.app.pop_screen()

    def _start_build(self) -> None:
        if self._busy:
            return
        problem = self.app.core.recipient_error(self.row, self.query_one("#to", Input).value)
        if problem:
            log_screen_error("SendScreen", "address failed format check")
            self._waiting_gen = None
            self.query_one("#confirm", Button).disabled = True
            self._paint(problem, True)
            return
        self._busy = True
        self.query_one("#confirm", Button).disabled = True
        generation = self.board.begin(self._key())
        self._waiting_gen = generation
        self.board.put(self._key(), generation, _ASSEMBLING)
        self.app.core.daemon.preview(
            self.app.path, self.wallet_id, self.account_number, self.row,
            self.query_one("#to", Input).value, self.query_one("#amount", Input).value,
            generation, self._key(),
        )

    def _start_send(self) -> None:
        if self._busy or self._waiting_gen is None:
            return
        self._busy = True
        self.query_one("#confirm", Button).disabled = True
        generation = self._waiting_gen
        # Preview consumed; field edits must not wipe send status.
        self._waiting_gen = None
        self.board.put(self._key(), generation, _SENDING)
        self.app.core.daemon.broadcast(
            self.app.path, self.wallet_id, self.account_number, self.row,
            self.query_one("#to", Input).value, generation, self._key(),
        )

    def _key(self) -> tuple:
        """Board key: wallet, account, row."""
        return (self.wallet_id, self.account_number, self.row.key)

    def _on_status(self, key: tuple, status) -> None:
        if not self.is_mounted or key != self._key() or not self.query("#preview"):
            return
        self._paint(status.text, status.failed)
        if status.text in (_ASSEMBLING, _SENDING):
            return
        self._busy = False
        ready = bool(status.ready) and status.generation == self._waiting_gen
        if self.query("#confirm"):
            self.query_one("#confirm", Button).disabled = not ready
        if self.query("#build"):
            self.query_one("#build", Button).disabled = False

    def _paint(self, text: str, failed: bool) -> None:
        box = self.query_one("#preview", Static)
        box.update(text)
        if failed:
            box.add_class("failed")
        else:
            box.remove_class("failed")
