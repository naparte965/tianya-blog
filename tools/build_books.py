"""Build the reader's versioned text, page anchors, and image assets from the source PDFs."""

import argparse
import json
import re
import statistics
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf as pdf


SITE = Path(__file__).resolve().parents[1]
ASSETS = SITE / "assets"
SOURCES = SITE.parent / "e-book"
CHUNK_PAGES = 20
SEARCH_INDEX_PAGES = 2000
BOOKS = [
    ("001-full", "楼市", "kkndme", 5),
    ("001-author", "楼市", "kkndme", 6),
    ("002", "楼市", "", 2),
    ("003", "楼市", "", 2),
    ("004", "社会观察", "大鹏金翅明王", 2),
    ("005", "楼市", "北望帝都", 2),
    ("006-full", "楼市", "孤独的思想", 1),
    ("006-author", "楼市", "孤独的思想", 1),
    ("007", "生活见闻", "骑白马的农民", 2),
    ("008-full", "楼市", "孤独的思想", 1),
    ("008-author", "楼市", "孤独的思想", 1),
    ("009", "经济金融", "第三元", 2),
    ("010", "楼市", "海宁的马甲", 2),
    ("011", "经济金融", "海宁", 1),
    ("013", "传统文化", "大江宁静", 2),
    ("014", "经济金融", "flp713", 2),
    ("016", "经济金融", "flp713", 2),
    ("021-author", "社会观察", "大鹏金翅明王", 2),
    ("024", "小说", "儿东水寿", 2),
    ("025", "经济金融", "海思", 1),
    ("026", "小说", "老夜", 2),
    ("029", "小说", "佩伭", 2),
    ("033", "传统文化", "四书五经丶", 2),
    ("034-full", "楼市", "孤独的思想", 2),
    ("035", "楼市", "不炒不热闹", 2),
    ("036", "经济金融", "80后60岁走遍全球", 2),
    ("037", "楼市", "mini_hostess", 1),
    ("038", "楼市", "经济分析终结者", 1),
    ("039", "楼市", "茶香竹韵", 1),
    ("040", "楼市", "鹏程蛇口", 1),
    ("041", "楼市", "爱死小肥羊", 1),
    ("042", "经济金融", "exposurejingdong", 2),
    ("043", "社会观察", "大文豪曼因斯坦", 2),
    ("044", "楼市", "看西山的子房", 2),
    ("045", "楼市", "光脚穿草鞋", 1),
    ("046", "楼市", "海男的故事", 1),
    ("047", "职业发展", "鸟树下睡懒觉的猪", 1),
    ("048", "楼市", "小恶魔兰尼特斯", 1),
    ("049", "社会观察", "小鉴定师大宝", 1),
    ("050", "楼市", "晋朝人", 1),
    ("051", "社会观察", "野牛先生", 1),
    ("052", "楼市", "loujinjing", 1),
    ("053", "职业发展", "金乐福", 1),
    ("055-predictions", "经济金融", "江南季子2016", 1),
    ("055-fed", "经济金融", "", 1),
    ("057", "经济金融", "大江宁静", 1),
    ("058", "社会观察", "系统方法论", 1),
    ("059", "楼市", "恶趣味之奴", 1),
    ("060", "经济金融", "邹艺湘", 1),
    ("061", "经济金融", "邹艺湘", 1),
    ("062", "楼市", "winnerby", 1),
    ("063", "经济金融", "疑议", 1),
    ("064", "经济金融", "peterwind_PhDing", 1),
    ("065", "社会观察", "九一隐士", 1),
    ("066", "社会观察", "北京毛毛", 1),
    ("067", "经济金融", "将进雪", 1),
    ("068", "历史地缘", "关外李员外", 1),
    ("069", "楼市", "熊鞍", 1),
    ("070", "经济金融", "战略定力", 1),
    ("071", "经济金融", "xiaozhu909", 1),
    ("072", "经济金融", "大江宁静", 1),
    ("073", "经济金融", "老江南", 1),
    ("074", "楼市", "没有思考能力", 1),
    ("075", "历史地缘", "温骏轩", 1),
    ("076", "历史地缘", "flp713", 1),
    ("077", "经济金融", "南侠1987", 1),
    ("078", "社会观察", "大江宁静", 1),
    ("079", "传统文化", "大雨小水", 1),
    ("080", "楼市", "房奴十年", 1),
    ("081", "社会观察", "有骨难画", 1),
    ("082", "楼市", "招招是道", 1),
    ("083", "楼市", "胜友如云_1980", 1),
    ("084", "经济金融", "yyttff1981", 1),
    ("085", "历史地缘", "不要二分法", 1),
    ("086", "经济金融", "高级工程狮A", 1),
    ("087", "经济金融", "辉煌的泡沫", 1),
    ("088", "楼市", "dindindanglaile", 1),
    ("089", "楼市", "老农去哪了", 1),
    ("090", "经济金融", "waxz1314", 1),
    ("091", "楼市", "财富中国Z", 1),
    ("093", "社会观察", "大江宁静", 1),
    ("094", "社会观察", "而立中大", 1),
    ("095", "社会观察", "屠龙有术", 1),
    ("096", "经济金融", "xiaozhu909", 1),
    ("097", "传统文化", "乾鹿丰", 1),
    ("098", "楼市", "南铀", 1),
    ("099", "楼市", "不炒不热闹", 1),
    ("100-brexit", "历史地缘", "轩辕吴用", 1),
    ("100-property", "楼市", "66端午88", 1),
    ("101", "社会观察", "Ti69X", 1),
    ("102-bull", "经济金融", "kulese", 2),
    ("102-wealth", "经济金融", "周末花开", 1),
    ("103", "历史地缘", "谁是谁非任评说", 1),
    ("104-nos", "历史地缘", "文盲来上课", 1),
    ("104-main", "历史地缘", "文盲来上课", 1),
    ("105-ocean", "历史地缘", "俞天任", 1),
    ("105-property", "楼市", "海男的故事", 2),
    ("106", "楼市", "", 7),
    ("108", "楼市", "笑沧海2018", 1),
    ("109", "历史地缘", "关河五十州", 1),
    ("110", "小说", "匪夷V", 1),
    ("111", "历史地缘", "上医治国1984", 1),
    ("112", "小说", "合欢教主", 1),
    ("113", "小说", "古潼", 1),
    ("114", "社会观察", "我就是ladisai", 1),
    ("115", "历史地缘", "剑气豪情", 1),
    ("116", "历史地缘", "作会上网的老农", 1),
    ("117", "小说", "我是骗子他祖宗", 1),
    ("118", "经济金融", "flp713", 1),
    ("119", "小说", "鲁班尺", 1),
]
TITLE = re.compile(r"^(\d{3})-(?:【(完整版|楼主版)】)?")
END_EDITION = re.compile(r"（(完整版|楼主版)）$")
SOURCE_IDS = {
    "055-2018年底-2022年十大经济预言-江南季子2016.pdf": "055-predictions",
    "055-中国会跟随美联储加息吗？.pdf": "055-fed",
    "100-我月初预测的英国退欧已经成真，其他结论也将一一兑现，敬请关注.pdf": "100-brexit",
    "100-房地产投资依然无忧，逆向思维让你找到真实.pdf": "100-property",
    "102-戏说牛市合适崩盘.pdf": "102-bull",
    "102-没有永远的造富奇迹.pdf": "102-wealth",
    "104-一贴扫尽天涯谬论：当今中国的前世今生（正名帖）-文盲来上课-无s.pdf": "104-nos",
    "104-一贴扫尽天涯谬论：当今中国的前世今生（正名帖）-文盲来上课.pdf": "104-main",
    "105-浩瀚的大洋是赌场-俞天任.pdf": "105-ocean",
    "105-现在房产投资绝对是个技术活-海男的故事.pdf": "105-property",
}
SOURCE_EDITIONS = {"104-nos": "无s版", "104-main": "同名版"}
TITLES = {
    "011": "经济大周期：踩准节拍再投资",
    "025": "金融幻象",
    "026": "五大贼王：天下贼术，皆出五行！",
    "033": "用我30年的经历，为你揭开周易的神秘！",
    "053": "互联网裁员大潮将起：离开的不只是马云，可能还有你",
    "064": "《空》：以期货实盘交易讲解什么是“道”——一生二，二生三，三生万物",
    "071": "商业筹码狙击战：中国商企密谋与诡道竞争（独家首发）",
    "096": "商业筹码狙击战：中国商企密谋与诡道竞争（独家首发）",
    "101": "未来世界政治经济科技趋势：权力交替的幕后秘密",
    "108": "写在2019年房价大幅上涨之前！",
    "114": "放眼2023—2024，慢慢写我的见闻",
}
LEADER = re.compile(r"\s*[.．…·]{3,}\s*\d+\s*$")
CHAPTER = re.compile(r"^第[〇零一二三四五六七八九十百千万两\d]+[章节部卷篇](?:\s*[^。！？]{0,44})$")
NUMBERED = re.compile(r"^[（(]?[一二三四五六七八九十\d]{1,4}(?:[、）)]|[.．](?!\d))\s*")
DAY = r"\d{4}-\d{2}-\d{2}"
TIME = r"[ T]\d{1,2}:\d{2}(?::\d{2})?"
DATE = DAY + TIME
BULLET = re.compile(rf"^[•●·]\s*(.+?)\s*({DATE})\s*$")
FLOOR = re.compile(rf"^\[\s*(\d+)\s*楼\s*\]\s*\[(.+?)\]\s*(\[楼主\]\s*)?\[({DATE})\](?:\s*\[\d+\])?\s*$")
AUTHOR = re.compile(rf"^(?:作者|楼主)[:：]\s*(.+?)\s*(?:日期|时间)[:：]\s*({DAY}(?:{TIME})?)\s*$")
PROMOTION = re.compile(r"加\s*[vV]\s*信\s*\d+\s*[,，]\s*获取更多优质资源推荐")
RULER = re.compile(r"^[-─—_]{15,}$")
RADICALS = {cp: unicodedata.normalize("NFKC", chr(cp)) for cp in range(0x2E80, 0x2FE0)}
RADICALS.update({0xFFFD: "�", 0x200B: None, 0xFEFF: None, 0x00AD: None})


@dataclass
class Line:
    text: str
    box: tuple
    size: float
    indent: float


def key(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold()


def relative(path):
    return path.relative_to(SITE).as_posix()


def write_js(path, statement, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    path.write_text(statement + content.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + ");\n",
                    encoding="utf-8")


def read_catalog(path):
    statement = path.read_text(encoding="utf-8").strip()
    prefix = "window.TianyaCatalog = ("
    if not statement.startswith(prefix) or not statement.endswith(");"):
        raise ValueError(f"Invalid catalog: {path}")
    return json.loads(statement[len(prefix):-2])


def write_catalog(path, entries):
    staged = path.with_suffix(".next")
    write_js(staged, "window.TianyaCatalog = (", entries)
    staged.replace(path)


def book_metadata(path, ident, category, author, start):
    title_match = TITLE.match(path.stem)
    title = path.stem[title_match.end():].strip()
    suffix = END_EDITION.search(title)
    edition = title_match[2] or (suffix[1] if suffix else "")
    default_id = title_match[1] + {"完整版": "-full", "楼主版": "-author", "": ""}[edition]
    expected = SOURCE_IDS.get(path.name, default_id)
    if expected != ident:
        raise ValueError(f"Unexpected source order: {path.name}")
    if suffix:
        title = title[:suffix.start()]
    if ident == "104-nos":
        title = title.removesuffix("-无s")
    title = title.strip(" -_")
    if author:
        title = title.removesuffix(f"-{author}").strip()
    if ident == "005":
        title = title.removeprefix("北望帝都-")
    return {"id": ident, "number": title_match[1], "title": TITLES.get(ident, title),
            "edition": SOURCE_EDITIONS.get(ident, edition), "category": category, "author": author,
            "source": path.name, "start": start}


def extract_lines(page):
    """Read text and physical line breaks; discard only known marginal overlays."""
    lines = []
    boxes = page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)
    for block in boxes["blocks"]:
        for row in block.get("lines", ()):
            spans = sorted(row["spans"], key=lambda s: s["bbox"][0])
            raw = "".join(s["text"] for s in spans).translate(RADICALS)
            text = re.sub(r"[ \t\u3000]+", " ", raw.strip())
            if not text or not spans:
                continue
            x, y, x1, y1 = row["bbox"]
            w, h = page.rect.width, page.rect.height
            if y < h * .07 and re.fullmatch(r"更多VIP资料下载\s+https?://ziliaoba\.github\.io/?", text):
                continue
            if y > h * .93 and re.fullmatch(r"普通人2w到2kw的逆袭之路\s+https?://buybitcoin\.baby/zh/?", text):
                continue
            if y > h * .9 and PROMOTION.fullmatch(text):
                continue
            if y > h * .9 and w * .44 < x < w * .55 and text.isdecimal() and len(text) < 6:
                continue
            size = max(s["size"] for s in spans)
            leading = raw[:len(raw) - len(raw.lstrip())]
            indent = sum(size if c == "\u3000" else size * .27 for c in leading)
            lines.append(Line(text, row["bbox"], size, indent))
    lines.sort(key=lambda line: (round(line.box[1] / 3), line.box[0]))
    joined = []
    for line in lines:
        if joined:
            prev = joined[-1]
            x, y, x1, y1 = line.box
            a, b, c, d = prev.box
            if (abs(y1 - d) < max(line.size, prev.size) * .45 and
                    abs(y - b) < max(line.size, prev.size) * .7 and
                    c - 13 <= x <= c + max(line.size, prev.size) * 1.3):
                prev.text = glue(prev.text, line.text)
                prev.box = (a, min(b, y), max(c, x1), max(d, y1))
                continue
            if key(prev.text) == key(line.text) and abs(a - x) < 3 and abs(b - y) < 3:
                continue
        joined.append(line)
    return joined


def glue(left, right):
    gap = " " if re.search(r"[A-Za-z0-9]$", left) and re.match(r"[A-Za-z0-9]", right) else ""
    return left + gap + right


def layout(lines, page):
    long = [ln for ln in lines if len(ln.text) >= 19 and ln.box[1] < page.rect.height * .96]
    left = min((ln.box[0] for ln in long), default=page.rect.width * .15)
    edges = sorted(ln.box[2] for ln in long)
    right = edges[int((len(edges) - 1) * .78)] if len(edges) >= 3 else page.rect.width * .85
    hops = [b.box[1] - a.box[1] for a, b in zip(lines, lines[1:])
            if a.size * .85 < b.box[1] - a.box[1] < a.size * 3]
    step = statistics.median(hops) if hops else 22
    return left, right, step


def is_full(line, right):
    return line.box[2] >= right - line.size * .8


def marker(text):
    if match := FLOOR.match(text):
        floor, author, owner, date = match.groups()
        return {"author": author, "date": date, "floor": int(floor), "owner": bool(owner)}
    if match := BULLET.match(text) or AUTHOR.match(text):
        author, date = match.groups()
        return {"author": author, "date": date}
    return None


def artwork(page, book, *, clip=None):
    folder = ASSETS / "media" / book
    folder.mkdir(parents=True, exist_ok=True)
    suffix = "figure" if clip else "page"
    path = folder / f"{page.number + 1:04d}-{suffix}.jpg"
    pix = page.get_pixmap(matrix=pdf.Matrix(1.75, 1.75), clip=clip, alpha=False, annots=False)
    path.write_bytes(pix.tobytes("jpeg", jpg_quality=87))
    return {"src": relative(path), "w": pix.width, "h": pix.height}


def page_images(page, lines):
    """Keep trustworthy single figures inline; preserve the page when placement is ambiguous."""
    images = []
    for item in page.get_image_info():
        area = pdf.Rect(item["bbox"]) & page.rect
        if not area.is_empty:
            images.append(area)
    if not images:
        return None, False
    significant = [bb for bb in images if bb.width >= 28 and bb.height >= 24]
    if len(images) != 1 or not significant:
        return None, True
    bb = significant[0]
    overlaps = [pdf.Rect(line.box) & bb for line in lines]
    if any(not region.is_empty and region.width * region.height > 5 for region in overlaps):
        return None, True
    if bb.width * bb.height > page.rect.width * page.rect.height * .62:
        return None, True
    return bb, False


def original_contents(doc):
    """Read real PDF link destinations rather than trusting printed page numbers."""
    result = []
    for page in doc.pages(0, min(len(doc), 8)):
        links = [link for link in page.get_links() if link.get("page", -1) > page.number]
        if len(links) < 3:
            continue
        lines = extract_lines(page)
        for link in links:
            region = link["from"]
            labels = [ln.text for ln in lines if region.contains(pdf.Point(
                ln.box[0] + 2, (ln.box[1] + ln.box[3]) / 2))]
            if not labels:
                continue
            label = LEADER.sub("", " ".join(labels)).strip().lstrip("/")
            if re.search(r"[.．…]{4}", label):
                label = re.split(r"[.．…]{4,}", label, maxsplit=1)[0].strip()
            if 1 < len(label) < 90:
                result.append({"title": label, "page": link["page"] + 1, "source": page.number + 1})
    return list({(item["title"], item["page"]): item for item in result}.values())


def parse_page(page, book, linked, contents_pages):
    p = page.number + 1
    lines = extract_lines(page)
    figure, fallback = page_images(page, lines)
    # Hexagram diagrams are laid out with text glyphs; reflow would lose the relationships.
    text_diagram = book == "033" and sum("▅" in line.text for line in lines) >= 3
    if fallback or not lines or text_diagram:
        return [{"k": "page", "p": p, "reason": "版式复杂" if lines else "原页图像",
                 "search": "\n".join(ln.text for ln in lines), **artwork(page, book)}], None, None
    left, right, step = layout(lines, page)
    parts = []
    types = Counter(round(ln.size * 2) / 2 for ln in lines if len(ln.text) >= 11)
    body_size = types.most_common(1)[0][0] if types else lines[0].size
    toc = linked.get(p, ())
    candidates = [(ln.box[1], ln) for ln in lines]
    if figure is not None:
        candidates.append((figure.y0, None))
    candidates.sort(key=lambda item: item[0])
    prev = None
    first = None
    for _, line in candidates:
        if line is None:
            parts.append({"k": "figure", "p": p, **artwork(page, book, clip=figure)})
            prev = None
            continue
        text = line.text
        if RULER.match(text) and book.startswith(("006", "008", "034")):
            continue
        if first is None:
            first = line
        meta = marker(text)
        is_heading = (
            any(key(label) == key(text) or (len(text) > 7 and key(label).startswith(key(text))
                                             and line.size > body_size * 1.18) for label in toc)
            or bool(CHAPTER.fullmatch(text))
            or (book == "003" and bool(re.fullmatch(r"【[^【】。！？]{1,22}】", text)))
        )
        kind = "meta" if meta else "h" if is_heading else "p"
        if p in contents_pages:
            kind = "p"
        if (kind == "p" and prev and parts[-1]["k"] == "h" and
                abs(line.size - prev.size) < 1 and line.box[1] - prev.box[1] < step * 1.4 and
                any(key(label).startswith(key(parts[-1]["t"]) + key(text)) for label in toc)):
            parts[-1]["t"] = glue(parts[-1]["t"], text)
        elif (kind == "p" and p not in contents_pages and prev and parts[-1]["k"] == "p" and
                not NUMBERED.match(text) and line.box[0] + line.indent < left + line.size * .9 and
                abs(line.size - prev.size) < max(1.5, .23 * prev.size) and
                line.box[1] - prev.box[1] < step * 1.48 and is_full(prev, right)):
            parts[-1]["t"] = glue(parts[-1]["t"], text)
        elif kind == "meta" and p not in contents_pages:
            parts.append({"k": "meta", "p": p, "t": text, **meta})
        else:
            parts.append({"k": kind, "p": p, "t": text})
        prev = line
    if not parts:
        return [{"k": "page", "p": p, "reason": "原页图像", "search": "",
                 **artwork(page, book)}], None, None
    first_ok = (first is not None and p not in contents_pages and parts[0]["k"] == "p"
                and first.box[1] < page.rect.height * .25
                and first.box[0] + first.indent < left + first.size * .9
                and not NUMBERED.match(first.text))
    last_ok = (prev is not None and p not in contents_pages and parts[-1]["k"] == "p"
               and prev.box[1] > page.rect.height * .65 and is_full(prev, right)
               and not re.search(r"[。！？…?!；;][”’」】）)]*$", prev.text))
    return parts, first if first_ok else None, prev if last_ok else None


def group_replies(parts, author_parts):
    """Use explicit post markers; in paired editions use the author's text to bound inline replies."""
    author_starts = {key(b["t"])[:24] for b in author_parts if b["k"] == "p" and len(key(b["t"])) >= 12}
    output = []
    i = 0
    while i < len(parts):
        current = parts[i]
        if current["k"] != "meta":
            output.append(current)
            i += 1
            continue
        j = i + 1
        if "floor" in current:
            while j < len(parts) and parts[j]["k"] in ("p", "figure"):
                j += 1
        elif j < len(parts) and author_starts:
            while j < min(i + 7, len(parts)) and parts[j]["k"] == "p":
                if key(parts[j]["t"])[:24] in author_starts:
                    break
                j += 1
            if j == min(i + 7, len(parts)) or (j < len(parts) and parts[j]["k"] != "p"):
                j = i + 1
        if j == i + 1 and j < len(parts) and parts[j]["k"] == "p" and (
                parts[j]["t"].startswith(("评论 ", "评论：", "评论:")) or "floor" in current):
            j += 1
        if j > i + 1:
            current["k"] = "reply"
            current["body"] = parts[i + 1:j]
            current["e"] = current["body"][-1].get("e", current["body"][-1]["p"])
        output.append(current)
        i = j
    return output


def read_book(path, version_id):
    doc = pdf.open(path)
    toc = original_contents(doc)
    linked = {}
    for item in toc:
        linked.setdefault(item["page"], []).append(item["title"])
    contents_pages = {item["source"] for item in toc}
    blocks = []
    prev = None
    for page in doc:
        parts, first, last = parse_page(page, version_id, linked, contents_pages)
        if (prev and first and blocks and blocks[-1]["k"] == "p" and
                abs(prev.size - first.size) < 1.25 and abs(prev.box[0] - first.box[0]) < 12):
            previous = blocks[-1]
            previous["t"] = glue(previous["t"], parts[0]["t"])
            previous["e"] = parts[0]["p"]
            if not parts[1:]:
                parts = []
            else:
                parts = parts[1:]
        blocks.extend(parts)
        prev = last
    page_count = len(doc)
    doc.close()
    return blocks, toc, page_count


def write_search_index(book, blocks):
    """Keep long-book searches independent of the split reading files."""
    rows = []

    def visit(entries):
        for block in entries:
            text = block.get("search") or block.get("t")
            if text:
                rows.append([block["p"], block["id"], text])
            visit(block.get("body", ()))

    visit(blocks)
    path = ASSETS / "search" / f"{book}.js"
    write_js(path, f"window.Tianya.searchIndex({json.dumps(book)},", rows)
    return relative(path)


def write_book(book, blocks, toc, total):
    chunks = [[] for _ in range((total + CHUNK_PAGES - 1) // CHUNK_PAGES)]
    page_map = [None] * (total + 1)
    numbers = Counter()
    extra_headings = []
    for block in blocks:
        p = block["p"]
        c = (p - 1) // CHUNK_PAGES
        numbers[p] += 1
        block["id"] = f"p{p}-{numbers[p]}"
        chunks[c].append(block)
        for page in range(p, block.get("e", p) + 1):
            if page_map[page] is None:
                page_map[page] = [c, block["id"]]
        if block["k"] == "h":
            extra_headings.append({"title": block["t"], "page": p, "anchor": block["id"]})
        for i, child in enumerate(block.get("body", ())):
            child["id"] = f"{block['id']}-r{i + 1}"
            for page in range(child["p"], child.get("e", child["p"]) + 1):
                if page_map[page] == [c, block["id"]] and page > p:
                    page_map[page] = [c, child["id"]]
    assert all(page_map[1:]), (book, [i for i, v in enumerate(page_map[1:], 1) if v is None])
    for c, bucket in enumerate(chunks):
        for block in bucket:
            if block["k"] == "reply" and len(block.get("body", ())) > 35:
                # Preserve range navigation even when a long reply spans several original pages.
                for child in block["body"]:
                    page = child["p"]
                    if page != block["p"] and page_map[page] == [c, block["id"]]:
                        page_map[page] = [c, child["id"]]
        write_js(ASSETS / "books" / book / f"{c}.js", f"window.Tianya.chunk({json.dumps(book)},{c},", bucket)
    directory = []
    for item in toc:
        heading = next((h for h in extra_headings if h["page"] == item["page"] and
                        key(h["title"]) == key(item["title"])), None)
        directory.append({"title": item["title"], "page": item["page"],
                          "anchor": heading["anchor"] if heading else page_map[item["page"]][1]})
    if not directory:
        directory = extra_headings
    kinds = Counter(b["k"] for b in blocks)
    return {
        "pages": total, "chunkCount": len(chunks), "pageMap": page_map, "headings": directory,
        "counts": {"page": kinds["page"], "figure": kinds["figure"]},
        **({"searchIndex": write_search_index(book, blocks)} if total >= SEARCH_INDEX_PAGES else {}),
    }


def main():
    parser = argparse.ArgumentParser(description="Convert the library in filename order.")
    parser.add_argument("--from-file", type=int, default=1,
                        help="First 1-based source position to (re)build; keep earlier catalog entries.")
    args = parser.parse_args()
    paths = sorted(SOURCES.glob("*.pdf"))[:len(BOOKS)]
    if len(paths) != len(BOOKS) or not 1 <= args.from_file <= len(paths):
        parser.error(f"Expected {len(BOOKS)} sources; --from-file must be in 1–{len(BOOKS)}.")
    rows = [(path, book_metadata(path, *record)) for path, record in zip(paths, BOOKS)]
    offset = args.from_file - 1
    catalog_path = ASSETS / "catalog.js"
    catalog = read_catalog(catalog_path)[:offset] if offset else []
    if len(catalog) != offset or any((saved["id"], saved["source"]) != (meta["id"], meta["source"])
                                     for saved, (_, meta) in zip(catalog, rows)):
        parser.error("The saved catalog does not match the sources preceding --from-file.")
    extracted = {}
    sources = {meta["id"]: path for path, meta in rows}
    for path, meta in rows[offset:]:
        ident = meta["id"]
        blocks, toc, total = extracted.pop(ident) if ident in extracted else read_book(path, ident)
        owner_id = meta["number"] + "-author"
        owner = []
        if ident.endswith("-full") and owner_id in sources:
            extracted[owner_id] = read_book(sources[owner_id], owner_id)
            owner = extracted[owner_id][0]
        result = write_book(ident, group_replies(blocks, owner), toc, total)
        catalog.append({**meta, **result})
        print(f"{ident}: {total} pages / {len(result['headings'])} headings / "
              f"{result['counts']['page']} original pages / {result['counts']['figure']} figures", flush=True)
    write_catalog(catalog_path, catalog)


if __name__ == "__main__":
    main()
