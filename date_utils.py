# date_utils.py
from datetime import date

import lunardate

try:
    from zhdate import ZhDate
except ImportError:  # pragma: no cover - zhdate 已在 requirements.txt 声明
    ZhDate = None

# 农历节日（农历月, 日）
lunar_festivals = {
    "春节": (1, 1),  # 春节 (农历正月初一)
    "端午节": (5, 5),  # 端午节 (农历五月初五)
    "中秋节": (8, 15),  # 中秋节 (农历八月十五)
}

# 固定日期的节日
fixed_festivals = {
    "劳动节": (5, 1),
    "国庆节": (10, 1),
    "元旦": (1, 1),
}


def _safe_solar(lunar_year: int, month: int, day: int) -> date:
    """农历转公历，失败时返回 None（调用方需兜底）"""
    try:
        lunar = lunardate.LunarDate(lunar_year, month, day)
        # lunardate >= 0.3 用 to_solar_date，旧版用 toSolarDate
        to_solar = getattr(lunar, "to_solar_date", None) or lunar.toSolarDate
        return to_solar()
    except Exception as e:
        from astrbot.api import logger

        logger.debug(f"[xilian] 农历转公历失败 {lunar_year}-{month}-{day}: {e}")
        return None


def get_next_year_festival_date(
    festival_name: str, current_festival_date: date
) -> date:
    """获取下一个该节日的日期"""
    if festival_name in lunar_festivals:
        # 对于农历节日，使用 lunardate 转换为下一年的公历日期
        next_year = current_festival_date.year + 1
        month, day = lunar_festivals[festival_name]
        next_festival_date = _safe_solar(next_year, month, day)
        if next_festival_date is None:
            # 转换失败时退回旧日期加一年，避免崩溃
            next_festival_date = current_festival_date.replace(
                year=current_festival_date.year + 1
            )
    else:
        # 对于固定日期的节日，直接增加一年
        next_festival_date = current_festival_date.replace(
            year=current_festival_date.year + 1
        )

    return next_festival_date


def find_tomb_sweeping_day(year: int) -> date:
    """清明节固定为公历 4 月 4 日或 5 日，这里默认取 4 月 5 日。

    旧实现依赖 chinese_calendar 库的节假日名称来定位春分，
    该库对新一年数据支持滞后且接口不稳定，已移除依赖。
    """
    return date(year, 4, 5)


def days_until_festival(festival_name: str, today: date, festival_date: date) -> int:
    if festival_date < today:
        # 如果节日已经过去，计算下一个该节日的到来时间
        next_festival_date = get_next_year_festival_date(festival_name, festival_date)
        delta = next_festival_date - today
        return delta.days
    else:
        delta = festival_date - today
        return delta.days


# 获取农历节日对应的公历日期
def get_lunar_festivals_dates(today: date):
    year = today.year
    result = {}
    for name, (month, day) in lunar_festivals.items():
        solar = _safe_solar(year, month, day)
        if solar is not None:
            result[name] = solar
    return result


def get_fixed_festivals_dates(today: date):
    return {
        name: date(today.year, month, day)
        for name, (month, day) in fixed_festivals.items()
    }


def get_festivals_dates() -> list[tuple[int, str]]:
    today = date.today()
    lunar_festivals_dates = get_lunar_festivals_dates(today)
    fixed_festivals_dates = get_fixed_festivals_dates(today)
    # 添加清明节到节日字典中
    lunar_festivals_dates["清明节"] = find_tomb_sweeping_day(today.year)

    # 合并两个字典
    festivals_dates = {**lunar_festivals_dates, **fixed_festivals_dates}

    sort_name = ["春节", "端午节", "中秋节", "清明节", "劳动节", "国庆节", "元旦"]

    # 计算到每个节日的天数
    data_list = []
    for name in sort_name:
        if name in festivals_dates:
            days_left = days_until_festival(name, today, festivals_dates[name])
            data_list.append((days_left, name))
        else:
            data_list.append((-1, name))
    data_list.sort(key=lambda x: x[0])
    return data_list


def get_lunar_date_str(today=None) -> str:
    """获取农历日期字符串，供顶部日期卡使用，如 '八月初七'"""
    from datetime import date as _date
    from datetime import datetime as _dt

    if today is None:
        today = _date.today()

    if ZhDate is not None:
        try:
            zhdata = ZhDate.from_datetime(_dt.combine(today, _dt.min.time()))
            return zhdata.chinese().split()[0][5:]
        except Exception as e:
            from astrbot.api import logger

            logger.debug(f"[xilian] zhdate 转换失败，使用 lunardate 兜底: {e}")

    # 兜底：用 lunardate 自己拼农历字符串
    try:
        from_solar = getattr(
            lunardate.LunarDate, "from_solar_date", None
        ) or lunardate.LunarDate.fromSolarDate
        lunar = from_solar(today.year, today.month, today.day)
        month_names = [
            "正月", "二月", "三月", "四月", "五月", "六月",
            "七月", "八月", "九月", "十月", "冬月", "腊月",
        ]
        day_names = [
            "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
            "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
            "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
        ]
        is_leap_bool = getattr(lunar, "is_leap_month", None)
        if is_leap_bool is None:
            is_leap_bool = getattr(lunar, "isLeapMonth", False)
        is_leap = "闰" if is_leap_bool else ""
        return f"{is_leap}{month_names[lunar.month - 1]}{day_names[lunar.day - 1]}"
    except Exception:
        return ""
