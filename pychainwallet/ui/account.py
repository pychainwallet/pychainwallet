"""Account table. Reads the portfolio snapshot. Does not hold the phrase."""

from __future__ import annotations

# DataTable treats cell text as Rich markup.
from rich.markup import escape as cell
from textual.app import ComposeResult
from textual.binding import Binding
from textual.coordinate import Coordinate
from textual.events import Click
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Static

from ..walletcore import Holding, WalletFileError, WalletServiceError
from ..walletcore.runtime.journal import log_screen

from .header import WalletHeader
from .add_token import AddTokenScreen
from .asset import AssetScreen
from .pick_account import PickAccountScreen


def align_amounts(rows: list[Holding], raw: dict[str, tuple[str, str]]) -> dict[str, tuple[str, str]]:
    """Right-align $ and ticker. Placeholders are left as-is."""
    by_key = {row.key: row for row in rows}
    usd_width = 0
    number_width = 0
    numbers: dict[str, str] = {}
    for key, (usd, native) in raw.items():
        row = by_key.get(key)
        if usd.endswith(" $"):
            usd_width = max(usd_width, len(usd))
        if row is not None and native.endswith(" " + row.symbol):
            number = native[: -(len(row.symbol) + 1)]
            numbers[key] = number
            number_width = max(number_width, len(number))
    aligned: dict[str, tuple[str, str]] = {}
    for key, (usd, native) in raw.items():
        row = by_key.get(key)
        if usd.endswith(" $"):
            usd = usd.rjust(usd_width)
        if key in numbers and row is not None:
            native = f"{numbers[key].rjust(number_width)} {row.symbol}"
        aligned[key] = (usd, native)
    return aligned


class HoldingsTable(DataTable):
    """DataTable: first click on a row also posts RowSelected."""

    async def _on_click(self, event: Click) -> None:
        meta = event.style.meta
        row = meta.get("row")
        column = meta.get("column")
        same = (
            isinstance(row, int)
            and isinstance(column, int)
            and Coordinate(row, column) == self.cursor_coordinate
        )
        await super()._on_click(event)
        if same or not isinstance(row, int) or row < 0:
            return
        if self.show_cursor and self.cursor_type == "row":
            self._post_selected_message()


class AccountScreen(Screen):
    BINDINGS = [
        Binding("n", "new_account", "New account"),
        Binding("c", "pick_account", "Pick account"),
        # Table also binds Enter; priority opens the row without a second RowSelected.
        Binding("enter", "open_row", "Address", priority=True),
        Binding("a", "add_token", "Add token", priority=True),
        Binding("d", "remove_token", "Hide token", priority=True),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, wallet: str | int, account_number: int = 1) -> None:
        """wallet is id or list position."""
        super().__init__()
        self.wallet_ref = wallet
        self.wallet_id: str | None = wallet if isinstance(wallet, str) else None
        self.account_number = account_number
        self.rows: list[Holding] = []
        # Unaligned amounts. The table draws aligned copies.
        self._raw: dict[str, tuple[str, str]] = {}
        self._listener = self._on_portfolio

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("", id="title", markup=False)
        yield Static(
            "c — account number. Enter or a click on a row opens the address. ... means the request is still running.",
            id="hint",
        )
        yield HoldingsTable(
            id="balances",
            zebra_stripes=True,
            cursor_type="row",
            show_row_labels=False,
        )
        yield Footer()

    def on_mount(self) -> None:
        log_screen(
            "AccountScreen",
            f"opened, wallet={self.wallet_ref}, account={self.account_number}",
        )
        table = self.query_one(DataTable)
        table.add_column("Network", key="network")
        table.add_column("Token", key="symbol")
        table.add_column("Address", key="address")
        table.add_column("USD", key="usd")
        table.add_column("Amount", key="native")
        self.portfolio.watch(self._listener)
        self._show()

    @property
    def portfolio(self):
        return self.app.core.ctx.portfolio

    def on_unmount(self) -> None:
        self.portfolio.unwatch(self._listener)

    def _on_portfolio(self) -> None:
        if self.is_mounted:
            self._repaint()

    def _show(self) -> None:
        try:
            log_screen("AccountScreen", "→ core.open_account()")
            view = self.app.core.open_account(self.wallet_id or self.wallet_ref, self.account_number)
        except (WalletFileError, WalletServiceError) as err:
            self.query_one("#title", Static).update(str(err))
            return
        self.wallet_id = view.wallet_id
        self.account_number = view.account_number
        self.rows = view.rows
        self.query_one("#title", Static).update(
            f"{view.name}. Account {view.account_number} of {view.accounts}."
        )
        table = self.query_one(DataTable)
        table.clear()
        self._raw = dict(view.amounts)
        aligned = align_amounts(self.rows, self._raw)
        for row in self.rows:
            usd, native = aligned[row.key]
            table.add_row(*map(cell, (row.network, row.symbol, row.address, usd, native)), key=row.key)
        log_screen("AccountScreen", "account opened, daemon already syncing")

    def _repaint(self) -> None:
        if not self.rows or not self.is_mounted:
            return
        self._raw = self.app.core.amounts_for(self.rows)
        try:
            self._paint_amounts()
            for row in self.rows:
                self._paint_btc_address(row.key)
        except Exception:
            return

    def _paint_btc_address(self, key: str) -> None:
        """Bitcoin row: next unused receive address after scan."""
        if key != "btc":
            return
        row = next((item for item in self.rows if item.key == key), None)
        if row is None:
            return
        address = self.app.core.btc_receive_address(row)
        if address is None:
            return
        table = self.query_one(DataTable)
        table.update_cell(row.key, "address", cell(address), update_width=True)

    def _paint_amounts(self) -> None:
        table = self.query_one(DataTable)
        aligned = align_amounts(self.rows, self._raw)
        for row in self.rows:
            usd, native = aligned[row.key]
            table.update_cell(row.key, "usd", cell(usd), update_width=True)
            table.update_cell(row.key, "native", cell(native), update_width=True)

    def action_new_account(self) -> None:
        log_screen("AccountScreen", "key n → core.add_account()")
        try:
            _name, total = self.app.core.add_account(self.wallet_id or self.wallet_ref)
        except (WalletFileError, WalletServiceError) as err:
            self.query_one("#title", Static).update(str(err))
            return
        self.account_number = total
        self._show()

    def action_pick_account(self) -> None:
        try:
            total = self.app.core.account_count(self.wallet_id or self.wallet_ref)
        except (WalletFileError, WalletServiceError) as err:
            self.query_one("#title", Static).update(str(err))
            return
        log_screen("AccountScreen", "key c → account number")
        self.app.push_screen(PickAccountScreen(total), self._picked)

    def _picked(self, number: int | None) -> None:
        if number is None or number == self.account_number:
            return
        log_screen("AccountScreen", f"selected account {number}")
        try:
            self.app.core.store_last_account(self.wallet_id or self.wallet_ref, number)
        except (WalletFileError, WalletServiceError) as err:
            self.query_one("#title", Static).update(str(err))
            return
        self.account_number = number
        self._show()

    def action_add_token(self) -> None:
        log_screen("AccountScreen", "key a → add token")
        self.app.push_screen(
            AddTokenScreen(self.wallet_id, self.account_number),
            self._after_token,
        )

    def _after_token(self, added: bool | None) -> None:
        if added:
            self._show()

    def action_remove_token(self) -> None:
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return
        row_key, _column = table.coordinate_to_cell_key(table.cursor_coordinate)
        row = next((item for item in self.rows if item.key == row_key.value), None)
        if row is None or not row.contract:
            self.query_one("#title", Static).update("This token cannot be hidden")
            return
        log_screen("AccountScreen", f"key d → hide {row.symbol}")
        try:
            self.app.core.remove_token(self.wallet_id, self.account_number, row.key)
        except (WalletFileError, WalletServiceError) as err:
            self.query_one("#title", Static).update(str(err))
            return
        self._show()

    def action_open_row(self) -> None:
        """Enter on a row. Click arrives as RowSelected."""
        table = self.query_one(DataTable)
        if table.row_count == 0:
            return
        row_key, _column_key = table.coordinate_to_cell_key(table.cursor_coordinate)
        self._open_row(row_key.value)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Click on a row. Enter is handled by action_open_row."""
        event.stop()
        self._open_row(event.row_key.value)

    def _open_row(self, key: str | None) -> None:
        row = next((item for item in self.rows if item.key == key), None)
        if row is None:
            return
        usd, native = self._raw.get(row.key, ("...", "..."))
        shown = usd if usd == native else f"{usd} {native}"
        log_screen("AccountScreen", f"row {row.symbol} → push AssetScreen")
        self.app.push_screen(AssetScreen(
            row, shown, wallet_id=self.wallet_id, account_number=self.account_number,
        ))

    def action_back(self) -> None:
        log_screen("AccountScreen", "escape → pop, account sync in the daemon continues")
        self.app.pop_screen()
