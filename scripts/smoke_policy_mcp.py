"""Connect the official MCP Python client and verify the public evidence tools."""
import argparse
import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def check(url):
    async with streamable_http_client(url) as (read, write, _):
        async with ClientSession(read, write) as session:
            hello = await session.initialize()
            tools = {tool.name for tool in (await session.list_tools()).tools}
            assert tools == {"list_cases", "retrieve_policy", "retrieval_evaluation"}
            cases = (await session.call_tool("list_cases", {})).structuredContent
            assert "timing" in cases["cases"]
            policy = (await session.call_tool("retrieve_policy", {"case_id": "timing"})).structuredContent
            assert policy["method"] == "contextual_hybrid"
            assert policy["passages"][0]["id"] == "3-timing"
            scores = (await session.call_tool("retrieval_evaluation", {})).structuredContent
            assert scores["corpus_sha256"] == policy["hash"] and scores["questions"] > 0
            print(f"{hello.serverInfo.name}: {len(tools)} tools, {scores['questions']} evaluation queries, protocol {hello.protocolVersion}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Public or local /mcp URL")
    args = parser.parse_args()
    asyncio.run(check(args.url))
