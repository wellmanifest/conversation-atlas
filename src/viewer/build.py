#!/usr/bin/env python3
"""Turn a view document into one HTML file that works offline: `build.py VIEW.json OUT.html`."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "standard"))

from atlas_view_check import load_strict_json, validate_view


def _time(value: str) -> datetime:
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError(f"time without a zone: {value}")
    return moment


def _utc(moment: datetime) -> str:
    """One spelling: browsers do not read every form that Python accepts."""
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build(view: dict[str, Any]) -> str:
    """Refuse a view that breaks the contract or has an entry outside its range: it would silently disappear."""
    findings = validate_view(view)
    if findings:
        raise ValueError("; ".join(f"{item['code']}: {item['detail']}" for item in findings))
    view = deepcopy(view)
    timeline = view["timeline"]
    start, end = _time(timeline["rangeStart"]), _time(timeline["rangeEnd"])
    timeline.update(rangeStart=_utc(start), rangeEnd=_utc(end))
    for item in [*view["series"], *view["events"]]:
        moment = _time(item["timestamp"])
        if not start <= moment <= end:
            raise ValueError(f"entry outside the range: {item['timestamp']}")
        item["timestamp"] = _utc(moment)
    axes = view["axes"]
    for item in view["radar"]["dimensions"]:
        if item["value"] is not None and not axes["min"] <= item["value"] <= axes["max"]:
            raise ValueError(f"radar value outside the scale: {item['name']}")
    script = "\n".join((HERE / name).read_text("utf-8") for name in ("model.js", "view.js"))
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    # `<` would let a text close the script element.
    data = json.dumps(view, ensure_ascii=False).replace("<", "\\u003c")
    page = (HERE / "viewer.html").read_text("utf-8")
    head, rest = page.split("@@VIEW@@")
    return head.replace("@@SCRIPT_HASH@@", f"'sha256-{digest}'") + data + rest.replace("@@SCRIPT@@", script)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        page = build(load_strict_json(Path(sys.argv[1])))
        Path(sys.argv[2]).write_text(page, "utf-8", newline="\n")
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{sys.argv[2]}: written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
