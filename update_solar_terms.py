#!/usr/bin/env python3
"""从香港天文台补齐未来五年的二十四节气。"""

import json
import re
from datetime import date, datetime, timedelta, timezone

from calendar_sources import fetch
from generate_calendar import HKO_TABLE, ONE_DAY, SOLAR_DATES, SOLAR_UPDATE_DATA


YEARS_AHEAD = 5
# 香港天文台公历与农历日期对照表目前公布至 2100 年。
LAST_PUBLISHED_YEAR = 2100
TERM_NAMES = (
    "Moderate Cold", "Severe Cold", "Spring Commences", "Spring Showers",
    "Insects Waken", "Vernal Equinox", "Bright & Clear", "Corn Rain",
    "Summer Commences", "Corn Forms", "Corn on Ear", "Summer Solstice",
    "Moderate Heat", "Great Heat", "Autumn Commences", "End of Heat",
    "White Dew", "Autumnal Equinox", "Cold Dew", "Frost",
    "Winter Commences", "Light Snow", "Heavy Snow", "Winter Solstice",
)
DATE_ROW = re.compile(
    r"(\d{4})/(\d{1,2})/(\d{1,2})[ \t]+.+?[ \t]+"
    r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
    r"(?:[ \t]+(.+))?"
)


def parse_table(table, year):
    lines = table.splitlines()
    if not lines or not lines[0].startswith(f"Gregorian-Lunar Calendar Conversion Table of {year} "):
        raise ValueError(f"香港天文台对照表标题年份不匹配：{year}")

    next_date = date(year, 1, 1)
    terms = []
    for line in lines[2:]:
        if not line.strip():
            continue
        row = DATE_ROW.fullmatch(line.rstrip())
        if not row:
            raise ValueError(f"{year} 年对照表包含无法识别的日期行：{line.strip()}")
        day = date(*(int(part) for part in row.groups()[:3]))
        if day != next_date:
            raise ValueError(f"{year} 年对照表缺少或重复公历日期：{next_date}")
        next_date += ONE_DAY
        if row[4]:
            terms.append((day, " ".join(row[4].split())))

    if (next_date != date(year + 1, 1, 1)
            or tuple(name for _, name in terms) != TERM_NAMES
            or [day.month for day, _ in terms] != [month for month in range(1, 13) for _ in range(2)]):
        raise ValueError(f"{year} 年对照表未通过二十四节气完整性校验")
    return " ".join(day.strftime("%m-%d") for day, _ in terms)


def main():
    updates = {}
    if SOLAR_UPDATE_DATA.exists():
        updates = json.loads(SOLAR_UPDATE_DATA.read_text(encoding="utf-8"))

    year_now = datetime.now(timezone(timedelta(hours=8))).year
    last_year = min(year_now + YEARS_AHEAD, LAST_PUBLISHED_YEAR)
    added = []
    for year in range(max(SOLAR_DATES) + 1, last_year + 1):
        if str(year) in updates:
            continue
        table = fetch(HKO_TABLE.format(year), {"www.hko.gov.hk"})
        updates[str(year)] = parse_table(table, year)
        added.append(year)

    if added:
        SOLAR_UPDATE_DATA.write_text(
            json.dumps(updates, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"已校验并加入香港天文台节气年份：{', '.join(map(str, added))}")
    else:
        print(f"香港天文台节气数据已覆盖至 {last_year} 年")


if __name__ == "__main__":
    main()
