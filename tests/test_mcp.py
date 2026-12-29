import asyncio

import pytest

pytest.importorskip("mcp")
from mcp import Client  # noqa: E402

from hunchcard.mcp_server import server  # noqa: E402


async def call(client, name, **args):
    r = await client.call_tool(name, args)
    return r.is_error, r.structured_content


def test_a_whole_conversation():
    async def run():
        async with Client(server) as c:
            _, card = await call(c, "new_card", subject="person-1", author="a", topic="emotion", hypotheses=["tired", "angry"], person_agreed_to_share=True)
            args = dict(topic="emotion", channel="chat", message_id="1", note="n", likelihood={"tired": .6, "angry": .2}, harm=3)
            _, one = await call(c, "add_evidence", card=card, **args)
            _, two = await call(c, "add_evidence", card=one["card"], **args)
            assert one["belief"] == two["belief"] and one["next_step"] == "ask"
            err, shared = await call(c, "card_to_share", card=one["card"])
            assert not err and shared["claims"]
            _, both = await call(c, "merge_cards", mine=one["card"], received=shared, topic="emotion")
            assert both["belief"] == pytest.approx(one["belief"])
            _, said = await call(c, "person_said", card=card, topic="emotion", value="bored")
            assert said["claims"][0]["stated"] == "bored"
            _, private = await call(c, "new_card", subject="person-1", author="a", topic="emotion", hypotheses=["tired", "angry"])
            assert (await call(c, "card_to_share", card=private))[0] is True
    asyncio.run(run())


def test_versions_match():
    import json
    from pathlib import Path

    import hunchcard
    d = json.loads((Path(__file__).parents[1] / "server.json").read_text())
    assert {d["version"], d["packages"][0]["version"], server.version} == {hunchcard.__version__}
