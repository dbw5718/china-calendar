#!/usr/bin/env python3
"""生成中国大陆放假、补班和二十四节气的 iCalendar 文件。"""

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


CALENDAR_NAME = "中国大陆节假日、调休与二十四节气"
GOV_2026 = "https://www.gov.cn/zhengce/zhengceku/202511/content_7047091.htm"
GOV_2027 = "https://www.gov.cn/zhengce/content/202611/content_7085101.htm"
HKO_TABLE = "https://www.hko.gov.hk/en/gts/time/calendar/text/files/T{}e.txt"
UPDATE_DATA = Path(__file__).with_name("holiday_updates.json")
SOLAR_UPDATE_DATA = Path(__file__).with_name("solar_updates.json")

# 放假起止日期均含当天，补班日期以空格分隔。
HOLIDAYS = {
    2026: (GOV_2026, (
        ("new-year", "元旦", "01-01", "01-03", "01-04"),
        ("spring-festival", "春节", "02-15", "02-23", "02-14 02-28"),
        ("qingming", "清明节", "04-04", "04-06", ""),
        ("labor-day", "劳动节", "05-01", "05-05", "05-09"),
        ("dragon-boat", "端午节", "06-19", "06-21", ""),
        ("mid-autumn", "中秋节", "09-25", "09-27", ""),
        ("national-day", "国庆节", "10-01", "10-07", "09-20 10-10"),
    )),
    2027: (GOV_2027, (
        ("new-year", "元旦", "01-01", "01-03", ""),
        ("spring-festival", "春节", "02-05", "02-13", "01-31 02-14"),
        ("qingming", "清明节", "04-03", "04-05", ""),
        ("labor-day", "劳动节", "05-01", "05-05", "05-08"),
        ("dragon-boat", "端午节", "06-09", "06-09", ""),
        ("mid-autumn", "中秋节", "09-15", "09-15", ""),
        ("national-day", "国庆节", "10-01", "10-07", "09-26 10-09"),
    )),
}

SOLAR_TERMS = (
    "小寒 大寒 立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 "
    "小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至"
).split()
# 香港天文台公历与农历日期对照表，与大陆北京时间使用相同的 UTC+8。
SOLAR_DATES = {
    2026: "01-05 01-20 02-04 02-18 03-05 03-20 04-05 04-20 05-05 05-21 06-05 06-21 07-07 07-23 08-07 08-23 09-07 09-23 10-08 10-23 11-07 11-22 12-07 12-22",
    2027: "01-05 01-20 02-04 02-19 03-06 03-21 04-05 04-20 05-06 05-21 06-06 06-21 07-07 07-23 08-08 08-23 09-08 09-23 10-08 10-23 11-07 11-22 12-07 12-22",
    2028: "01-06 01-20 02-04 02-19 03-05 03-20 04-04 04-19 05-05 05-20 06-05 06-21 07-06 07-22 08-07 08-22 09-07 09-22 10-08 10-23 11-07 11-22 12-06 12-21",
    2029: "01-05 01-20 02-03 02-18 03-05 03-20 04-04 04-20 05-05 05-21 06-05 06-21 07-07 07-22 08-07 08-23 09-07 09-23 10-08 10-23 11-07 11-22 12-07 12-21",
    2030: "01-05 01-20 02-04 02-18 03-05 03-20 04-05 04-20 05-05 05-21 06-05 06-21 07-07 07-23 08-07 08-23 09-07 09-23 10-08 10-23 11-07 11-22 12-07 12-22",
}

ONE_DAY = timedelta(days=1)


def escape(value):
    return (value.replace("\\", "\\\\").replace("\n", "\\n")
            .replace(";", "\\;").replace(",", "\\,"))


def fold(line):
    """按 iCalendar 的 75 字节限制折行，保留完整的 UTF-8 字符。"""
    parts = []
    size = 0
    start = 0
    for index, char in enumerate(line):
        width = len(char.encode("utf-8"))
        if size + width > 75:
            parts.append(line[start:index])
            start = index
            size = 1
        size += width
    parts.append(line[start:])
    return "\r\n ".join(parts)


def events():
    schedules = dict(HOLIDAYS)
    if UPDATE_DATA.exists():
        schedules.update((int(year), schedule) for year, schedule in
                         json.loads(UPDATE_DATA.read_text(encoding="utf-8")).items())
    for year, (source, holidays) in schedules.items():
        for key, name, first, last, workdays in holidays:
            start = date.fromisoformat(f"{year}-{first}" if len(first) == 5 else first)
            end = date.fromisoformat(f"{year}-{last}" if len(last) == 5 else last)
            yield (start, end + ONE_DAY, f"{year}-{key}-rest",
                   f"放假 · {name}", "放假", "国务院办公厅公布的放假安排。", source)
            for day in workdays.split():
                workday = date.fromisoformat(f"{year}-{day}" if len(day) == 5 else day)
                yield (workday, workday + ONE_DAY, f"{workday:%Y%m%d}-{key}-work",
                       f"补班 · {name}", "补班", "国务院办公厅公布的调休上班安排。", source)

    solar_dates = dict(SOLAR_DATES)
    if SOLAR_UPDATE_DATA.exists():
        solar_dates.update((int(year), days) for year, days in
                           json.loads(SOLAR_UPDATE_DATA.read_text(encoding="utf-8")).items())
    for year, days in solar_dates.items():
        for index, (name, day) in enumerate(zip(SOLAR_TERMS, days.split(), strict=True), 1):
            start = date.fromisoformat(f"{year}-{day}")
            yield (start, start + ONE_DAY, f"{year}-solar-{index:02d}",
                   name, "节气", "二十四节气，按北京时间日期显示。", HKO_TABLE.format(year))


def build_calendar():
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//China Mainland Holidays and Solar Terms//Calendar 1.0//ZH-CN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{escape(CALENDAR_NAME)}",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]
    for start, end, key, summary, category, description, source in sorted(events()):
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{key}@cn-holidays-solar-terms.invalid",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{end:%Y%m%d}",
            f"SUMMARY:{escape(summary)}",
            f"CATEGORIES:{escape(category)}",
            f"DESCRIPTION:{escape(description)}",
            f"URL:{source}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(map(fold, lines)).encode("utf-8") + b"\r\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?",
                        default=Path(__file__).with_name("china-calendar.ics"))
    args = parser.parse_args()
    args.output.write_bytes(build_calendar())
