# 中国大陆节假日、调休与二十四节气

适用于 macOS、iPhone 和 iPad「日历」的只读订阅。放假、补班和节气均显示为全天事件，日期按北京时间确定。

## 订阅地址

**[一键订阅](https://dbw5718.github.io/china-calendar/subscribe.html)**。在 Mac、iPhone 或 iPad 上打开后，按系统提示确认订阅。如果「日历」没有自动打开，点按页面上的「打开系统日历」。

也可以复制以下 HTTPS 地址，手动添加订阅。

```text
https://dbw5718.github.io/china-calendar/china-calendar.ics
```

| 设备 | 添加方式 |
| --- | --- |
| Mac | 打开「日历」→「文件」→「新建日历订阅」，粘贴上方地址并点按「订阅」。 |
| iPhone / iPad | 打开「日历」→「日历」→「添加日历」→「添加订阅日历」，粘贴上方地址并完成添加。 |

添加时把位置或账户选为 **iCloud**，同一 Apple 账户下的设备即可查看这份订阅。Mac 上可将「自动刷新」设为「每天」。订阅地址固定，客户端会在刷新时获取新版。 [Apple 日历订阅说明](https://support.apple.com/zh-cn/102301)

## 日历内容与数据来源

| 内容 | 日期范围与来源 |
| --- | --- |
| 中国大陆放假与调休补班 | 从 2026 年起，按国务院办公厅已公布的年度安排更新。连续假期显示为一段全天事件，补班日期单独标注。 [国务院政策文件库](https://sousuo.www.gov.cn/zcwjk/) |
| 二十四节气 | 从 2026 年起，按年补齐至当前年份加五年。香港天文台目前公布的对照表覆盖至 2100 年。 [香港天文台公历与农历日期对照表](https://www.hko.gov.hk/en/gts/time/conversion.htm) |

## 自动更新

GitHub Actions 每天北京时间 **11:23** 检查两个数据源。发现新的放假通知或缺少的节气年份时，工作流会校验数据、重新生成 `china-calendar.ics`，再通过 GitHub Pages 发布。一项数据源检查失败时，该项沿用已收录的数据，另一项仍可发布通过校验的更新。 [工作流与运行记录](https://github.com/dbw5718/china-calendar/actions/workflows/update-calendar.yml)

如已取得国务院年度通知的原文地址，可以在工作流页面选择 **Run workflow**，填入可选的 `notice_url` 后运行。留空会从政策文件库查找。

## 本地生成

在仓库根目录用 Python 3.10 或更新版本运行下列命令，即可用仓库内已收录的数据生成日历。 [生成脚本](generate_calendar.py)

```bash
python3 generate_calendar.py
```

日历订阅方式参考了 [holiday-and-chinese-almanac-calendar](https://github.com/zqzess/holiday-and-chinese-almanac-calendar)。
