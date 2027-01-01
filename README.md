# pdf-studio-mcp

[![Pdf Studio MCP server](https://mcprush.com/badge/pdf-studio-mcp/card.svg)](https://mcprush.com/to/pdf-studio-mcp?ref=badge)

[![PyPI](https://img.shields.io/pypi/v/pdf-studio-mcp.svg)](https://pypi.org/project/pdf-studio-mcp/) [![CI](https://github.com/YashkumarNavadiya/pdf-studio-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/pdf-studio-mcp/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![MCP Registry](https://img.shields.io/badge/MCP_Registry-Published-38bdf8.svg)](https://registry.modelcontextprotocol.io/)

Local, zero-dependency Model Context Protocol (MCP) server for all-in-one PDF editing (merge, split, compress, rotate, protect, unlock, OCR/text, convert) — private offline alternative to cloud PDF tools

## Highlights

- **Zero runtime dependencies** — pure Python standard library (`urllib`, `json`, `subprocess`, `ssl`), minimal supply-chain footprint.
- **Token-efficient output** — compact structured JSON responses designed to conserve LLM context.
- **Dual transport** — `stdio` (default for desktop clients) and `--http` (Streamable HTTP on `127.0.0.1:8000/mcp`).

## Quickstart & Client Configuration

### Claude Desktop / Cursor / VS Code (`uvx`)

```json
{
  "mcpServers": {
    "pdf-studio": {
      "command": "uvx",
      "args": [
        "pdf-studio-mcp"
      ],
      "env": {
        "PDF_STUDIO_MCP_ALLOWED_ROOTS": "your-pdf-studio-mcp-allowed-roots"
      }
    }
  }
}
```

### CLI Usage (`pip` / `pipx`)

```bash
pip install pdf-studio-mcp
pdf-studio-mcp           # stdio (default)
pdf-studio-mcp --http    # Streamable HTTP on 127.0.0.1:8000/mcp
```

## Tools (6)

| Tool | Description | Parameters |
|---|---|---|
| `pdf_status` | Check local PDF engines (gs, pdfunite, pdfseparate, pdftoppm, pdftotext, pdfinfo, magick, libreoffice) | — |
| `pdf_inspect` | Inspect PDFs: info (metadata & page count), extract_text | `action`*, `params` |
| `pdf_organize` | Organize PDFs: merge, split, extract_pages, rotate | `action`*, `params` |
| `pdf_optimize` | Optimize & secure PDFs: compress, repair, protect (encrypt), unlock (decrypt) | `action`*, `params` |
| `pdf_convert` | Convert PDFs: pdf_to_images, images_to_pdf, office_to_pdf, create_from_text | `action`*, `params` |
| `pdf_batch` | Execute multiple pdf_inspect/organize/optimize/convert steps in one MCP call | `steps`* |

*Parameters marked with `*` are required.*

## Environment Variables

| Variable | Required | Secret | Description |
|---|---|---|---|
| `PDF_STUDIO_MCP_ALLOWED_ROOTS` | No | No | Configuration value for PDF_STUDIO_MCP_ALLOWED_ROOTS |

## Security & License

- Scanned with `bandit` and tested with `pytest` on every commit via GitHub Actions CI.
- Dependabot vulnerability alerts and automated security updates enabled.
- **License:** MIT — see [LICENSE](LICENSE).

<!-- mcp-name: io.github.YashkumarNavadiya/pdf-studio-mcp -->
