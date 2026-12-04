"""ReportExporter: writes results to disk as CSV, JSON, Markdown and a static HTML dashboard."""

import base64
import json
import mimetypes
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import Any

import pandas as pd


class ReportExporter:
    def __init__(self, output_dir: Path) -> None:
        self._dir = Path(output_dir)

    def csv(self, df: pd.DataFrame, name: str, index: bool = False) -> Path:
        return self._write(
            self._filename(name, ".csv"), lambda p: df.to_csv(p, index=index)
        )

    def json(self, data: dict[str, Any], name: str) -> Path:
        return self._write(
            self._filename(name, ".json"),
            lambda p: p.write_text(
                json.dumps(data, indent=2, ensure_ascii=False, default=str),
                encoding="utf-8",
            ),
        )

    def markdown(
        self,
        title: str,
        overview: dict[str, Any],
        tables: dict[str, pd.DataFrame],
        name: str = "report",
    ) -> Path:
        parts = [f"# {title}", "", "## Overview", ""]
        parts += [f"- **{k.replace('_', ' ')}**: {v}" for k, v in overview.items()]
        for heading, table in tables.items():
            parts += [
                "",
                f"## {heading}",
                "",
                f"```\n{table.to_string(index=False)}\n```",
            ]
        return self._write(
            self._filename(name, ".md"),
            lambda p: p.write_text("\n".join(parts) + "\n", encoding="utf-8"),
        )

    def dashboard(
        self,
        title: str,
        overview: dict[str, Any],
        tables: dict[str, pd.DataFrame],
        charts: list[Path],
        name: str = "dashboard",
    ) -> Path:
        """Single HTML page: KPI tiles, embedded charts and tables."""
        tiles = "".join(
            f"<div class='tile'><b>{escape(str(v))}</b><span>{escape(k.replace('_', ' '))}</span></div>"
            for k, v in overview.items()
        )
        imgs = "".join(
            f"<img src='{self._image_src(c)}' alt='{escape(c.stem)}'>" for c in charts
        )
        tbls = "".join(
            f"<h2>{escape(h)}</h2>{t.to_html(index=False, border=0)}"
            for h, t in tables.items()
        )
        page = f"""<!doctype html><meta charset="utf-8"><title>{escape(title)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#222}}
.tiles{{display:flex;flex-wrap:wrap;gap:1rem}}.tile{{background:#f2f5f9;padding:.8rem 1.2rem;border-radius:8px}}
.tile b{{display:block;font-size:1.5rem}}.tile span{{color:#667;font-size:.8rem}}
.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:1rem}}
img{{max-width:100%}}table{{border-collapse:collapse}}td,th{{padding:.25rem .8rem;text-align:left}}
tr:nth-child(even){{background:#f7f7f7}}</style>
<h1>{escape(title)}</h1><div class="tiles">{tiles}</div>
<div class="charts">{imgs}</div>{tbls}"""
        return self._write(
            self._filename(name, ".html"),
            lambda p: p.write_text(page, encoding="utf-8"),
        )

    @staticmethod
    def _filename(name: str, suffix: str) -> str:
        normalized = name.strip()
        file_path = Path(normalized)

        if (
            not normalized
            or file_path.is_absolute()
            or len(file_path.parts) != 1
            or file_path.name in {"", ".", ".."}
            or "/" in name
            or "\\" in name
        ):
            raise ValueError(f"Invalid output name: {name!r}")

        return f"{normalized}{suffix}"

    def _write(self, filename: str, writer: Callable[[Path], object]) -> Path:
        file_path = Path(filename)
        if (
            file_path.is_absolute()
            or len(file_path.parts) != 1
            or file_path.name in {"", ".", ".."}
            or "/" in filename
            or "\\" in filename
        ):
            raise ValueError(f"Invalid output filename: {filename!r}")

        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / file_path.name
        writer(path)
        return path

    @staticmethod
    def _image_src(path: Path) -> str:
        if not path.exists():
            raise FileNotFoundError(path)

        mime_type = mimetypes.guess_type(path.name)[0]
        if mime_type is None or not mime_type.startswith("image/"):
            mime_type = "application/octet-stream"

        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"
