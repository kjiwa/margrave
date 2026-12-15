"""the nearest contracts and what clearing their sites pays"""

from camosur.brain.commands.registry import PLAYER, Context

from margrave import table, town
from margrave.camosur.commands import DND_REGISTRY, typed_as
from margrave.camosur.commands.play import campaign_of
from margrave.camosur.store import campaign_store
from margrave.table import srd


def _contract_line(n: int, contract: town.Contract) -> str:
    paid = town.bounty(srd(), contract.hex)
    return (
        f"{n}. {contract.site} {contract.bearing}: {town.bounty_text(paid)}; "
        f"{typed_as('expedition', 'accept', n)}"
    )


@DND_REGISTRY.command(
    "board",
    "",
    "",
    "contracts for the nearest sites, each with its bounty",
    audience=PLAYER,
)
def board(ctx: Context) -> list[str]:
    contracts = table.contracts(campaign_store(ctx.store), campaign_of(ctx))
    if not contracts:
        return ["no contracts on the board"]
    return [_contract_line(n, c) for n, c in enumerate(contracts, 1)]
