"""HCMC Business–Government Dialogue (Hệ thống Đối thoại Doanh nghiệp - Chính quyền TP.HCM, run by ITPC).

Site: https://doithoaidn.hochiminhcity.gov.vn (plain HTML, no RSS). The "Thông báo" page lists every dialogue
conference of the year (one per topic: food safety, labour, social insurance, banking, tax, customs, health,
e-commerce, ...). Each conference gets up to three posts:
  - THƯ MỜI (invitation): date, place, registration form, before the conference;
  - TÀI LIỆU TRAO ĐỔI (material): slides or a Drive folder shown at the conference;
  - TÀI LIỆU NỘI DUNG HỎI - ĐÁP (Q&A): "Phụ lục 1", a PDF on Google Drive with every company question and the
    official answer of the agency (Thuế TP, Sở Công Thương, BHXH TP, Hải quan, ...).

Every run (part of ./run.sh, or alone with ./run.sh dialogue):
  1. reads the notice list (one request), keeps every post in data/doithoai.json;
  2. opens each new post, finds Drive files and folders, downloads each new PDF to data/doithoai/files/;
  3. extracts the text (PyMuPDF from the PDF Python, ~/.local/pdfenv) and splits it into questions:
     company + MST, question, answering agency, answer, laws cited;
  4. writes the vault notes in 3_Resources/desks/vn/hcmc-dialogue/ (index + one note per conference).
A file that fails (timeout, cut off, broken font) is tried again on the next run. No AI (cost $0); Claude writes
the cross-session synthesis (synthesis.md) on request.
"""
import json
import re
import subprocess
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path

from .net import FetchError, fetch

BASE = "https://doithoaidn.hochiminhcity.gov.vn"
LIST_URL = BASE + "/index.php/noidung/thongbao"
NOTICE_URL = BASE + "/index.php/noidung/xem/{}"
DRIVE_DL = "https://drive.google.com/uc?export=download&id={}"
DRIVE_FOLDER = "https://drive.google.com/embeddedfolderview?id={}"
VN = timezone(timedelta(hours=7))
DEFAULT_PDF_PY = str(Path.home() / ".local" / "pdfenv" / "bin" / "python")

# PDF text, run in the PDF Python in isolated mode (-I): the downloaded file is data, never code.
_PDF_CODE = ("import sys, pymupdf\n"
             "d = pymupdf.open(sys.argv[1])\n"
             "open(sys.argv[2], 'w', encoding='utf-8').write(''.join('\\n<<<PAGE %d>>>\\n' % (i + 1) + p.get_text()"
             " for i, p in enumerate(d)))\n"
             "print(len(d))\n")


# ---------- notice list and posts ----------

def _squash_hrefs(html):
    """The site breaks its links over several lines (href="\\n  https://.../xem/\\n  413"): rejoin them."""
    return re.sub(r'href="([^"]*)"', lambda m: 'href="' + re.sub(r"\s+", "", m.group(1)) + '"', html)


def _clean(s):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def classify(title):
    t = title.upper()
    if "HỎI - ĐÁP" in t or "HỎI ĐÁP" in t or "HỎI-ĐÁP" in t:
        return "qa"
    if t.startswith("THƯ MỜI"):
        return "invite"
    if t.startswith("TÀI LIỆU"):
        return "material"
    return "other"


def topic_of(title):
    m = re.search(r"CHUYÊN ĐỀ\s*:?\s*(?:VỀ\s+)?(?:LĨNH VỰC\s+|LÍNH VỰC\s+)?(.+?)\s*\(NGÀY", title, re.I)
    t = (m.group(1) if m else title).strip(' "“”')
    if not t:
        return title
    t = t[:1].upper() + t[1:].lower()
    for ac in ("BHXH", "BHYT", "BHTN", "TMĐT", "TP.HCM", "KCN", "KCX", "KCNC", "FDI", "ESG"):
        t = re.sub(rf"(?<!\w){re.escape(ac.lower())}(?!\w)", ac, t)
    return t


def dialogue_date(title):
    m = re.search(r"NGÀY\s+(\d{1,2})/(\d{1,2})/(\d{4})", title, re.I)
    if not m:
        return None
    d, mo, y = (int(x) for x in m.groups())
    try:
        return date(y, mo, d).isoformat()
    except ValueError:
        return None


def parse_list(html):
    """Posts on the notice page: [{id, title, link, posted (dd/mm/yyyy → ISO or None), kind, topic, dialogue_date}].
    The page has two lists: "Tin nổi bật" (titles, no dates) and the dated list (<span class="time">)."""
    html = _squash_hrefs(html)
    posts = {}
    for m in re.finditer(r'<a href="[^"]*?/noidung/xem/(\d+)"(?![^>]*class="view")[^>]*>(.*?)</a>', html, re.S):
        pid, title = m.group(1), _clean(m.group(2))
        if len(title) < 20 or title.lower().startswith("xem"):
            continue
        p = posts.setdefault(pid, {"id": pid, "title": title, "posted": None})
        if len(title) > len(p["title"]):
            p["title"] = title
        # The dated list puts <span class="time">dd/mm/yyyy</span> after the link, before the next post.
        # The same post's "Xem chi tiết" link sits in between, so stop only at a link to another post.
        tail = html[m.end():m.end() + 2500]
        other = re.search(r"/noidung/xem/(?!%s\")\d+\"" % pid, tail)
        d = re.search(r'class="time"[^>]*>\s*(\d{1,2})/(\d{1,2})/(\d{4})', tail[:other.start()] if other else tail)
        if d and not p["posted"]:
            dd, mm, yy = (int(x) for x in d.groups())
            p["posted"] = date(yy, mm, dd).isoformat()
    out = []
    for p in posts.values():
        p.update(link=NOTICE_URL.format(p["id"]), kind=classify(p["title"]), topic=topic_of(p["title"]),
                 dialogue_date=dialogue_date(p["title"]))
        out.append(p)
    return sorted(out, key=lambda p: -int(p["id"]))


def feed_items(body, tz=VN):
    """For the daily radar (collect.feed, format "doithoai_list"): every post as a feed item, dated by its posting
    day (noon local time). Posts only in "Tin nổi bật" have no date and are left out of the daily page."""
    html = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    items = []
    for p in parse_list(html):
        if not p["posted"]:
            continue
        y, m, d = (int(x) for x in p["posted"].split("-"))
        label = {"qa": "Hỏi - đáp", "invite": "Thư mời", "material": "Tài liệu"}.get(p["kind"], "Thông báo")
        items.append({"title": p["title"][:200], "link": p["link"],
                      "summary": f"Đối thoại DN - Chính quyền TP.HCM · {label} · chuyên đề {p['topic']}",
                      "published": datetime(y, m, d, 12, tzinfo=tz).astimezone(timezone.utc).isoformat()})
    return items


def parse_notice(html):
    """Body of one post: Drive files and folders, registration forms, and the text (for invitations)."""
    html = _squash_hrefs(html)
    files = sorted(set(re.findall(r"drive\.google\.com/file/d/([\w-]+)", html)))
    folders = sorted(set(re.findall(r"drive\.google\.com/drive/(?:u/\d+/)?folders/([\w-]+)", html)))
    forms = sorted(set(re.findall(r"https://(?:forms\.gle|docs\.google\.com/forms)/[\w/.-]+", html)))
    # The post body sits between the post title and "Trở về"; the sidebar repeats other titles, so take the last part.
    text = _clean(re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S))
    end = text.rfind("Trở về")
    body = text[:end] if end > 0 else text
    return {"files": files, "folders": folders, "forms": forms, "text": body[-3000:]}


def drive_folder(fid):
    """Public Drive folder → [(file_id, name)] (the embedded view is plain HTML)."""
    html = fetch(DRIVE_FOLDER.format(fid), timeout=40).decode("utf-8", "replace")
    ids = re.findall(r"file/d/([\w-]+)", html)
    names = [unescape(n) for n in re.findall(r'flip-entry-title">([^<]+)', html)]
    return list(zip(ids, names)) if len(ids) == len(names) else [(i, "") for i in dict.fromkeys(ids)]


# ---------- files and text ----------

DRIVE_DL_CONFIRM = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"


def download(fid, dest):
    """Download a public Drive file. A PDF must start with %PDF and end with %%EOF, or it was cut off.
    Large files first answer with a "can't scan for viruses" page: then ask again with confirm=t."""
    body = fetch(DRIVE_DL.format(fid), timeout=300, retries=2)
    if body[:5] != b"%PDF-" and body[:2] != b"PK" and b"<html" in body[:2000].lower():
        body = fetch(DRIVE_DL_CONFIRM.format(fid), timeout=300, retries=2)
    if body[:5] == b"%PDF-":
        if b"%%EOF" not in body[-2048:]:
            raise FetchError(f"PDF cut off ({len(body)} bytes)")
        dest.write_bytes(body)
        return "pdf", len(body)
    if body[:2] == b"PK":
        dest.with_suffix(".zip").write_bytes(body)
        return "office", len(body)
    raise FetchError("not a file (Drive asked for sign-in or a virus-scan confirmation)")


def pdf_text(pdf, txt, pdf_py):
    r = subprocess.run([pdf_py, "-I", "-c", _PDF_CODE, str(pdf), str(txt)], capture_output=True, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-200:])
    return int(r.stdout.strip() or 0)


def garbled(text):
    """Some PDFs carry a broken font map (Vietnamese letters come out as Cyrillic/Armenian signs): needs OCR."""
    odd = len(re.findall(r"[Ѐ-֏]", text))
    return odd > max(30, len(text) // 200)


# ---------- questions ----------

_Q = re.compile(r"(?m)^\s*Câu hỏi\s*(\d+(?:\.\d+)?)\s*(?:\(\s*(\d+)\s*\))?\s*:?")
_COMPANY = re.compile(r"(?m)^\s*(?:\d+\s*\.\s+)?((?:VPĐD|VĂN PHÒNG|CÔNG TY|CTY|CHI NHÁNH|HỘ KINH DOANH|HTX|HỢP TÁC XÃ|NGÂN HÀNG|"
                      r"TRƯỜNG|BỆNH VIỆN|HIỆP HỘI|HỘI|TẬP ĐOÀN|TỔNG CÔNG TY|DOANH NGHIỆP|CƠ SỞ|PHÒNG KHÁM|NHÀ THUỐC|"
                      r"TRUNG TÂM|VIỆN|BAN QUẢN LÝ|ÔNG|BÀ)[^\n]{2,160})")
_MST = re.compile(r"MST\s*:?\s*([\d\s-]{9,16})")
_ITPC_SAYS = re.compile(r"trả lời của\s+([^\n:]{3,90}?)\s+tại\s+Hội\s+nghị")
_AGENCY = re.compile(r"(?m)^\s*([^\n:.;]{3,120}?)\s+trả lời(?:\s+tại\s+Hội\s+nghị)?\s*[:,.]?")
_LAW = re.compile(r"\b(Luật|Bộ luật|Nghị định|Thông tư liên tịch|Thông tư|Nghị quyết|Quyết định|Kế hoạch|Công văn|Chỉ thị)"
                  r"\s+(?:số\s+)?(\d+[\w.]*/\d{4}/[A-ZĐ][\wĐ-]*|\d+/[A-ZĐ][\wĐ-]+)")
_LAW_NAMED = re.compile(r"\b(Luật|Bộ luật)\s+((?:[A-ZĐÀ-Ỹ][\wà-ỹ]*\s?){1,6})(?:số|năm|\(|,|\s)", re.U)
_JUNK_AGENCY = re.compile(r"^(?:đã|được|cần|sẽ|đề nghị|chưa|và|để|việc|sau khi|kiến nghị|kính|rất mong|mong)\b", re.I)


def _law_list(text):
    flat = re.sub(r"\s+", " ", text)
    # A footnote number can stick to the issuer code ("56/2024/TT-NHNN3"): drop it.
    laws = [f"{k} {re.sub(r'(?<=[A-ZĐ])[0-9]+$', '', n)}" for k, n in _LAW.findall(flat)]
    return list(dict.fromkeys(laws))


def _agency(answer_head):
    """Agency name and where its answer starts (the line that names it)."""
    for m in _AGENCY.finditer(answer_head):
        i = _ITPC_SAYS.search(answer_head[m.start():m.end() + 80])
        if i:  # "ITPC tổng hợp câu trả lời của Sở Nội vụ tại Hội nghị:"
            return re.sub(r"\s+", " ", i.group(1)).strip(), m.start()
        a = re.sub(r"\s+", " ", m.group(1)).strip(" -–*•")
        if 3 <= len(a) <= 90 and not _JUNK_AGENCY.search(a) and a[:1].isupper():
            a = re.sub(r"Thành phố Hồ Chí Minh$", "Thành phố", a)
            if a.startswith("Sở "):  # "Sở Y tế Thành phố" and "Sở Y tế" are the same agency
                a = re.sub(r"\s+(?:Thành phố|TP\.?\s?HCM|TP)$", "", a)
                a = a[:3] + a[3:4] + a[4:].lower() if a[3:].istitle() else a
            return a, m.start()
    return "", -1


def parse_questions(text):
    """Split a "Phụ lục 1" text into questions. Each question: no, company, mst, question, agency, answer, laws.
    Layout: "1. CÔNG TY ... / MST: ... / Địa chỉ: ... / Câu hỏi 1.1 (1): <question> / <Agency> trả lời: <answer>"."""
    text = re.sub(r"\n<<<PAGE \d+>>>\n\s*\d{1,3}\s*\n", "\n", text)  # page breaks and page numbers
    text = re.sub(r"<<<PAGE \d+>>>", "", text)
    # A company header is followed by its MST within a few lines (this keeps "Công ty ..." inside answers out).
    companies = [(m.start(), re.sub(r"\s+", " ", m.group(1)).strip()) for m in _COMPANY.finditer(text)
                 if "MST" in text[m.end():m.end() + 250]]
    qs = list(_Q.finditer(text))
    out = []
    for i, m in enumerate(qs):
        end = qs[i + 1].start() if i + 1 < len(qs) else len(text)
        chunk = text[m.end():end]
        # The next company header belongs to the next question, not this answer.
        nxt_co = [p for p, _ in companies if m.end() < p < end]
        if nxt_co:
            chunk = text[m.end():nxt_co[0]]
        co_pos = [(p, n) for p, n in companies if p < m.start()]
        company = co_pos[-1][1] if co_pos else ""
        mst = ""
        if co_pos:
            mm = _MST.search(text[co_pos[-1][0]:m.start()])
            mst = re.sub(r"\D", "", mm.group(1)) if mm else ""
        agency, split = _agency(chunk)
        if agency:
            q, ans = chunk[:split], chunk[split:]
        else:
            q, ans = chunk, ""
        out.append({"no": m.group(2) or str(i + 1), "ref": m.group(1), "company": company, "mst": mst,
                    "question": re.sub(r"\s+", " ", q).strip(), "agency": agency,
                    "answer": re.sub(r"\s+", " ", ans).strip(), "laws": _law_list(chunk)})
    return out


def _short(s, n):
    s = s.strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " …"


# ---------- run ----------

def _load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {"posts": {}}


def run(cfg, state_path, files_dir, log=print):
    """One pass: notice list → new posts → new files → questions. Returns the report (also kept in state)."""
    cfg = cfg or {}
    pdf_py = str(Path(cfg.get("pdf_python") or DEFAULT_PDF_PY).expanduser())
    state = _load(state_path)
    files_dir = Path(files_dir)
    files_dir.mkdir(parents=True, exist_ok=True)
    problems, new_posts, new_files = [], [], []
    html = fetch(cfg.get("list_url", LIST_URL), timeout=60, retries=2).decode("utf-8", "replace")
    listed = parse_list(html)
    for p in listed:
        old = state["posts"].get(p["id"])
        if old:
            old.update({k: v for k, v in p.items() if v})  # a date may appear later
            continue
        state["posts"][p["id"]] = dict(p, first_seen=date.today().isoformat(), files=[], forms=[], text="", read=False)
        new_posts.append(p["id"])
    for pid, post in sorted(state["posts"].items(), key=lambda kv: -int(kv[0])):
        if not post.get("read"):
            try:
                n = parse_notice(fetch(NOTICE_URL.format(pid), timeout=60).decode("utf-8", "replace"))
            except FetchError as e:
                problems.append(f"post {pid}: {e}")
                continue
            entries = [{"id": f, "name": "", "folder": ""} for f in n["files"]]
            for fo in n["folders"]:
                try:
                    entries += [{"id": f, "name": nm, "folder": fo} for f, nm in drive_folder(fo)]
                except FetchError as e:
                    problems.append(f"post {pid} folder {fo}: {e}")
            known = {f["id"] for f in post["files"]}
            post["files"] += [dict(e, status="new") for e in entries if e["id"] not in known]
            post.update(forms=n["forms"], text=n["text"] if post["kind"] in ("invite", "other") else "",
                        folders=n["folders"], read=True)
        for f in post["files"]:
            if f["status"] in ("ok", "garbled", "not pdf"):
                continue
            if re.search(r"\.(?:jpe?g|png|gif|docx?|xlsx?|pptx?|zip|rar|mp4)$", f.get("name", ""), re.I):
                f["status"] = "not pdf"  # images (QR codes), Office files: link kept in the note, not read
                continue
            pdf = files_dir / f"{pid}-{f['id']}.pdf"
            try:
                kind, size = download(f["id"], pdf)
                if kind != "pdf":
                    f.update(status="not pdf", size=size)
                    continue
                pages = pdf_text(pdf, pdf.with_suffix(".txt"), pdf_py)
                text = pdf.with_suffix(".txt").read_text(encoding="utf-8")
                f.update(pages=pages, size=size, retrieved=datetime.now(VN).isoformat(timespec="minutes"))
                if garbled(text):
                    f.update(status="garbled", questions=0)
                    problems.append(f"post {pid} file {f['id']}: broken font in the PDF, text unreadable (needs OCR)")
                    continue
                f["status"] = "ok"
                new_files.append(f"{pid}-{f['id']}")
            except (FetchError, RuntimeError, subprocess.TimeoutExpired, OSError) as e:
                f["status"] = "failed"
                f["error"] = f"{type(e).__name__}: {e}"[:200]
                problems.append(f"post {pid} file {f['id']}: {f['error']}")
    # Split every read file into questions again (local, cheap), so a parser fix reaches old files too.
    # Q&A appendices ("Phụ lục 1") also sit inside "Tài liệu trao đổi" posts, so every PDF is tried.
    for pid, post in state["posts"].items():
        for f in post["files"]:
            txt = files_dir / f"{pid}-{f['id']}.txt"
            if f["status"] == "ok" and txt.exists():
                qs = parse_questions(txt.read_text(encoding="utf-8"))
                (files_dir / f"{pid}-{f['id']}.questions.json").write_text(
                    json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
                f["questions"] = len(qs)
    state.update(updated=datetime.now(VN).isoformat(timespec="minutes"), problems=problems)
    Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Business dialogue: {len(listed)} posts listed, {len(new_posts)} new, {len(new_files)} files read; "
        f"{len(problems)} problems")
    return {"state": state, "new_posts": new_posts, "new_files": new_files, "problems": problems,
            "files_dir": str(files_dir)}


# ---------- notes ----------

def _sessions(state, files_dir):
    """Group posts by conference (topic + dialogue date)."""
    groups = {}
    for pid, p in state["posts"].items():
        key = (p.get("dialogue_date") or "", p["topic"].lower())
        g = groups.setdefault(key, {"date": p.get("dialogue_date"), "topic": p["topic"], "posts": [], "questions": []})
        g["posts"].append(p)
        for f in p.get("files", []):
            qf = Path(files_dir) / f"{pid}-{f['id']}.questions.json"
            if f.get("status") == "ok" and qf.exists():
                g["questions"] += json.loads(qf.read_text(encoding="utf-8"))
    return sorted(groups.values(), key=lambda g: g["date"] or "", reverse=True)


def slug(g):
    t = g["topic"].lower()
    for a, b in (("đ", "d"),):
        t = t.replace(a, b)
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return f"{g['date'] or 'undated'}-" + re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:50]


_KIND = {"qa": "Hỏi - đáp (Phụ lục 1)", "invite": "Thư mời", "material": "Tài liệu trao đổi", "other": "Thông báo"}


def _drive_link(f):
    return f"https://drive.google.com/file/d/{f['id']}/view"


def render_session(g):
    qs = g["questions"]
    lines = ["---", "type: resource", "tags: [hcmc-dialogue, vn-desk, official-answer]", "source: doithoaidn.hochiminhcity.gov.vn (ITPC)",
             f"dialogue_date: {g['date'] or 'unknown'}", f"updated: {date.today().isoformat()}", "---", "",
             f"# Đối thoại DN - Chính quyền TP.HCM: {g['topic']} ({g['date'] or 'chưa rõ ngày'})", "",
             "Auto-written by News Radar (`radar/doithoai.py`); do not edit by hand, it is replaced on every run. "
             "Answers are the agency's own words at the conference: official guidance, not a ruling. Check the cited text is "
             "still in force before using it for a client (V/U).", "", "## Posts and files", ""]
    for p in sorted(g["posts"], key=lambda p: p["id"]):
        lines.append(f"- {_KIND[p['kind']]}: [{p['title']}]({p['link']}) · posted {p.get('posted') or '?'}")
        for f in p.get("files", []):
            st = {"ok": f"read, {f.get('pages', '?')} pages, {f.get('questions', 0)} questions", "garbled": "broken font, needs OCR",
                  "failed": f"not read yet ({f.get('error', '')[:60]})", "not pdf": "not a PDF", "new": "not read yet"}[f["status"]]
            lines.append(f"  - 📄 [{f.get('name') or 'Drive file'}]({_drive_link(f)}) · {st}")
        for fo in p.get("folders", []):
            lines.append(f"  - 📁 [Drive folder](https://drive.google.com/drive/folders/{fo})")
        for fm in p.get("forms", []):
            lines.append(f"  - 📝 [Registration form]({fm})")
    if qs:
        ag = Counter(q["agency"] or "(not detected)" for q in qs)
        laws = Counter(l for q in qs for l in q["laws"])
        lines += ["", f"## In numbers: {len(qs)} questions", "", "| Answering agency | Questions |", "|---|---|"]
        lines += [f"| {a} | {n} |" for a, n in ag.most_common()]
        if laws:
            lines += ["", "**Most-cited texts:** " + "; ".join(f"{l} ({n})" for l, n in laws.most_common(12)), ""]
        lines += ["## Questions", "", "| # | Company (MST) | Question | Answered by | Answer (start) | Texts cited |", "|---|---|---|---|---|---|"]
        for q in qs:
            cell = lambda s: s.replace("|", "/")  # noqa: E731
            co = cell(_short(q["company"], 60)) + (f" ({q['mst']})" if q["mst"] else "")
            lines.append(f"| {q['no']} | {co} | {cell(_short(q['question'], 260))} | {cell(q['agency'])} | "
                         f"{cell(_short(q['answer'], 260))} | {cell('; '.join(q['laws'][:5]))} |")
    return "\n".join(lines) + "\n"


def render_index(state, sessions, synthesis_exists):
    today = date.today().isoformat()
    upcoming = [g for g in sessions if g["date"] and g["date"] >= today]
    total_q = sum(len(g["questions"]) for g in sessions)
    lines = ["---", "type: resource", "tags: [hcmc-dialogue, vn-desk, news-radar]", f"updated: {state.get('updated', today)[:10]}", "---", "",
             "# HCMC Business–Government Dialogue: archive", "",
             "Source: [Hệ thống Đối thoại Doanh nghiệp - Chính quyền TP.HCM](https://doithoaidn.hochiminhcity.gov.vn/) "
             "(ITPC, under the HCMC People's Committee; official, tier A). News Radar reads the "
             "[notice list](https://doithoaidn.hochiminhcity.gov.vn/index.php/noidung/thongbao) every run, downloads each "
             "Q&A PDF and splits it into questions. Run alone: `./run.sh dialogue` in `news-radar/`.", "",
             f"**{len(sessions)} conferences · {total_q} questions read.**"
             + (" Cross-session synthesis: [[synthesis]]." if synthesis_exists else ""), ""]
    if upcoming:
        lines += ["## Upcoming", ""]
        for g in upcoming:
            forms = [fm for p in g["posts"] for fm in p.get("forms", [])]
            lines.append(f"- **{g['date']}** {g['topic']}" + (f" · [register]({forms[0]})" if forms else ""))
        lines.append("")
    lines += ["## Conferences", "", "| Date | Topic | Posts | Questions | Note |", "|---|---|---|---|---|"]
    for g in sessions:
        kinds = ", ".join(sorted({_KIND[p["kind"]].split(" (")[0] for p in g["posts"]}))
        lines.append(f"| {g['date'] or '?'} | {g['topic']} | {kinds} | {len(g['questions']) or '–'} | [[sessions/{slug(g)}]] |")
    probs = state.get("problems") or []
    if probs:
        lines += ["", "## Not read on the last run (tried again next run)", ""] + [f"- {p}" for p in probs]
    return "\n".join(lines) + "\n"


def write_notes(rep, out_dir):
    out_dir = Path(out_dir)
    (out_dir / "sessions").mkdir(parents=True, exist_ok=True)
    sessions = _sessions(rep["state"], rep["files_dir"])
    for g in sessions:
        (out_dir / "sessions" / f"{slug(g)}.md").write_text(render_session(g), encoding="utf-8")
    (out_dir / "README.md").write_text(
        render_index(rep["state"], sessions, (out_dir / "synthesis.md").exists()), encoding="utf-8")
    return out_dir / "README.md", sessions
