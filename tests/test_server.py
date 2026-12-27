import json
import os
from pathlib import Path
from pdf_studio_mcp.server import TOOLS, handle_rpc_request


def _call(name: str, arguments: dict) -> dict:
    resp = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})
    assert resp is not None
    res = resp["result"]
    assert not res.get("isError"), res["content"][0]["text"]
    return json.loads(res["content"][0]["text"])


def test_initialize_tools_prompts_resources():
    init = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init["result"]["serverInfo"]["name"] == "pdf-studio-mcp"
    tl = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(tl["result"]["tools"]) == len(TOOLS) == 6
    pl = handle_rpc_request({"jsonrpc": "2.0", "id": 3, "method": "prompts/list"})
    assert len(pl["result"]["prompts"]) == 2
    rr = handle_rpc_request({"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": "pdf://capabilities"}})
    assert "ebook" in rr["result"]["contents"][0]["text"]


def test_full_local_pdf_suite_pipeline(tmp_path: Path):
    status = _call("pdf_status", {})
    assert status["gs"] is not None
    assert status["pdftotext"] is not None

    pdf1 = str(tmp_path / "doc1.pdf")
    pdf2 = str(tmp_path / "doc2.pdf")
    merged = str(tmp_path / "merged.pdf")
    compressed = str(tmp_path / "compressed.pdf")
    protected = str(tmp_path / "protected.pdf")
    unlocked = str(tmp_path / "unlocked.pdf")
    img_dir = str(tmp_path / "imgs")

    batch = _call("pdf_batch", {
        "steps": [
            {"tool": "pdf_convert", "args": {"action": "create_from_text", "params": {"output_path": pdf1, "title": "Invoice 1", "body": "Hello from local PDF Studio."}}},
            {"tool": "pdf_convert", "args": {"action": "create_from_text", "params": {"output_path": pdf2, "title": "Invoice 2", "body": "Second page content."}}},
            {"tool": "pdf_organize", "args": {"action": "merge", "params": {"input_paths": [pdf1, pdf2], "output_path": merged}}},
            {"tool": "pdf_optimize", "args": {"action": "compress", "params": {"input_path": merged, "output_path": compressed, "preset": "ebook"}}},
            {"tool": "pdf_optimize", "args": {"action": "protect", "params": {"input_path": compressed, "output_path": protected, "user_password": "secret123"}}},
            {"tool": "pdf_optimize", "args": {"action": "unlock", "params": {"input_path": protected, "output_path": unlocked, "password": "secret123"}}},
            {"tool": "pdf_convert", "args": {"action": "pdf_to_images", "params": {"input_path": unlocked, "output_dir": img_dir, "dpi": 100}}},
        ]
    })
    assert batch["completed"] == 7
    info = _call("pdf_inspect", {"action": "info", "params": {"input_path": unlocked}})
    assert info["pages"] == 2
    txt = _call("pdf_inspect", {"action": "extract_text", "params": {"input_path": unlocked}})
    assert "Hello from local PDF Studio" in txt["text"]

    old = os.environ.get("PDF_STUDIO_MCP_ALLOWED_ROOTS")
    try:
        os.environ["PDF_STUDIO_MCP_ALLOWED_ROOTS"] = str(tmp_path)
        blocked = handle_rpc_request({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "pdf_inspect", "arguments": {"action": "info", "params": {"input_path": "/etc/passwd"}}}})
        assert blocked["result"]["isError"] is True
        assert "PermissionError" in blocked["result"]["content"][0]["text"]
    finally:
        if old is None:
            os.environ.pop("PDF_STUDIO_MCP_ALLOWED_ROOTS", None)
        else:
            os.environ["PDF_STUDIO_MCP_ALLOWED_ROOTS"] = old
