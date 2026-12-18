"""Domain registry. Add a domain: schema module, default TOML, entry in `DOMAINS`."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, NoReturn

from tacet.balance.schema.debug import DebugBalance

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
    "debug": Domain("debug", DebugBalance, debug_only=True),
}
