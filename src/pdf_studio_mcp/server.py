from __future__ import annotations

import html
import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from pdf_studio_mcp.http_transport import serve_http

logger = logging.getLogger("pdf_studio_mcp")

COMPRESS_PRESETS = {
    "screen": "/screen",
    "ebook": "/ebook",
    "printer": "/printer",
    "prepress": "/prepress",
    "default": "/default",
}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "pdf_status",
        "description": "Check local PDF engines (gs, pdfunite, pdfseparate, pdftoppm, pdftotext, pdfinfo, magick, libreoffice)",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "pdf_inspect",
        "description": "Inspect PDFs: info (metadata & page count), extract_text",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "info",
                        "extract_text"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "pdf_organize",
        "description": "Organize PDFs: merge, split, extract_pages, rotate",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "merge",
                        "split",
                        "extract_pages",
                        "rotate"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "pdf_optimize",
        "description": "Optimize & secure PDFs: compress, repair, protect (encrypt), unlock (decrypt)",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "compress",
                        "repair",
                        "protect",
                        "unlock"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "pdf_convert",
        "description": "Convert PDFs: pdf_to_images, images_to_pdf, office_to_pdf, create_from_text",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "pdf_to_images",
                        "images_to_pdf",
                        "office_to_pdf",
                        "create_from_text"
                    ]
                },
                "params": {
                    "type": "object",
                    "default": {}
                }
            },
            "required": [
                "action"
            ]
        }
    },
    {
        "name": "pdf_batch",
        "description": "Execute multiple pdf_inspect/organize/optimize/convert steps in one MCP call",
        "inputSchema": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object"
                    }
                }
            },
            "required": [
                "steps"
            ]
        }
    }
]

PROMPTS: list[dict[str, Any]] = [
    {
        "name": "compress_and_protect_pdf",
        "description": "Compress a PDF using the ebook preset and encrypt it with a password",
        "arguments": [
            {"name": "input_path", "description": "Input PDF path", "required": True},
            {"name": "output_path", "description": "Final protected PDF path", "required": True},
        ],
    },
    {
        "name": "merge_and_export_images",
        "description": "Merge multiple PDFs into one document and render pages to PNG images",
        "arguments": [{"name": "output_pdf", "description": "Merged PDF path", "required": True}],
    },
]

RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "pdf://capabilities",
        "name": "PDF Studio MCP Capabilities",
        "description": "Offline PDF operations and compression presets",
        "mimeType": "application/json",
    }
]


def _check_allowed_path(path: str) -> Path:
    resolved = Path(path).expanduser().resolve()
    roots_raw = os.environ.get("PDF_STUDIO_MCP_ALLOWED_ROOTS", "").strip()
    if not roots_raw:
        return resolved
    roots = [Path(r).expanduser().resolve() for r in roots_raw.split(os.pathsep) if r.strip()]
    for root in roots:
        if resolved == root or root in resolved.parents:
            return resolved
    raise PermissionError(f"Path '{resolved}' is outside PDF_STUDIO_MCP_ALLOWED_ROOTS")


def _require_bin(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Required binary '{name}' not found in PATH")
    return found


def _run_cmd(cmd: list[str], timeout: int = 180) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)  # nosec B603 - validated list without shell=True
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr.strip()}")
    return proc.stdout


def _handle_inspect(action: str, params: dict[str, Any]) -> dict[str, Any]:
    inp = _check_allowed_path(params["input_path"])
    if not inp.is_file():
        raise FileNotFoundError(f"PDF not found: {inp}")

    if action == "info":
        pdfinfo = _require_bin("pdfinfo")
        out = _run_cmd([pdfinfo, str(inp)])
        meta: dict[str, Any] = {"path": str(inp), "size_bytes": inp.stat().st_size}
        for line in out.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower().replace(" ", "_")] = v.strip()
        if "pages" in meta:
            meta["pages"] = int(meta["pages"])
        return meta

    if action == "extract_text":
        pdftotext = _require_bin("pdftotext")
        cmd = [pdftotext]
        if "first_page" in params:
            cmd.extend(["-f", str(int(params["first_page"]))])
        if "last_page" in params:
            cmd.extend(["-l", str(int(params["last_page"]))])
        cmd.extend([str(inp), "-"])
        text = _run_cmd(cmd)
        limit = int(params.get("max_chars", 25000))
        truncated = len(text) > limit
        return {
            "path": str(inp),
            "char_count": len(text),
            "truncated": truncated,
            "text": text[:limit],
        }

    raise ValueError(f"Unknown inspect action: {action}")


def _handle_organize(action: str, params: dict[str, Any]) -> dict[str, Any]:
    if action == "merge":
        inputs = [str(_check_allowed_path(p)) for p in params["input_paths"]]
        if len(inputs) < 2:
            raise ValueError("merge requires at least 2 input_paths")
        out = _check_allowed_path(params["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        pdfunite = shutil.which("pdfunite")
        if pdfunite:
            _run_cmd([pdfunite, *inputs, str(out)])
        else:
            gs = _require_bin("gs")
            _run_cmd([gs, "-dBATCH", "-dNOPAUSE", "-q", "-sDEVICE=pdfwrite", f"-sOutputFile={out}", *inputs])
        return {"output_path": str(out), "merged_files": len(inputs), "size_bytes": out.stat().st_size}

    if action == "split":
        inp = _check_allowed_path(params["input_path"])
        out_dir = _check_allowed_path(params["output_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        prefix = str(params.get("prefix", inp.stem))
        pdfseparate = _require_bin("pdfseparate")
        pattern = str(out_dir / f"{prefix}_page_%d.pdf")
        _run_cmd([pdfseparate, str(inp), pattern])
        pages = sorted(str(p) for p in out_dir.glob(f"{prefix}_page_*.pdf"))
        return {"output_dir": str(out_dir), "page_count": len(pages), "pages": pages}

    if action == "extract_pages":
        inp = _check_allowed_path(params["input_path"])
        out = _check_allowed_path(params["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        first_p = int(params["first_page"])
        last_p = int(params.get("last_page", first_p))
        gs = _require_bin("gs")
        _run_cmd([
            gs, "-sDEVICE=pdfwrite", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-q",
            f"-dFirstPage={first_p}", f"-dLastPage={last_p}",
            f"-sOutputFile={out}", str(inp),
        ])
        return {"output_path": str(out), "first_page": first_p, "last_page": last_p}

    if action == "rotate":
        inp = _check_allowed_path(params["input_path"])
        out = _check_allowed_path(params["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        deg = int(params.get("degrees", 90))
        if deg not in (90, 180, 270, 0):
            raise ValueError("degrees must be 0, 90, 180, or 270")
        gs = _require_bin("gs")
        ps_rot = f"<</PageOffset [0 0] /Orientation {deg // 90}>> setpagedevice"
        _run_cmd([
            gs, "-sDEVICE=pdfwrite", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-q",
            "-dAutoRotatePages=/None", "-c", ps_rot, "-f", str(inp), f"-sOutputFile={out}",
        ])
        return {"output_path": str(out), "degrees": deg}

    raise ValueError(f"Unknown organize action: {action}")


def _handle_optimize(action: str, params: dict[str, Any]) -> dict[str, Any]:
    inp = _check_allowed_path(params["input_path"])
    out = _check_allowed_path(params["output_path"])
    if not inp.is_file():
        raise FileNotFoundError(f"PDF not found: {inp}")
    out.parent.mkdir(parents=True, exist_ok=True)
    gs = _require_bin("gs")
    orig_bytes = inp.stat().st_size

    if action == "compress":
        preset_key = str(params.get("preset", "ebook"))
        if preset_key not in COMPRESS_PRESETS:
            raise ValueError(f"Invalid preset '{preset_key}'. Choose from {list(COMPRESS_PRESETS.keys())}")
        _run_cmd([
            gs, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
            f"-dPDFSETTINGS={COMPRESS_PRESETS[preset_key]}",
            "-dNOPAUSE", "-dQUIET", "-dBATCH", "-dSAFER",
            f"-sOutputFile={out}", str(inp),
        ])
        new_bytes = out.stat().st_size
        savings = round((1.0 - (new_bytes / orig_bytes)) * 100.0, 2) if orig_bytes > 0 else 0.0
        return {
            "output_path": str(out),
            "preset": preset_key,
            "original_bytes": orig_bytes,
            "compressed_bytes": new_bytes,
            "savings_percent": savings,
        }

    if action == "repair":
        _run_cmd([
            gs, "-o", str(out), "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/prepress", "-dSAFER", str(inp),
        ])
        return {"output_path": str(out), "size_bytes": out.stat().st_size}

    if action == "protect":
        user_pw = str(params["user_password"])
        owner_pw = str(params.get("owner_password", user_pw))
        _run_cmd([
            gs, "-sDEVICE=pdfwrite", "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER",
            "-sOwnerPassword=" + owner_pw,
            "-sUserPassword=" + user_pw,
            "-dEncryptionR=3", "-dKeyLength=128",
            f"-sOutputFile={out}", str(inp),
        ])
        return {"output_path": str(out), "encrypted": True}

    if action == "unlock":
        pw = str(params["password"])
        _run_cmd([
            gs, "-sDEVICE=pdfwrite", "-dNOPAUSE", "-dBATCH", "-dQUIET", "-dSAFER",
            f"-sPDFPassword={pw}", f"-sOutputFile={out}", str(inp),
        ])
        return {"output_path": str(out), "unlocked": True}

    raise ValueError(f"Unknown optimize action: {action}")


def _handle_convert(action: str, params: dict[str, Any]) -> dict[str, Any]:
    if action == "pdf_to_images":
        inp = _check_allowed_path(params["input_path"])
        out_dir = _check_allowed_path(params["output_dir"])
        out_dir.mkdir(parents=True, exist_ok=True)
        dpi = int(params.get("dpi", 150))
        fmt = str(params.get("format", "png")).lower()
        pdftoppm = _require_bin("pdftoppm")
        flag = "-jpeg" if fmt in ("jpg", "jpeg") else "-png"
        prefix = str(out_dir / str(params.get("prefix", inp.stem)))
        _run_cmd([pdftoppm, flag, "-r", str(dpi), str(inp), prefix])
        ext = "jpg" if flag == "-jpeg" else "png"
        imgs = sorted(str(p) for p in out_dir.glob(f"{Path(prefix).name}-*.{ext}"))
        return {"output_dir": str(out_dir), "dpi": dpi, "images": imgs}

    if action == "images_to_pdf":
        inputs = [str(_check_allowed_path(p)) for p in params["input_paths"]]
        out = _check_allowed_path(params["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        magick = shutil.which("magick") or shutil.which("convert")
        if not magick:
            raise RuntimeError("ImageMagick ('magick' or 'convert') not found in PATH")
        _run_cmd([magick, *inputs, str(out)])
        return {"output_path": str(out), "pages": len(inputs), "size_bytes": out.stat().st_size}

    if action == "office_to_pdf":
        inp = _check_allowed_path(params["input_path"])
        out_dir = _check_allowed_path(params["output_dir"]) if "output_dir" in params else inp.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            raise RuntimeError("LibreOffice ('soffice' or 'libreoffice') not found in PATH")
        with tempfile.TemporaryDirectory() as profile_dir:
            _run_cmd([
                soffice, f"-env:UserInstallation={Path(profile_dir).as_uri()}",
                "--headless", "--norestore", "--convert-to", "pdf",
                "--outdir", str(out_dir), str(inp),
            ])
        out_pdf = out_dir / f"{inp.stem}.pdf"
        if "output_path" in params:
            desired = _check_allowed_path(params["output_path"])
            desired.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(out_pdf), str(desired))
            out_pdf = desired
        return {"output_path": str(out_pdf), "size_bytes": out_pdf.stat().st_size}

    if action == "create_from_text":
        out = _check_allowed_path(params["output_path"])
        out.parent.mkdir(parents=True, exist_ok=True)
        title = str(params.get("title", "Document"))
        body = str(params.get("body", ""))
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            raise RuntimeError("LibreOffice ('soffice' or 'libreoffice') not found in PATH for create_from_text")
        paragraphs = "".join(f"<p>{html.escape(line)}</p>" for line in body.splitlines() if line.strip()) or "<p></p>"
        html_doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title></head><body><h1>{html.escape(title)}</h1>{paragraphs}</body></html>"
        with tempfile.TemporaryDirectory() as tmp_dir, tempfile.TemporaryDirectory() as profile_dir:
            tmp_html = Path(tmp_dir) / f"{out.stem}.html"
            tmp_html.write_text(html_doc, encoding="utf-8")
            _run_cmd([
                soffice, f"-env:UserInstallation={Path(profile_dir).as_uri()}",
                "--headless", "--norestore", "--convert-to", "pdf",
                "--outdir", str(out.parent), str(tmp_html),
            ])
            generated = out.parent / f"{out.stem}.pdf"
            if generated != out:
                shutil.move(str(generated), str(out))
        return {"output_path": str(out), "title": title, "size_bytes": out.stat().st_size}

    raise ValueError(f"Unknown convert action: {action}")


def _dispatch_tool(name: str, args: dict[str, Any]) -> Any:
    if name == "pdf_status":
        bins = ("gs", "pdfunite", "pdfseparate", "pdftoppm", "pdftotext", "pdfinfo", "magick", "libreoffice")
        return {b: shutil.which(b) for b in bins}
    if name == "pdf_inspect":
        return _handle_inspect(args["action"], args.get("params", {}))
    if name == "pdf_organize":
        return _handle_organize(args["action"], args.get("params", {}))
    if name == "pdf_optimize":
        return _handle_optimize(args["action"], args.get("params", {}))
    if name == "pdf_convert":
        return _handle_convert(args["action"], args.get("params", {}))
    if name == "pdf_batch":
        results = []
        for idx, step in enumerate(args.get("steps", [])):
            tname = step.get("tool", "")
            if tname == "pdf_batch":
                raise ValueError("Nested pdf_batch calls are not allowed")
            results.append({"step": idx, "tool": tname, "result": _dispatch_tool(tname, step.get("args", {}))})
        return {"completed": len(results), "results": results}
    raise ValueError(f"Unknown tool: {name}")


def handle_rpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}, "prompts": {}, "resources": {}},
                "serverInfo": {"name": "pdf-studio-mcp", "version": "0.2.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "prompts/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": PROMPTS}}
    if method == "prompts/get":
        params = req.get("params", {})
        pname = str(params.get("name") or "")
        pargs = params.get("arguments") or {}
        if pname == "compress_and_protect_pdf":
            msg = f"Use pdf_batch on {pargs.get('input_path', 'in.pdf')}: compress (ebook) -> protect -> {pargs.get('output_path', 'out.pdf')}."
            return {"jsonrpc": "2.0", "id": req_id, "result": {"messages": [{"role": "user", "content": {"type": "text", "text": msg}}]}}
        if pname == "merge_and_export_images":
            msg = f"Use pdf_organize (merge) to {pargs.get('output_pdf', 'merged.pdf')} and pdf_convert (pdf_to_images)."
            return {"jsonrpc": "2.0", "id": req_id, "result": {"messages": [{"role": "user", "content": {"type": "text", "text": msg}}]}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown prompt: {pname}"}}
    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": RESOURCES}}
    if method == "resources/read":
        uri = str((req.get("params") or {}).get("uri") or "")
        if uri == "pdf://capabilities":
            payload = {
                "compress_presets": list(COMPRESS_PRESETS.keys()),
                "tools": [t["name"] for t in TOOLS],
            }
            return {"jsonrpc": "2.0", "id": req_id, "result": {"contents": [{"uri": uri, "mimeType": "application/json", "text": json.dumps(payload, indent=2)}]}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown resource: {uri}"}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name", "")
        args = params.get("arguments", {})
        try:
            res = _dispatch_tool(name, args)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}}
        except Exception as exc:
            logger.exception("Tool call failed: %s", name)
            return {"jsonrpc": "2.0", "id": req_id, "result": {"isError": True, "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}]}}
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--http", action="store_true", help="Run Streamable HTTP transport instead of stdio")
    parser.add_argument("--host", default=os.environ.get("MCP_HTTP_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("MCP_HTTP_PORT", "8000")))
    args, _ = parser.parse_known_args()
    if args.http or os.environ.get("MCP_TRANSPORT", "").strip().lower() == "http":
        serve_http(server_name="pdf-studio-mcp", tools_count=len(TOOLS), rpc_handler=handle_rpc_request, host=args.host, port=args.port)
        return
    level_name = os.environ.get("LOG_LEVEL", "WARNING").upper()
    if "--log-level" in sys.argv:
        idx = sys.argv.index("--log-level")
        if idx + 1 < len(sys.argv):
            level_name = sys.argv[idx + 1].upper()
    logging.basicConfig(stream=sys.stderr, level=getattr(logging, level_name, logging.WARNING), format="%(levelname)s:%(name)s:%(message)s")
    logger.info("Starting pdf-studio-mcp stdio server")
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_rpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
