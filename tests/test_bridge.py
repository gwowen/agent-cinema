"""WebMCP bridge: names and JSON arguments, no model script."""

from web_mcp_demo.bridge import CALL_TOOL, ToolBridge


def test_unknown_tool_is_rejected_without_evaluating():
    class Page:
        def evaluate(self, script, payload=None):
            raise AssertionError("unknown tools must not be evaluated")

    result = ToolBridge(Page()).call("drop_table", {"x": 1})
    assert result["isError"] is True
    assert "Unknown tool" in result["structuredContent"]["error"]


def test_known_tool_passes_json_arguments():
    seen = {}

    class Page:
        def evaluate(self, script, payload=None):
            seen["script"] = script
            seen["payload"] = payload
            return {
                "content": [{"type": "text", "text": "{}"}],
                "structuredContent": {"count": 1, "screenings": [{"id": "scr-alien-0"}]},
                "isError": False,
            }

    result = ToolBridge(Page()).call("list_screenings", {"film": "Alien"})
    assert result["isError"] is False
    assert seen["payload"] == {"name": "list_screenings", "args": {"film": "Alien"}}
    assert seen["script"] == CALL_TOOL
    assert "scr-alien-0" not in CALL_TOOL
