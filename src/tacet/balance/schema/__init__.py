"""Domain registry. Add a domain: schema module, default TOML, entry in `DOMAINS`."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, NoReturn

from tacet.balance.schema.debug import DebugBalance
from tacet.balance.schema.docking import DockingBalance
from tacet.balance.schema.flight import FlightBalance
from tacet.balance.schema.ships import ShipsBalance
from tacet.balance.schema.ships import check as check_ships
from tacet.balance.schema.system import SystemBalance

# check(parts, fail): cross-reference checks over all loaded domains.
# fail(domain, path, message) raises a BalanceError located in the file that set the value.
Fail = Callable[[str, tuple[str | int, ...], str], NoReturn]
Check = Callable[[Mapping[str, Any], Fail], None]


@dataclass(frozen=True)
class Domain:
    name: str
    schema: type
    check: Check | None = None
    debug_only: bool = False  # overrides are read only with --debug


DOMAINS: dict[str, Domain] = {
    "flight": Domain("flight", FlightBalance),
    "ships": Domain("ships", ShipsBalance, check_ships),
    "system": Domain("system", SystemBalance),
    "docking": Domain("docking", DockingBalance),
    "debug": Domain("debug", DebugBalance, debug_only=True),
}
