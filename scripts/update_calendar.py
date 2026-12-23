"""下載國語實小行事曆 (.ics)，整理成網頁使用的 calendar.json。

只保留放假日與重要活動的日期、名稱；原檔的承辦人與信箱不寫入。
"""
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://e.meps.tp.edu.tw/calendar/download"
OUTPUT = Path(__file__).resolve().parent.parent / "calendar.json"

HOLIDAY = re.compile(r"放假|補假")
IMPORTANT = re.compile(r"評量|畢業考|校慶|運動會|結業式|畢業典禮|畢業旅行")
NOT_IMPORTANT = re.compile(r"會議|說明會|截止|調查|練習")


def parse_events(ics):
    """回傳 [(日期, 名稱)]；跨日活動在原檔以多個 RDATE 表示。"""
    events = []
    dates, title = [], ""
    for line in re.sub(r"\r?\n[ \t]", "", ics).splitlines():
        name, _, value = line.partition(":")
        name = name.split(";")[0]
        if line == "BEGIN:VEVENT":
            dates, title = [], ""
        elif name in ("DTSTART", "RDATE"):
            dates += [f"{d[:4]}-{d[4:6]}-{d[6:8]}" for d in value.split(",")]
        elif name == "SUMMARY":
            title = re.sub(r"\\([,;\\])", r"\1", value)
            title = re.sub(r"^【?[^【】]*】", "", title).strip()
        elif line == "END:VEVENT":
            events += [(d, title) for d in dates]
    return events


def classify(title):
    if HOLIDAY.search(title):
        return "holiday"
    if IMPORTANT.search(title) and not NOT_IMPORTANT.search(title):
        return "event"
    return None


def build(events, old, today):
    """原檔會移除過去的活動，所以今天以前的舊資料要保留。"""
    merged = {(e["date"], e["title"]): e for e in old.get("events", []) if e["date"] < today}
    for date, title in events:
        kind = classify(title)
        if kind:
            merged[(date, title)] = {"date": date, "title": title, "type": kind}
    return {
        "start": old.get("start", today),
        "end": max(date for date, _ in events),
        "events": [merged[key] for key in sorted(merged)],
    }


def main():
    request = urllib.request.Request(URL, headers={"User-Agent": "Band-Duty-Scheduler"})
    with urllib.request.urlopen(request, timeout=60) as response:
        events = parse_events(response.read().decode("utf-8"))
    if not events:
        raise SystemExit("行事曆沒有任何活動，保留原有 calendar.json")

    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    data = build(events, old, today)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"共 {len(events)} 筆，保留 {len(data['events'])} 筆，{data['start']} ~ {data['end']}")


if __name__ == "__main__":
    main()
