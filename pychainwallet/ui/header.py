"""Header with network indicator."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widgets import Header, Static
from textual.widgets._header import HeaderTitle


_DOT = {
    "green": "#30CF30",
    "yellow": "#FFD60A",
    "red": "#EB5545",
}


class NetStatus(Static):
    """Network dot. Color comes from Health."""

    def __init__(self) -> None:
        super().__init__("", id="net-status")
        self.level = "green"
        self._listener = self._apply

    def on_mount(self) -> None:
        health = self.app.core.ctx.health
        health.watch(self._listener)
        self._apply(health.level)

    def on_unmount(self) -> None:
        self.app.core.ctx.health.unwatch(self._listener)

    def _apply(self, level: str) -> None:
        self.level = level
        color = _DOT.get(level, _DOT["green"])
        self.update(f"net [{color}]●[/]")


class WalletHeader(Header):
    """Header without clock or left button."""

    def compose(self) -> ComposeResult:
        yield HeaderTitle()
        yield NetStatus()
