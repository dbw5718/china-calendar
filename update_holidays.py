#!/usr/bin/env python3
"""从国务院政策文件库读取新一年的放假及调休安排。"""

import argparse
import json
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from generate_calendar import HOLIDAYS, ONE_DAY, UPDATE_DATA


SEARCH_URL = "https://sousuo.www.gov.cn/search-gov/data"
TITLE = re.compile(r"国务院办公厅关于(20\d{2})年(?:部分)?节假日安排的通知")
NOTICE_HOSTS = {"www.gov.cn", "app.www.gov.cn"}
HOLIDAY_KEYS = {
    "元旦": "new-year", "春节": "spring-festival", "清明节": "qingming",
    "劳动节": "labor-day", "端午节": "dragon-boat", "中秋节": "mid-autumn",
    "国庆节": "national-day",
}
SECTION = re.compile(r"(?:^|\n)[一二三四五六七]、([^:\n]+):")
FULL_DAY = r"(?:20\d{2}年)?\d{1,2}月\d{1,2}日"
END_DAY = rf"(?:{FULL_DAY}|\d{{1,2}}日)"
REST = re.compile(
    rf"(?P<start>{FULL_DAY})(?:(?:至|到|—|-)(?P<end>{END_DAY}))?"
    r"放假(?:调休)?(?:,共(?P<count>[0-9]+)天)?(?P<weekend>,与周末连休)?[。;]"
)
WORK = re.compile(rf"(?P<days>{FULL_DAY}(?:[、,和及]{END_DAY})*)上班[。;]")


class NoticeText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.ignored = None

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.ignored = tag
        elif tag in {"p", "br", "h1", "h2", "div", "li"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == self.ignored:
            self.ignored = None
        elif tag in {"p", "h1", "h2", "div", "li"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)


def fetch(url, hosts):
    def validate(value):
        parts = urlsplit(value)
        if parts.scheme != "https" or parts.netloc not in hosts:
            raise ValueError(f"不支持的来源：{value}")

    validate(url)
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "ChinaCalendar/1.0"})
            with urlopen(request, timeout=20) as response:
                validate(response.url)
                return response.read().decode("utf-8-sig")
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def find_notices():
    params = urlencode({
        "q": "部分节假日安排的通知", "t": "zhengcelibrary",
        "searchfield": "title", "sort": "pubtime", "sortType": 1,
        "p": 0, "n": 20, "type": "gwyzcwjk",
    })
    results = json.loads(fetch(f"{SEARCH_URL}?{params}", {"sousuo.www.gov.cn"}))
    records = results["searchVO"]["catMap"]["gongwen"]["listVO"]
    notices = {}
    for record in records:
        title = unescape(re.sub(r"<[^>]+>", "", record["title"]))
        match = TITLE.fullmatch(re.sub(r"\s+", "", title))
        if match:
            notices.setdefault(int(match[1]), record["url"])
    if not notices:
        raise ValueError("政策文件库没有返回任何可识别的年度通知")
    return notices


def parse_day(value, year, month=None, previous_december=False):
    match = re.fullmatch(r"(?:(\d{4})年)?(?:(\d{1,2})月)?(\d{1,2})日", value)
    explicit_year, explicit_month, day = match.groups()
    month = int(explicit_month) if explicit_month else month
    if previous_december and month == 12 and not explicit_year:
        year -= 1
    return date(int(explicit_year) if explicit_year else year, month, int(day))


def parse_notice(html, expected_year=None):
    parser = NoticeText()
    parser.feed(html)
    lines = ["".join(part.split()) for part in unicodedata.normalize(
        "NFKC", "".join(parser.parts)).splitlines()]
    text = "\n".join(filter(None, lines))
    found = TITLE.search(text.replace("\n", ""))
    if not found or (expected_year is not None and int(found[1]) != expected_year):
        raise ValueError("通知标题或年份不匹配")
    year = int(found[1])
    sections = list(SECTION.finditer(text))
    holidays = []
    seen = set()
    occupied = set()
    workdays = set()
    for index, section in enumerate(sections):
        name = section[1]
        names = re.split(r"[、,和及]", name)
        if (not all(item in HOLIDAY_KEYS for item in names)
                or len(names) != len(set(names)) or seen.intersection(names)):
            raise ValueError(f"{year} 年通知包含无法识别或重复的项目：{name}")
        seen.update(names)
        following = sections[index + 1].start() if index + 1 < len(sections) else len(text)
        paragraphs = text[section.end():following].strip().splitlines()
        # 同一段内可同时包含放假和补班，下一段也可单独写补班。
        details = paragraphs[0]
        for paragraph in paragraphs[1:]:
            if not re.match(FULL_DAY, paragraph):
                break
            details += paragraph
        details = re.sub(r"\([^()]*\)", "", details)
        rest = REST.match(details)
        if not rest:
            raise ValueError(f"{year} 年{name}的放假起止日期无法识别")
        new_year = name == "元旦"
        start = parse_day(rest["start"], year, previous_december=new_year)
        end = start
        if rest["end"]:
            end = parse_day(rest["end"], year, start.month, previous_december=new_year)
        if rest["weekend"] and start == end:
            while (start - ONE_DAY).weekday() >= 5:
                start -= ONE_DAY
            while (end + ONE_DAY).weekday() >= 5:
                end += ONE_DAY
        duration = (end - start).days + 1
        if not 1 <= duration <= 16 or (rest["count"] and duration != int(rest["count"])):
            raise ValueError(f"{year} 年{name}的放假天数校验失败")

        work = []
        remainder = details[rest.end():]
        while match := WORK.match(remainder):
            month = None
            for value in re.split(r"[、,和及]", match["days"]):
                day = parse_day(value, year, month, previous_december=new_year)
                if min(abs((day - start).days), abs((day - end).days)) > 21:
                    raise ValueError(f"{year} 年{name}的补班日期距离假期过远")
                work.append(day)
                month = day.month
            remainder = remainder[match.end():]
        if re.search(r"上班|补班|放假", remainder):
            raise ValueError(f"{year} 年{name}仍有未解析的安排")
        days_off = {start + timedelta(days=offset) for offset in range(duration)}
        if occupied & days_off or workdays.intersection(work) or len(work) != len(set(work)):
            raise ValueError(f"{year} 年通知包含重复日期")
        occupied.update(days_off)
        workdays.update(work)
        key = "-".join(HOLIDAY_KEYS[item] for item in names)
        holidays.append([key, "、".join(names), start.isoformat(), end.isoformat(),
                         " ".join(day.isoformat() for day in sorted(work))])
    if seen != HOLIDAY_KEYS.keys() or occupied & workdays:
        raise ValueError(f"{year} 年通知不完整，或放假与补班日期冲突")
    return year, holidays


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--notice-url", default="", help="手动指定中国政府网的通知地址")
    args = cli.parse_args()
    before = UPDATE_DATA.read_text(encoding="utf-8") if UPDATE_DATA.exists() else "{}\n"
    updates = json.loads(before)
    if args.notice_url:
        candidates = {None: args.notice_url}
    else:
        year_now = datetime.now(timezone(timedelta(hours=8))).year
        candidates = {
            year: url for year, url in sorted(find_notices().items())
            if max(HOLIDAYS) < year <= year_now + 1 and str(year) not in updates
        }
    for expected_year, url in candidates.items():
        year, holidays = parse_notice(fetch(url, NOTICE_HOSTS), expected_year)
        if year in HOLIDAYS:
            source, existing = HOLIDAYS[year]
            normalized = [
                [key, name, f"{year}-{start}", f"{year}-{end}",
                 " ".join(f"{year}-{day}" for day in work.split())]
                for key, name, start, end, work in existing
            ]
            if holidays != normalized:
                raise ValueError(f"{year} 年通知与已收录的放假、补班数据不一致")
            print(f"{year} 年官方通知已校验，与日历数据一致")
            continue
        updates[str(year)] = [url, holidays]
        print(f"已校验 {year} 年通知：{url}")
    after = json.dumps(updates, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if before != after:
        UPDATE_DATA.write_text(after, encoding="utf-8")
    elif not args.notice_url:
        print("国务院政策文件库暂无新一年的放假安排")


if __name__ == "__main__":
    main()
