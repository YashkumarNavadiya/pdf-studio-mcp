# pdf-studio-mcp

[![PDF Studio MCP server](https://mcprush.com/badge/pdf-studio-mcp/card.svg)](https://mcprush.com/to/pdf-studio-mcp?ref=badge)

[![CI](https://github.com/YashkumarNavadiya/pdf-studio-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/YashkumarNavadiya/pdf-studio-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

A **100% local, private, zero-dependency Model Context Protocol (MCP) server** for all-in-one PDF editing — merge, split, compress, rotate, password-protect, unlock, extract text, and convert Office/images to PDF without uploading files to cloud services.

## Highlights
- **6 Compact Grouped Tools:**
  - `pdf_status` — Check `gs`, `pdfunite`, `pdfseparate`, `pdftoppm`, `pdftotext`, `pdfinfo`, `magick`, and `libreoffice`.
  - `pdf_inspect` — `info` (metadata, page count, encryption), `extract_text`.
  - `pdf_organize` — `merge`, `split`, `extract_pages`, `rotate`.
  - `pdf_optimize` — `compress` (`screen`, `ebook`, `printer`, `prepress`), `repair`, `protect` (128-bit password encryption), `unlock`.
  - `pdf_convert` — `pdf_to_images`, `images_to_pdf`, `office_to_pdf`, `create_from_text`.
  - `pdf_batch` — Chain any combination of PDF steps in one MCP call.
- **MCP Prompts & Resources:** Exposes `pdf://capabilities` and prompts (`compress_and_protect_pdf`, `merge_and_export_images`).
- **Optional Directory Sandboxing:** Restrict file access with `PDF_STUDIO_MCP_ALLOWED_ROOTS`.

## Prerequisites
- **Python 3.10+**
- **Ghostscript (`gs`)** and **Poppler (`pdfinfo`, `pdftotext`, `pdftoppm`, `pdfunite`, `pdfseparate`)**
- Optional: **ImageMagick (`magick`)** for `images_to_pdf`, **LibreOffice (`soffice`)** for `office_to_pdf` & `create_from_text`.

## Installation & Quick Setup

### Option 1: Zero-Install with `uvx`
```json
{
  "mcpServers": {
    "pdf-studio": {
      "command": "uvx",
      "args": ["pdf-studio-mcp"]
    }
  }
}
```

### Option 2: Install with `pip`
```bash
pip install pdf-studio-mcp
```

## Environment Variables
| Variable | Description |
| :--- | :--- |
| `PDF_STUDIO_MCP_ALLOWED_ROOTS` | Optional `:` (or `;` on Windows) separated list of allowed directories |
| `LOG_LEVEL` | Diagnostic logging to `stderr` (`DEBUG`, `INFO`, `WARNING`) |

## License
MIT — see [LICENSE](LICENSE).

---

<!-- mcp-name: io.github.YashkumarNavadiya/pdf-studio-mcp -->
