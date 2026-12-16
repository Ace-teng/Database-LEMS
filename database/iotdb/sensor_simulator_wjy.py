"""Replay S01 in timestamp order. One sender per checkpoint and device."""
import argparse
import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

START = 1797213600000
END = START + 7 * 60000


def samples(device="D001"):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", device):
        raise ValueError("Invalid device ID")
    source = Path(__file__).resolve().parents[1] / "sample.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    points = [dict(p, device=device) for p in data["points"]
              if p["device"] == "D001" and START <= p["t"] < END]
    if [p["t"] for p in points] != list(range(START, END, 60000)):
        raise ValueError("Expected seven ordered D001 samples")
    return points


def replay(points, post, checkpoint, url, until=7):
    """Advance only on explicit acknowledgement. Resume by rerunning."""
    state = dict(url=url, points=points, next_index=0)

    def save():
        tmp = checkpoint.with_suffix(".tmp")
        tmp.write_text(json.dumps(state), encoding="utf-8")
        tmp.replace(checkpoint)

    if checkpoint.exists():
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
        index = saved["next_index"]
        if type(index) is not int or not 0 <= index <= len(points) or saved != dict(state, next_index=index):
            raise ValueError("Checkpoint mismatch. Check URL, device and fixture.")
        state = saved
    else:
        save()
    for i in range(state["next_index"], min(until, len(points))):
        result = post(points[i])
        if not isinstance(result, dict) or type(result.get("duplicate")) is not bool:
            raise ValueError("Missing acknowledgement")
        state["next_index"] = i + 1
        save()
        yield i + 1, result["duplicate"]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="D001")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--until", type=int, choices=range(1, 8), default=7)
    args = parser.parse_args()
    points = samples(args.device)
    if not args.send:
        print(json.dumps(points[:args.until], indent=2))
        return
    token = os.getenv("LEMS_ADMIN_TOKEN")
    if not token:
        parser.error("Set LEMS_ADMIN_TOKEN for the local test server")
    url = f"http://127.0.0.1:{args.port}/api/samples"
    checkpoint = Path(f".lems-s01-{args.port}-{args.device}.json")
    opener = build_opener(NoRedirect)

    def post(point):
        request = Request(url, json.dumps(point).encode(), headers={
            "Authorization": "Bearer " + token, "Content-Type": "application/json"})
        with opener.open(request, timeout=20) as response:
            return json.load(response)

    try:
        for number, duplicate in replay(points, post, checkpoint, url, args.until):
            print(number, "duplicate" if duplicate else "processed")
        print("Checkpoint", checkpoint, "next_index", json.loads(checkpoint.read_text())["next_index"])
    except HTTPError as exc:
        parser.error(f"HTTP {exc.code}. Inspect server state before resuming. No point skipped.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"{exc}. Inspect {checkpoint} and rerun to resume.")


if __name__ == "__main__":
    main()
