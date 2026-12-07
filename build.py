"""Google Sheets「掲載データ」タブを読んで _site/index.html を作る（GitHub Actions から実行）"""
import csv, io, json, os, re, sys, urllib.request

SHEET_ID = "1K5sUYMBleCtXfEXSvc3vI2ndmMCZ51u_xre7EQ4BQIc"
GID = "2001"  # 「掲載データ」タブ（シートURLの gid= の値）
URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={GID}"

def cell(r, k): return (r.get(k) or "").strip()
def pair(r, b):
    ja, en = cell(r, b + "_日"), cell(r, b + "_英")
    return {"ja": ja or en, "en": en or ja}
def split(s): return [x.strip() for x in re.split(r"[,、，]", s) if x.strip()]

def main():
    if os.environ.get("CSV_FILE"):  # 手元での確認用
        text = open(os.environ["CSV_FILE"], encoding="utf-8-sig").read()
    else:
        text = urllib.request.urlopen(URL, timeout=60).read().decode("utf-8-sig")
    if not re.match(r"id,", text):
        sys.exit("シートを読み込めませんでした。共有設定（リンクを知っている全員が閲覧可）と GID を確認してください。")
    events, skipped = [], 0
    for r in csv.DictReader(io.StringIO(text)):
        id_ = cell(r, "id")
        if not id_:
            continue
        p = []
        start, end = cell(r, "開始"), cell(r, "終了")
        if not re.fullmatch(r"\d{1,2}:\d{2}", start): p.append(f"開始 '{start}'")
        if not re.fullmatch(r"\d{1,2}:\d{2}", end): p.append(f"終了 '{end}'")
        dates = split(cell(r, "開催日"))
        p += [f"開催日 '{d}'" for d in dates if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
        src = cell(r, "参照元URL")
        if not re.match(r"https?://", src): p.append("参照元URL がない")
        if not cell(r, "州"): p.append("州 がない")
        if not (cell(r, "会名_日") or cell(r, "会名_英")): p.append("会名 がない")
        if p:
            print(f"::warning::{id_} を飛ばしました: {' / '.join(p)}")
            skipped += 1
            continue
        note = pair(r, "メモ")
        events.append({
            "id": id_, "state": cell(r, "州"), "county": cell(r, "郡"), "city": pair(r, "市"),
            "langs": split(cell(r, "言語")), "title": pair(r, "会名"), "venue": pair(r, "会場"),
            "address": cell(r, "住所"), "start": start, "end": end, "dates": dates,
            "age": pair(r, "対象"), "reg": pair(r, "申込"), "note": note if note["ja"] else None,
            "sourceName": pair(r, "参照元名"), "source": src, "checked": cell(r, "最終確認日"),
        })
    if not events:
        sys.exit("掲載できる行が1件もないため、サイトは変更しませんでした。")
    html = open("template.html", encoding="utf-8").read()
    if "/*EVENTS_JSON*/[]" not in html:
        sys.exit("template.html の形が変わっています。")
    data = json.dumps(events, ensure_ascii=False).replace("</", "<\\/")
    os.makedirs("_site", exist_ok=True)
    with open("_site/index.html", "w", encoding="utf-8") as f:
        f.write(html.replace("/*EVENTS_JSON*/[]", data))
    print(f"サイトを作りました: {len(events)} 件" + (f"（{skipped} 件は飛ばしました）" if skipped else ""))

main()
