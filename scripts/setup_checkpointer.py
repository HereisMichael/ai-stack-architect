import asyncio
import os
import selectors
import sys

from ai_stack_persistence import setup_postgres_checkpointer


async def setup() -> None:
    await setup_postgres_checkpointer(os.environ["CHECKPOINT_DATABASE_URL"])


def selector_loop() -> asyncio.AbstractEventLoop:
    return asyncio.SelectorEventLoop(selectors.SelectSelector())


if __name__ == "__main__":
    loop_factory = selector_loop if sys.platform == "win32" else None
    asyncio.run(setup(), loop_factory=loop_factory)
