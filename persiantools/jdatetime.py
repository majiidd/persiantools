import operator
import re
import warnings
from bisect import bisect_left
from collections import namedtuple
from datetime import date
from datetime import datetime as dt
from datetime import time as _time
from datetime import timedelta, timezone, tzinfo
from re import escape as re_escape
from typing import ClassVar, Optional, SupportsFloat, SupportsIndex, Union, cast
from zoneinfo import ZoneInfo

from persiantools import digits

MINYEAR = 1
MAXYEAR = 9377
_MAXORDINAL = 3424878

MONTH_NAMES_EN = [
    None,
    "Farvardin",
    "Ordibehesht",
    "Khordad",
    "Tir",
    "Mordad",
    "Shahrivar",
    "Mehr",
    "Aban",
    "Azar",
    "Dey",
    "Bahman",
    "Esfand",
]

MONTH_NAMES_FA = [
    None,
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]

MONTH_NAMES_ABBR_EN = [
    None,
    "Far",
    "Ord",
    "Kho",
    "Tir",
    "Mor",
    "Sha",
    "Meh",
    "Aba",
    "Aza",
    "Dey",
    "Bah",
    "Esf",
]

MONTH_NAMES_ABBR_FA = [
    None,
    "فرو",
    "ارد",
    "خرد",
    "تیر",
    "مرد",
    "شهر",
    "مهر",
    "آبا",
    "آذر",
    "دی",
    "بهم",
    "اسف",
]

WEEKDAY_NAMES_EN = [
    "Shanbeh",
    "Yekshanbeh",
    "Doshanbeh",
    "Seshanbeh",
    "Chaharshanbeh",
    "Panjshanbeh",
    "Jomeh",
]

WEEKDAY_NAMES_FA = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]

WEEKDAY_NAMES_ABBR_EN = ["Sha", "Yek", "Dos", "Ses", "Cha", "Pan", "Jom"]

WEEKDAY_NAMES_ABBR_FA = ["ش", "ی", "د", "س", "چ", "پ", "ج"]

# Columns: [common-year days, leap-year days, days before month in a common year].
# Index 0 is unused so months are 1-indexed.
_MONTH_COUNT = [
    [-1, -1, -1],
    [31, 31, 0],
    [31, 31, 31],
    [31, 31, 62],
    [31, 31, 93],
    [31, 31, 124],
    [31, 31, 155],
    [30, 30, 186],
    [30, 30, 216],
    [30, 30, 246],
    [30, 30, 276],
    [30, 30, 306],
    [29, 30, 336],
]

_MONTH_DAYS = tuple(row[0] for row in _MONTH_COUNT)
_MONTH_DAYS_LEAP = tuple(row[1] for row in _MONTH_COUNT)
_DAYS_BEFORE_MONTH = tuple(row[2] for row in _MONTH_COUNT)

_LOCALES = ("en", "fa")

_STRFTIME_DIRECTIVE_RE = re.compile(r"%(:z|.)")

_ISO_DATE = re.compile(
    r"(?P<year>[0-9]{4})(?P<sep>-?)"
    r"(?:W(?P<week>[0-9]{2})(?:(?P=sep)(?P<weekday>[1-7]))?"
    r"|(?P<month>[0-9]{2})(?P=sep)(?P<day>[0-9]{2}))"
)
_ISO_TIME = re.compile(
    r"(?P<hour>[0-9]{2})(?:(?P<sep>:?)(?P<minute>[0-9]{2})"
    r"(?:(?P=sep)(?P<second>[0-9]{2})(?:[.,](?P<fraction>[0-9]+))?)?)?"
)
_Timestamp = Union[SupportsFloat, SupportsIndex]
_INHERIT_TZ = object()

# Years that are exceptions to the 33-year leap year rule.
# fmt: off
NON_LEAP_CORRECTION_SET = frozenset(
    [
        1502, 1601, 1634, 1667, 1700, 1733, 1766, 1799, 1832, 1865, 1898, 1931,
        1964, 1997, 2030, 2059, 2063, 2096, 2129, 2158, 2162, 2191, 2195, 2224,
        2228, 2257, 2261, 2290, 2294, 2323, 2327, 2356, 2360, 2389, 2393, 2422,
        2426, 2455, 2459, 2488, 2492, 2521, 2525, 2554, 2558, 2587, 2591, 2620,
        2624, 2653, 2657, 2686, 2690, 2719, 2723, 2748, 2752, 2756, 2781, 2785,
        2789, 2818, 2822, 2847, 2851, 2855, 2880, 2884, 2888, 2913, 2917, 2921,
        2946, 2950, 2954, 2979, 2983, 2987,
    ]
)
# fmt: on

MIN_NON_LEAP_CORRECTION = 1502

# Proleptic Gregorian ordinal of the day before 1 Farvardin 1, so that Jalali
# ordinals start at 1 like date.toordinal(). The epoch of the Solar Hijri
# calendar is Friday 1 Farvardin 1 = 19 March 622 Julian = 22 March 622
# proleptic Gregorian (R.D. 226896), following the standard astronomical
# definition (Calendrical Calculations; the same epoch used by the official
# Iranian calendar authority's model).
_EPOCH_ORDINAL = 226895

# Number of leap years among the first `phase` years of a 33-year cycle under
# the (25 * year + 11) % 33 < 8 rule used by is_leap; entry `phase` covers
# years 33 * cycles + 1 through 33 * cycles + phase.
# fmt: off
_LEAPS_BEFORE_CYCLE_YEAR = (
    0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4,
    5, 5, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8,
)
# fmt: on

# Last year of the ancient regime, where leap years follow the astronomical
# calendar (vernal equinox at the 52.5 E meridian) instead of the plain
# 33-year rule.
_ANCIENT_MAX = 1177

# Years 1..1177 whose leap status under the astronomical calendar differs
# from the (25 * year + 11) % 33 < 8 rule. Data derived from
# https://github.com/roozbehp/persiancalendar (Apache 2.0), the Calendrical
# Calculations astronomical Persian calendar at the 52.5 E meridian, which
# reproduces the official leap-year table of the Iranian calendar authority
# (Calendar Center, Institute of Geophysics, University of Tehran) exactly.
# Five astronomical flip pairs -- (978, 979), (1011, 1012), (1044, 1045),
# (1077, 1078), (1176, 1177) -- are excluded: their effects would reach into
# Gregorian 1601+, where all established implementations agree with the
# 33-year rule, and each hinges on an equinox missing the midday cutoff by
# mere minutes (36 s .. 11 min), far inside ephemeris model uncertainty.
# From year 1178 on both models coincide, so this table is complete, and
# conversions are unchanged for every day on or after Gregorian 1568-03-21.
# fmt: off
_ANCIENT_LEAP_FLIPS = (
    1, 21, 22, 25, 26, 29, 30, 33, 34, 54, 55, 58, 59, 62, 63, 66, 67, 87, 88, 91, 92, 95, 96, 99, 100, 120, 121,
    124, 125, 128, 129, 132, 133, 153, 154, 157, 158, 161, 162, 186, 187, 190, 191, 194, 195, 219, 220, 223, 224,
    227, 228, 252, 253, 256, 257, 260, 261, 285, 286, 289, 290, 293, 294, 318, 319, 322, 323, 326, 327, 351, 352,
    355, 356, 359, 360, 384, 385, 388, 389, 392, 393, 417, 418, 421, 422, 450, 451, 454, 455, 483, 484, 487, 488,
    516, 517, 520, 521, 549, 550, 553, 554, 582, 583, 586, 587, 615, 616, 619, 620, 648, 649, 652, 653, 681, 682,
    714, 715, 747, 748, 780, 781, 784, 785, 813, 814, 846, 847, 879, 880, 912, 913, 945, 946,
)
# fmt: on

_ANCIENT_LEAP_FLIPS_SET = frozenset(_ANCIENT_LEAP_FLIPS)

# Split of the flips by direction, for cumulative-day corrections: "on" years
# are leap only astronomically, "off" years only under the 33-year rule. The
# off years outnumber the on years by exactly one, which cancels the epoch
# falling one day after the arithmetic model's epoch, so both models place
# every Norouz from 1178 on the same Gregorian day.
_ANCIENT_FLIPS_ON = tuple(y for y in _ANCIENT_LEAP_FLIPS if (25 * y + 11) % 33 >= 8)
_ANCIENT_FLIPS_OFF = tuple(y for y in _ANCIENT_LEAP_FLIPS if (25 * y + 11) % 33 < 8)


def _days_before_year(year: int) -> int:
    """Number of days from the Jalali epoch to 1 Farvardin of `year`.

    Kept exactly consistent with is_leap: each full 33-year cycle contributes
    8 leap days, each ancient flip year shifts the start of every later year
    by one day, and each correction year (never leap, but always followed by
    a leap successor) only shifts its successor's start one day earlier.
    """
    cycles, phase = divmod(year - 1, 33)
    days = 365 * (year - 1) + 8 * cycles + _LEAPS_BEFORE_CYCLE_YEAR[phase]

    if year > _ANCIENT_MAX:
        days -= 1
        # Correction years are all >= 1502, so this lookup is only needed here.
        if (year - 1) in NON_LEAP_CORRECTION_SET:
            days -= 1
    else:
        days += bisect_left(_ANCIENT_FLIPS_ON, year) - bisect_left(_ANCIENT_FLIPS_OFF, year)

    return days


def _index(value: SupportsIndex) -> int:
    """Return operator.index(value) as an exact int.

    Python 3.10+ already does this; on 3.9 int subclasses such as bool pass
    through unchanged, while datetime always stores plain ints.
    """
    value = operator.index(value)
    return value if type(value) is int else int(value)


def _timestamp_value(value: _Timestamp) -> Union[int, float]:
    """Use the numeric protocols accepted by CPython 3.15 on older runtimes too."""
    if hasattr(type(value), "__index__"):
        return _index(cast(SupportsIndex, value))
    if isinstance(value, float):
        return value
    if hasattr(type(value), "__float__"):
        return float(value)
    raise TypeError(f"timestamp must be a real number, not {type(value).__name__}")


def _format_offset(offset: Optional[timedelta], sep: str) -> str:
    if offset is None:
        return ""
    sign = "-" if offset < timedelta(0) else "+"
    offset = abs(offset)
    hours, remainder = divmod(offset.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    result = f"{sign}{hours:02}{sep}{minutes:02}"
    if seconds or offset.microseconds:
        result += f"{sep}{seconds:02}"
    if offset.microseconds:
        result += f".{offset.microseconds:06}"
    return result


class _IsoFormatError(ValueError):
    """An ISO syntax error, to be reported with the caller's full input string."""


def _is_ascii_digit(c: str) -> bool:
    return c in "0123456789"


def _jalali_from_days(days: int):
    """Jalali (year, month, day) fields from days since the Jalali epoch (1 Farvardin 1 = day 1)."""
    # First approximation from the cycle's mean year length (12053 days
    # per 33 years), then settle on the year whose span contains the day.
    # The estimate is off by at most a year or two, so each loop below
    # runs O(1) times.
    days_before_year = _days_before_year
    jalali_year = days * 33 // 12053 + 1
    while days <= days_before_year(jalali_year):
        jalali_year -= 1
    while days > days_before_year(jalali_year + 1):
        jalali_year += 1

    day_of_year = days - days_before_year(jalali_year)

    # The first 6 Jalali months have 31 days, the remaining 6 have 30.
    if day_of_year <= 186:
        jalali_month = 1 + (day_of_year - 1) // 31
        jalali_day = 1 + (day_of_year - 1) % 31
    else:
        jalali_month = 7 + (day_of_year - 187) // 30
        jalali_day = 1 + (day_of_year - 187) % 30

    return jalali_year, jalali_month, jalali_day


# Mirrors datetime.date.isocalendar() result type.
IsoCalendarDate = namedtuple("IsoCalendarDate", ["year", "week", "weekday"])


class JalaliDate:
    """
    Represents a date in the Jalali (Persian) calendar.

    Attributes:
        year (int): The year of the Jalali date.
        month (int): The month of the Jalali date.
        day (int): The day of the Jalali date.
        locale (str): The locale for the Jalali date ('en' or 'fa').
    """

    __slots__ = "_year", "_month", "_day", "_locale", "_hashcode"

    min: ClassVar["JalaliDate"]
    max: ClassVar["JalaliDate"]

    def __init__(self, year, month=None, day=None, locale="en"):
        """
        Initialize a JalaliDate object.

        Args:
            year (int, JalaliDate, datetime.date, bytes, or str): The year of the Jalali date. It can also be:
                - An instance of JalaliDate.
                - An instance of datetime.date.
                - A 4-byte representation of the date.
                - A string that starts with '['.
            month (int, optional): The month of the Jalali date. Default is None.
            day (int, optional): The day of the Jalali date. Default is None.
            locale (str, optional): The locale for the date representation. It must be 'en' or 'fa'. Default is 'en'.

        Raises:
            ValueError: If the locale is not 'en' or 'fa'.

        Notes:
            - If `year` is an instance of JalaliDate and `month` is None, the date will be initialized with the values from the JalaliDate instance.
            - If `year` is an instance of datetime.date, the date will be converted to Jalali date.
            - If `year` is a 4-byte representation or a string starting with '[', the state will be set from these representations.

        """
        if locale not in _LOCALES:
            raise ValueError("locale must be 'en' or 'fa'")

        if isinstance(year, JalaliDate) and month is None:
            year, month, day, locale = year.year, year.month, year.day, year.locale

        elif isinstance(year, date):
            year, month, day = _jalali_from_days(year.toordinal() - _EPOCH_ORDINAL)

        elif (isinstance(year, bytes) and len(year) == 4 and 1 <= year[2] <= 12) or (
            isinstance(year, str) and year.startswith("[", 0, 1)
        ):
            self.__setstate__(year)

            year, month, day = self._year, self._month, self._day

        self._year, self._month, self._day, self._locale = self._check_date_fields(year, month, day, locale)
        self._hashcode = -1

    @property
    def year(self) -> int:
        """
        Get the year component of the date.

        Returns:
            int: The year as an integer.
        """
        return self._year

    @property
    def month(self) -> int:
        """
        Get the month component of the date.

        Returns:
            int: The month as an integer.
        """
        return self._month

    @property
    def day(self) -> int:
        """
        Get the day of the month.

        Returns:
            int: The day of the month.
        """
        return self._day

    @property
    def locale(self):
        """
        Get the locale setting for the current instance.

        Returns:
            str: The locale setting.
        """
        return self._locale

    @locale.setter
    def locale(self, locale: str):
        if locale not in ("en", "fa"):
            raise ValueError("locale must be 'en' or 'fa'")

        self._locale = locale

    @classmethod
    def _check_date_fields(cls, year: int, month: int, day: int, locale: str):
        """
        Validate and normalize the date fields.

        Args:
            year (int): The year of the Jalali date.
            month (int): The month of the Jalali date.
            day (int): The day of the Jalali date.
            locale (str): The locale for the date representation. It must be 'en' or 'fa'.

        Returns:
            tuple: A tuple containing validated and normalized year, month, day, and locale.

        Raises:
            ValueError: If the provided date fields are not valid.
        """
        year = _index(year)
        month = _index(month)
        day = _index(day)

        if not MINYEAR <= year <= MAXYEAR:
            raise ValueError(f"year must be in {MINYEAR}..{MAXYEAR}, not {year}")

        if not 1 <= month <= 12:
            raise ValueError(f"month must be in 1..12, not {month}")

        dim = cls.days_in_month(month, year)
        if not 1 <= day <= dim:
            raise ValueError(f"day {day} must be in range 1..{dim} for month {month} in year {year}")

        if locale not in _LOCALES:
            raise ValueError("locale must be 'en' or 'fa'")

        return year, month, day, locale

    @classmethod
    def check_date(cls, year: int, month: int, day: int) -> bool:
        """
        Check if the given Jalali date fields constitute a valid date.

        Args:
            year (int): The year of the Jalali date.
            month (int): The month of the Jalali date (1 through 12).
            day (int): The day of the Jalali date (1 through 31, depending on the month).

        Returns:
            bool: True if the provided date fields constitute a valid Jalali date, False otherwise.

        Notes:
            - This method checks whether the given year, month, and day form a valid Jalali date.
            - It considers the specific rules for leap years in the Jalali calendar.
        """
        try:
            cls._check_date_fields(year, month, day, "en")
        except (ValueError, TypeError):
            return False
        else:
            return True

    @staticmethod
    def is_leap(year: int) -> bool:
        """
        Determines if a given Persian year is a leap year using the 33-year rule,
        with corrections for specific years that deviate from the rule.

        Years 1..1177 follow the astronomical calendar (vernal equinox at the
        52.5 E meridian, per Calendrical Calculations and the model used by the
        official Iranian calendar authority), encoded as flips against the
        33-year rule. Years 1502..2987 apply the correction set from the ICU4X
        project:
        https://github.com/unicode-org/icu4x/blob/main/utils/calendrical_calculations/src/persian.rs

        Args:
            year (int): The Persian year to check.

        Returns:
            bool: True if the year is a leap year, False otherwise.
        """
        if not (MINYEAR <= year <= MAXYEAR):
            raise ValueError(f"Year must be between {MINYEAR} and {MAXYEAR}")

        if year > _ANCIENT_MAX:
            if year >= MIN_NON_LEAP_CORRECTION:
                if year in NON_LEAP_CORRECTION_SET:
                    return False

                if (year - 1) in NON_LEAP_CORRECTION_SET:
                    return True

            return (25 * year + 11) % 33 < 8

        return ((25 * year + 11) % 33 < 8) != (year in _ANCIENT_LEAP_FLIPS_SET)

    @classmethod
    def days_in_month(cls, month: int, year: int) -> int:
        """
        Get the number of days in a given month for a specified year.

        Args:
            month (int): The month (1-12).
            year (int): The year.

        Returns:
            int: The number of days in the month.

        Raises:
            AssertionError: If the month is out of the valid range.
        """
        if not 1 <= month <= 12:
            raise ValueError("month must be in 1..12")

        if month == 12 and cls.is_leap(year):
            return _MONTH_DAYS_LEAP[12]

        return _MONTH_DAYS[month]

    @staticmethod
    def days_before_month(month: int) -> int:
        """
        Get the number of days before the start of a given month.

        Args:
            month (int): The month (1-12).

        Returns:
            int: The number of days before the month.

        Raises:
            AssertionError: If the month is out of the valid range.
        """
        if not 1 <= month <= 12:
            raise ValueError("month must be in 1..12")

        return _DAYS_BEFORE_MONTH[month]

    @classmethod
    def to_jalali(cls, year, month=None, day=None):
        """
        Convert a Gregorian date to a Jalali (Persian) date.

        This method converts a given Gregorian date (or a datetime.date object) to its
        corresponding Jalali (Persian) date. If a datetime.date object is provided,
        the month and day parameters are automatically extracted.

        Parameters:
        year (int or datetime.date): The year of the Gregorian date, or a datetime.date object.
        month (int, optional): The month of the Gregorian date.
        day (int, optional): The day of the Gregorian date.

        Returns:
        JalaliDate: A JalaliDate object representing the corresponding Jalali date.

        Example:
        >>> g_date = date(2021, 3, 21)
        >>> j_date = JalaliDate.to_jalali(g_date)
        >>> print(j_date)
        JalaliDate(1400, 1, 1)

        >>> j_date = JalaliDate.to_jalali(2021, 3, 21)
        >>> print(j_date)
        JalaliDate(1400, 1, 1)
        """
        if month is None and isinstance(year, date):
            year, month, day = year.year, year.month, year.day

        return cls._from_days(date(year, month, day).toordinal() - _EPOCH_ORDINAL)

    @classmethod
    def _from_days(cls, days: int):
        """Build an instance from days since the Jalali epoch (1 Farvardin 1 = day 1)."""
        jalali_year, jalali_month, jalali_day = _jalali_from_days(days)

        if cls is JalaliDate and MINYEAR <= jalali_year <= MAXYEAR:
            # Fast path: the computed fields are known to be valid, so the
            # instance can be populated without re-validating in __init__.
            self = object.__new__(cls)
            self._year = jalali_year
            self._month = jalali_month
            self._day = jalali_day
            self._locale = "en"
            self._hashcode = -1
            return self

        return cls(jalali_year, jalali_month, jalali_day)

    def to_gregorian(self) -> date:
        """
        Convert a Jalali (Persian) date to a Gregorian date.

        This method converts the current Jalali (Persian) date instance to its
        corresponding Gregorian date.

        Returns:
        date: A datetime.date object representing the corresponding Gregorian date.

        Example:
        >>> j_date = JalaliDate(1400, 1, 1)
        >>> g_date = j_date.to_gregorian()
        >>> print(g_date)
        2021-03-21
        """
        return date.fromordinal(_EPOCH_ORDINAL + self.toordinal())

    @classmethod
    def today(cls):
        """
        Get the current date in the Jalali (Persian) calendar.

        This method returns a JalaliDate object representing the current date,
        based on the system's local time.

        Returns:
            JalaliDate: A JalaliDate object representing today's date.

        Example:
            >>> j_date = JalaliDate.today()
            >>> print(j_date)
        """
        return cls(date.today())

    def timetuple(self):
        """
        Return the Jalali date as a time.struct_time object.

        This method returns the Jalali date as a struct_time object, which is
        similar to the output of the `time.localtime()` or `time.gmtime()` functions.
        It contains year, month, day, hour, minute, second, weekday, Julian day, and DST flag.

        Returns:
            struct_time: A time.struct_time object representing the Jalali date.

        Example:
            >>> from persiantools.jdatetime import JalaliDate
            >>> jdate = JalaliDate(1398, 3, 17)
            >>> jdate.timetuple()
            time.struct_time(tm_year=2019, tm_mon=6, tm_mday=7, tm_hour=0, tm_min=0, tm_sec=0, tm_wday=4, tm_yday=158, tm_isdst=-1)
        """
        return self.to_gregorian().timetuple()

    def isoformat(self) -> str:
        """
        Return the Jalali date as a string in ISO 8601 format.

        This method returns the Jalali date as a string formatted according to the
        ISO 8601 standard, which is `YYYY-MM-DD`.

        Returns:
            str: The Jalali date in ISO 8601 format.

        Example:
            >>> from persiantools.jdatetime import JalaliDate
            >>> jdate = JalaliDate(1398, 3, 17)
            >>> jdate.isoformat()
            '1398-03-17'
        """
        iso = f"{self._year:04d}-{self._month:02d}-{self._day:02d}"

        if self._locale == "fa":
            iso = digits.en_to_fa(iso)

        return iso

    __str__ = isoformat

    def toordinal(self) -> int:
        return _days_before_year(self._year) + _DAYS_BEFORE_MONTH[self._month] + self._day

    @classmethod
    def fromordinal(cls, n: int):
        n = _index(n)
        if n < 1:
            raise ValueError("ordinal must be >= 1")

        return cls._from_days(n)

    @classmethod
    def fromisocalendar(cls, year, week, day):
        """
        Construct a JalaliDate from the ISO-like calendar used by `isocalendar()`.

        This is the inverse of `isocalendar()`: given a Jalali year, a week number
        (as returned by `week_of_year()`) and a weekday (1 = Shanbeh .. 7 = Jomeh,
        as returned by `isoweekday()`), return the corresponding date.

        Args:
            year (int): The Jalali year.
            week (int): The week of the year, as returned by `week_of_year()`.
            day (int): The weekday, 1 (Shanbeh) through 7 (Jomeh).

        Returns:
            JalaliDate: The date identified by (year, week, day).

        Raises:
            ValueError: If year, week, or day do not identify a valid date of that year.
            OverflowError: If any argument exceeds the signed C int range used by CPython.
        """
        year, week, day = _index(year), _index(week), _index(day)
        if any(value < -(2**31) or value >= 2**31 for value in (year, week, day)):
            raise OverflowError("fromisocalendar argument is outside the signed 32-bit integer range")
        if not MINYEAR <= year <= MAXYEAR:
            raise ValueError(f"year must be in {MINYEAR}..{MAXYEAR}, not {year}")

        # A leap year starting on Jomeh ends on the first day of week 54.
        if not 1 <= week <= 54:
            raise ValueError(f"Invalid week: {week}")

        if not 1 <= day <= 7:
            raise ValueError(f"Invalid weekday: {day} (range is [1, 7])")

        first_day = JalaliDate(year, 1, 1)
        ordinal = first_day.toordinal() + (week - 1) * 7 + (day - 1) - first_day.weekday()

        if not 0 < ordinal <= _MAXORDINAL:
            raise ValueError(f"Invalid week: {week}")

        result = cls.fromordinal(ordinal)
        if result.isocalendar() != (year, week, day):
            raise ValueError(f"Invalid week: {week}")

        return result

    @classmethod
    def fromisoformat(cls, date_string: str):
        """
        Construct a JalaliDate from an ISO 8601 formatted date string.

        Args:
            date_string (str): The date string in ISO 8601 format.

        Returns:
            JalaliDate: A JalaliDate object corresponding to the given date string.

        Raises:
            TypeError: If the provided argument is not a string.
            ValueError: If the provided string is not a valid ISO 8601 formatted date.
        """
        if not isinstance(date_string, str):
            raise TypeError("fromisoformat: argument must be str")

        if len(date_string) not in (7, 8, 10):
            raise ValueError(f"Invalid isoformat string: {date_string!r}")

        try:
            return cls(*cls._parse_isoformat_date(digits.fa_to_en(date_string)))
        except _IsoFormatError:
            raise ValueError(f"Invalid isoformat string: {date_string!r}") from None

    @classmethod
    def _parse_isoformat_date(cls, dtstr: str):
        match = _ISO_DATE.fullmatch(dtstr)
        if match is None:
            raise _IsoFormatError("Invalid ISO string")

        year = int(match["year"])
        if match["week"] is not None:
            # As in CPython, an invalid week date is a syntax error of the
            # whole string, while month/day range errors keep their message.
            try:
                result = JalaliDate.fromisocalendar(year, int(match["week"]), int(match["weekday"] or 1))
            except ValueError:
                raise _IsoFormatError("Invalid ISO week date") from None
            return [result.year, result.month, result.day]

        month, day = int(match["month"]), int(match["day"])
        cls._check_date_fields(year, month, day, "en")
        return [year, month, day]

    def __hash__(self):
        # Instances compare equal to their Gregorian counterparts, so they
        # must hash like them too.
        if self._hashcode == -1:
            self._hashcode = hash(self.to_gregorian())

        return self._hashcode

    def __getstate__(self):
        yhi, ylo = divmod(self._year, 256)
        return (bytes([yhi, ylo, self._month, self._day]),)

    def __setstate__(self, string):
        if len(string) != 4 or not (1 <= string[2] <= 12):
            raise TypeError("not enough arguments")

        yhi, ylo, self._month, self._day = string
        self._year = yhi * 256 + ylo

    def __reduce__(self):
        return self.__class__, self.__getstate__()

    def __repr__(self):
        name = type(self).__qualname__
        return f"{name}({self._year}, {self._month}, {self._day}, {WEEKDAY_NAMES_EN[self.weekday()]})"

    resolution = timedelta(1)

    def replace(self, year=None, month=None, day=None, locale=None):
        """
        Return a new JalaliDate instance with one or more of the specified fields replaced.

        This method allows for the replacement of the year, month, day, or locale
        of an existing JalaliDate instance. If a field is not specified, the current
        value of that field is retained.

        Args:
            year (int, optional): The new year value. Defaults to None.
            month (int, optional): The new month value. Defaults to None.
            day (int, optional): The new day value. Defaults to None.
            locale (str, optional): The new locale value ('en' or 'fa'). Defaults to None.

        Returns:
            JalaliDate: A new JalaliDate instance with the specified fields replaced.

        Example:
            >>> jdate = JalaliDate(1400, 1, 1)
            >>> new_jdate = jdate.replace(month=2)
            >>> new_jdate
            JalaliDate(1400, 2, 1)
        """
        if year is None:
            year = self._year

        if month is None:
            month = self._month

        if day is None:
            day = self._day

        if locale is None:
            locale = self._locale

        return type(self)(year, month, day, locale)

    def __replace__(self, **changes):
        """Support for copy.replace() (Python 3.13+)."""
        return self.replace(**changes)

    @classmethod
    def fromtimestamp(cls, timestamp: _Timestamp):
        """Return the local Jalali date for a real-valued POSIX timestamp."""
        return cls(date.fromtimestamp(_timestamp_value(timestamp)))

    def weekday(self) -> int:
        """
        Returns the day of the week as an integer.

        The days of the week are represented as follows:
        0 - Shanbeh
        1 - Yekshanbeh
        2 - Doshanbeh
        3 - Seshanbeh
        4 - Chaharshanbeh
        5 - Panjshanbeh
        6 - Jomeh

        Returns:
            int: An integer representing the day of the week.
        """
        return (self.toordinal() + 5) % 7

    def __format__(self, fmt: str):
        if not isinstance(fmt, str):
            raise TypeError(f"must be str, not {type(fmt).__name__}")
        if len(fmt) != 0:
            return self.strftime(fmt)

        return str(self)

    def isoweekday(self) -> int:
        """
        Return the ISO weekday.

        The ISO weekday is a number representing the day of the week, where Shanbeh is 1 and Jomeh is 7.

        Returns:
            int: An integer representing the ISO weekday.
        """
        return self.weekday() + 1

    def week_of_year(self) -> int:
        """
        Calculate the week number of the year for the current Jalali date.

        Returns:
            int: The week number of the year, starting from 1.
        """
        # Weekday of 1 Farvardin of this year, inlined from
        # JalaliDate(self._year, 1, 1).weekday() to avoid building an instance.
        o = (_days_before_year(self._year) + 6) % 7
        days = _DAYS_BEFORE_MONTH[self._month] + self._day + o

        week_no, r = divmod(days, 7)

        if r > 0:
            week_no += 1

        return week_no

    def isocalendar(self):
        """
        Return a named tuple containing ISO year, week number, and weekday.

        Returns:
            IsoCalendarDate: A named tuple (year, week, weekday); compares equal
            to the plain 3-tuple returned by earlier versions.
        """
        return IsoCalendarDate(self.year, self.week_of_year(), self.isoweekday())

    def ctime(self) -> str:
        """
        Return a string representing the date and time in a locale’s appropriate format.

        This method uses the strftime() function with the format code "%c" to generate
        a string representation of the date and time.

        Returns:
            str: A string representing the date and time.
        """
        return self.strftime("%c")

    def strftime(self, fmt: str, locale=None) -> str:
        """
        Format a Jalali date according to the given format string.

        This method returns a string representing the Jalali date, controlled by an explicit format string.
        It is similar to the `strftime` method used with `datetime` objects.

        Args:
            fmt (str): The format string.
            locale (str, optional): The locale to use for formatting ('en' for English or 'fa' for Persian).
                                    If None, the instance's locale is used.

        Returns:
            str: The formatted date string.

        Example:
            >>> j_date = JalaliDate(1400, 1, 1)
            >>> j_date.strftime("%A, %d %B %Y")
            'Yekshanbeh, 01 Farvardin 1400'

            >>> j_date.strftime("%A, %d %B %Y", locale="fa")
            'یکشنبه, ۰۱ فروردین ۱۴۰۰'
        """
        if locale is None or locale not in _LOCALES:
            locale = self._locale

        if locale == "en":
            month_names = MONTH_NAMES_EN
            month_names_abbr = MONTH_NAMES_ABBR_EN
            day_names = WEEKDAY_NAMES_EN
            day_names_abbr = WEEKDAY_NAMES_ABBR_EN
            periods = ("AM", "PM")
        else:
            month_names = MONTH_NAMES_FA
            month_names_abbr = MONTH_NAMES_ABBR_FA
            day_names = WEEKDAY_NAMES_FA
            day_names_abbr = WEEKDAY_NAMES_ABBR_FA
            periods = ("ق.ظ", "ب.ظ")

        clock = self if isinstance(self, JalaliDateTime) else None
        aliases = {
            "c": "%A %d %B %Y %H:%M:%S" if clock is not None else "%A %d %B %Y",
            "x": "%y/%m/%d",
            "D": "%m/%d/%y",
            "F": "%Y-%m-%d",
            "X": "%H:%M:%S",
            "T": "%H:%M:%S",
            "R": "%H:%M",
            "r": "%I:%M:%S %p",
            "h": "%b",
        }
        fmt = _STRFTIME_DIRECTIVE_RE.sub(lambda m: aliases.get(m[1], m[0]), fmt)

        # Single-pass substitution with lazily computed values: only the
        # directives actually present in the format string are evaluated,
        # and repeated directives share the computed value.
        values: dict[str, str] = {}
        weekday = -1
        week_of_year = -1

        def _replace_directive(match):
            nonlocal weekday, week_of_year

            code = match.group(1)
            value = values.get(code)
            if value is not None:
                return value

            if code == "d":
                value = "%02d" % self._day
            elif code == "e":
                value = f"{self._day:2}"
            elif code == "m":
                value = "%02d" % self._month
            elif code == "y":
                value = "%02d" % (self._year % 100)
            elif code in ("G", "Y"):
                value = "%04d" % self._year
            elif code == "C":
                value = "%02d" % (self._year // 100)
            elif code == "b":
                value = month_names_abbr[self._month]
            elif code == "B":
                value = month_names[self._month]
            elif code in ("a", "A", "w", "u"):
                if weekday < 0:
                    weekday = self.weekday()

                if code == "a":
                    value = day_names_abbr[weekday]
                elif code == "A":
                    value = day_names[weekday]
                else:
                    value = str(weekday + (code == "u"))
            elif code == "j":
                value = "%03d" % (_DAYS_BEFORE_MONTH[self._month] + self._day)
            elif code in ("U", "W", "V"):
                if week_of_year < 0:
                    week_of_year = self.week_of_year()

                value = "%02d" % week_of_year
            elif code in ("H", "k"):
                hour = clock.hour if clock is not None else 0
                value = f"{hour:02}" if code == "H" else f"{hour:2}"
            elif code in ("I", "l"):
                hour = (clock.hour if clock is not None else 0) % 12 or 12
                value = f"{hour:02}" if code == "I" else f"{hour:2}"
            elif code == "M":
                value = f"{clock.minute if clock is not None else 0:02}"
            elif code == "S":
                value = f"{clock.second if clock is not None else 0:02}"
            elif code == "p":
                value = periods[1] if clock is not None and clock.hour >= 12 else periods[0]
            elif code == "f":
                value = f"{clock.microsecond if clock is not None else 0:06}"
            elif code in (":z", "z"):
                offset = clock.utcoffset() if clock is not None else None
                value = _format_offset(offset, ":" if code == ":z" else "")
            elif code == "Z":
                value = (clock.tzname() or "") if clock is not None else ""
            elif code == "n":
                value = "\n"
            elif code == "t":
                value = "\t"
            elif code == "%":
                value = "%"
            else:
                return match.group(0)

            values[code] = value
            return value

        result = _STRFTIME_DIRECTIVE_RE.sub(_replace_directive, fmt)

        if locale == "fa":
            result = digits.en_to_fa(result)

        return result

    def _compare(self, other):
        assert isinstance(other, JalaliDate)

        t1 = (self._year, self._month, self._day)
        t2 = (other._year, other._month, other._day)

        return (t1 > t2) - (t1 < t2)

    def _compare_date(self, other):
        """Compare with a datetime.date (or datetime) operand without building a JalaliDate."""
        t1 = (self._year, self._month, self._day)
        t2 = _jalali_from_days(other.toordinal() - _EPOCH_ORDINAL)

        return (t1 > t2) - (t1 < t2)

    def _compare_to(self, other):
        """Three-way compare with a plain date operand, or None for any other type.

        As in the standard library, a date never compares or subtracts with a
        datetime, so JalaliDateTime and datetime.datetime are not dates here.
        """
        if isinstance(other, JalaliDate):
            if isinstance(other, JalaliDateTime):
                return None
            return self._compare(other)
        if isinstance(other, date) and not isinstance(other, dt):
            return self._compare_date(other)
        return None

    def __eq__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c == 0

    def __le__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c <= 0

    def __lt__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c < 0

    def __ge__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c >= 0

    def __gt__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c > 0

    def __add__(self, other):
        "Add a date to a timedelta."
        if not isinstance(other, timedelta):
            return NotImplemented

        o = self.toordinal() + other.days
        if 0 < o <= _MAXORDINAL:
            return type(self).fromordinal(o)

        raise OverflowError("result out of range")

    __radd__ = __add__

    def __sub__(self, other):
        if isinstance(other, timedelta):
            return self + timedelta(-other.days)

        if isinstance(other, JalaliDate) and not isinstance(other, JalaliDateTime):
            return timedelta(self.toordinal() - other.toordinal())

        if isinstance(other, date) and not isinstance(other, dt):
            return timedelta(self.toordinal() - (other.toordinal() - _EPOCH_ORDINAL))

        return NotImplemented

    @classmethod
    def strptime(cls, data_string: str, fmt: str, locale: str = "en"):
        """Parse a Jalali date using English or Persian names and digits."""
        fields = cls._strptime_fields(data_string, fmt, locale, date_only=True)
        year, month, day = cls._strptime_date_fields(fields)
        return cls(year, month, day, locale=locale)

    @classmethod
    def _strptime_fields(cls, data_string, fmt, locale, *, date_only):
        for index, arg in enumerate((data_string, fmt), 1):
            if not isinstance(arg, str):
                raise TypeError(f"strptime() argument {index} must be str, not {type(arg).__name__}")

        if locale not in _LOCALES:
            raise ValueError("locale must be 'en' or 'fa'")

        if locale == "fa":
            data_string = digits.fa_to_en(data_string)

        month_names = MONTH_NAMES_EN if locale == "en" else MONTH_NAMES_FA
        month_abbr = MONTH_NAMES_ABBR_EN if locale == "en" else MONTH_NAMES_ABBR_FA
        weekday_names = WEEKDAY_NAMES_EN if locale == "en" else WEEKDAY_NAMES_FA
        weekday_abbr = WEEKDAY_NAMES_ABBR_EN if locale == "en" else WEEKDAY_NAMES_ABBR_FA
        periods = ("AM", "PM") if locale == "en" else ("ق.ظ", "ب.ظ")
        colon_offset = r"(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?"
        basic_offset = r"(?:[01]\d|2[0-3])[0-5]\d(?:[0-5]\d(?:\.\d{1,6})?)?"
        day = r"(?:3[01]|[12]\d|0?[1-9]| [1-9])"
        patterns = {
            "%Y": r"(?P<Y>\d{4})",
            "%y": r"(?P<y>\d{2})",
            "%m": r"(?P<m>1[0-2]|0?[1-9])",
            "%d": f"(?P<d>{day})",
            "%e": f"(?P<e>{day})",
            "%j": r"(?P<j>36[0-6]|3[0-5]\d|[12]\d\d|0[1-9]\d|00[1-9]|[1-9]\d|0?[1-9])",
            "%w": r"(?P<w>[0-6])",
            "%U": r"(?P<U>5[0-4]|[0-4]\d|\d)",
            "%W": r"(?P<W>5[0-4]|[0-4]\d|\d)",
            "%G": r"(?P<G>\d{4})",
            "%V": r"(?P<V>5[0-4]|[1-4]\d|0?[1-9])",
            "%u": r"(?P<u>[1-7])",
            "%b": cls._seqToRE(month_abbr[1:], "b"),
            "%B": cls._seqToRE(month_names[1:], "B"),
            "%a": cls._seqToRE(weekday_abbr, "a"),
            "%A": cls._seqToRE(weekday_names, "A"),
            "%H": r"(?P<H>2[0-3]|[01]\d|\d| \d)",
            "%k": r"(?P<H>2[0-3]|[01]\d|\d| \d)",
            "%I": r"(?P<I>1[0-2]|0?[1-9]| [1-9])",
            "%l": r"(?P<I>1[0-2]|0?[1-9]| [1-9])",
            "%p": cls._seqToRE(periods, "p"),
            "%M": r"(?P<M>[0-5]\d|\d)",
            "%S": r"(?P<S>6[01]|[0-5]\d|\d)",
            "%f": r"(?P<f>\d{1,6})",
            "%z": rf"(?P<z>[+-](?:{colon_offset}|{basic_offset})|(?-i:Z))?",
            "%:z": rf"(?P<colon_z>[+-]{colon_offset}|(?-i:Z))?",
            "%Z": r"(?P<Z>[A-Za-z_/\-]+)",
            "%n": r"\s*",
            "%t": r"\s*",
            "%%": "%",
        }
        aliases = {
            "F": "%Y-%m-%d",
            "D": "%m/%d/%y",
            "T": "%H:%M:%S",
            "R": "%H:%M",
            "r": "%I:%M:%S %p",
            "x": "%Y/%m/%d",
            "X": "%H:%M:%S",
            "c": "%a %b %d %Y" if date_only else "%A %d %B %Y %H:%M:%S",
        }
        original_fmt = fmt
        fmt = _STRFTIME_DIRECTIVE_RE.sub(lambda m: aliases.get(m[1], m[0]), fmt)
        pattern = []
        for token in re.findall(r"%:z|%.|%|[^%]+", fmt, re.DOTALL):
            if token.startswith("%"):
                if len(token) == 1:
                    raise ValueError(f"stray % in format {original_fmt!r}")
                if token not in patterns:
                    raise ValueError(f"{token[1:]!r} is a bad directive in format {original_fmt!r}")
                pattern.append(patterns[token])
            else:
                # As in CPython, any run of whitespace matches one or more whitespace characters.
                pattern.append(r"\s+".join(re.escape(part) for part in re.split(r"\s+", token)))

        regex = re.compile("".join(pattern), re.IGNORECASE)
        if not {"Y", "y", "G"}.intersection(regex.groupindex):
            if "d" in regex.groupindex:
                raise ValueError("Day of month directive '%d' requires a year")
            if "e" in regex.groupindex:
                warnings.warn(
                    "Parsing a day of month without a year with %e is deprecated", DeprecationWarning, stacklevel=3
                )

        match = regex.fullmatch(data_string)
        if match is None:
            raise ValueError(f"time data {data_string!r} does not match format {original_fmt!r}")

        fields = {}
        for key, value in match.groupdict().items():
            if value is None:
                continue
            if key == "y":
                yy = int(value)
                fields["Y"] = 1300 + yy if yy > 70 else 1400 + yy
            elif key in ("b", "B"):
                names = month_abbr if key == "b" else month_names
                fields["m"] = names.index(value.capitalize() if locale == "en" else value)
            elif key in ("a", "A"):
                names = weekday_abbr if key == "a" else weekday_names
                fields["w"] = [name.casefold() for name in names].index(value.casefold())
            elif key == "u":
                fields["w"] = int(value) - 1
            elif key == "p":
                fields["pm"] = value.casefold() == periods[1].casefold()
            elif key == "f":
                fields["f"] = int(value.ljust(6, "0"))
            elif key in ("z", "colon_z"):
                fields["z"] = value
            elif key == "Z":
                fields["Z"] = value
            else:
                fields[key] = int(value)
        return fields

    @classmethod
    def _strptime_date_fields(cls, fields):
        weekday = fields.get("w")
        # Same ambiguity rules and messages as CPython's _strptime.
        if "G" in fields:
            if "j" in fields:
                raise ValueError(
                    "Day of the year directive '%j' is not compatible with ISO year directive '%G'. Use '%Y' instead."
                )
            if "V" not in fields or weekday is None:
                raise ValueError(
                    "ISO year directive '%G' must be used with the ISO week directive '%V' "
                    "and a weekday directive ('%A', '%a', '%w', or '%u')."
                )
            result = JalaliDate.fromisocalendar(fields["G"], fields["V"], weekday + 1)
            return result.year, result.month, result.day
        if "V" in fields:
            if "Y" not in fields or weekday is None:
                raise ValueError(
                    "ISO week directive '%V' must be used with the ISO year directive '%G' "
                    "and a weekday directive ('%A', '%a', '%w', or '%u')."
                )
            raise ValueError(
                "ISO week directive '%V' is incompatible with the year directive '%Y'. Use the ISO year '%G' instead."
            )

        year = fields.get("Y", 1)
        day_of_year = fields.get("j")
        week = fields.get("U", fields.get("W"))
        if day_of_year is None and week is not None and weekday is not None:
            day_of_year = (week - 1) * 7 + weekday + 1 - JalaliDate(year, 1, 1).weekday()
            if day_of_year <= 0:
                # A week-0 weekday before 1 Farvardin falls in the previous year.
                year -= 1
                day_of_year += 365 + cls.is_leap(year)
        if day_of_year is not None:
            if not 1 <= day_of_year <= 365 + cls.is_leap(year):
                raise ValueError(f"Day of year {day_of_year} is out of range for year {year}")
            result = JalaliDate.fromordinal(_days_before_year(year) + day_of_year)
            return result.year, result.month, result.day

        return year, fields.get("m", 1), fields.get("d", fields.get("e", 1))

    @staticmethod
    def _seqToRE(to_convert, directive):
        to_convert = sorted(to_convert, key=len, reverse=True)
        regex = "|".join(re_escape(stuff) for stuff in to_convert)
        return f"(?P<{directive}>{regex})"


JalaliDate.min = JalaliDate(MINYEAR, 1, 1)
JalaliDate.max = JalaliDate(MAXYEAR, 12, JalaliDate.days_in_month(12, MAXYEAR))

_tzinfo_class = tzinfo


class JalaliDateTime(JalaliDate):
    __slots__ = JalaliDate.__slots__ + ("_hour", "_minute", "_second", "_microsecond", "_tzinfo", "_fold")

    min: ClassVar["JalaliDateTime"]
    max: ClassVar["JalaliDateTime"]

    resolution = timedelta(microseconds=1)

    def __init__(
        self,
        year,
        month=None,
        day=None,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
        tzinfo=None,
        locale="en",
        *,
        fold=0,
    ):
        if isinstance(year, JalaliDateTime) and month is None:
            month = year.month
            day = year.day
            hour = year.hour
            minute = year.minute
            second = year.second
            microsecond = year.microsecond
            if tzinfo is None:
                tzinfo = year.tzinfo
            fold = year.fold
            locale = year.locale
            year = year.year

        elif isinstance(year, dt) and month is None:
            j_year, month, day = _jalali_from_days(year.toordinal() - _EPOCH_ORDINAL)
            hour = year.hour
            minute = year.minute
            second = year.second
            microsecond = year.microsecond

            if tzinfo is None:
                tzinfo = year.tzinfo

            fold = year.fold
            year = j_year

        elif (isinstance(year, bytes) and len(year) == 10) or (isinstance(year, str) and year.startswith("[", 0, 1)):
            self.__setstate__(year, month)

            year = self._year
            month = self._month
            day = self._day
            hour = self._hour
            minute = self._minute
            second = self._second
            microsecond = self._microsecond
            tzinfo = self._tzinfo
            fold = self._fold

        super().__init__(year, month, day, locale)
        self._check_tzinfo_arg(tzinfo)
        hour, minute, second, microsecond, fold = self._check_time_fields(hour, minute, second, microsecond, fold)

        self._hour = hour
        self._minute = minute
        self._second = second
        self._microsecond = microsecond
        self._tzinfo = tzinfo
        self._fold = fold

    @staticmethod
    def _check_time_fields(hour, minute, second, microsecond, fold=0):
        """Validate time fields like datetime.datetime and return them as plain ints."""
        hour = _index(hour)
        minute = _index(minute)
        second = _index(second)
        microsecond = _index(microsecond)
        fold = _index(fold)

        if not 0 <= hour <= 23:
            raise ValueError(f"hour must be in 0..23, not {hour}")

        if not 0 <= minute <= 59:
            raise ValueError(f"minute must be in 0..59, not {minute}")

        if not 0 <= second <= 59:
            raise ValueError(f"second must be in 0..59, not {second}")

        if not 0 <= microsecond <= 999999:
            raise ValueError(f"microsecond must be in 0..999999, not {microsecond}")

        if fold not in (0, 1):
            raise ValueError(f"fold must be either 0 or 1, not {fold}")

        return hour, minute, second, microsecond, fold

    @property
    def hour(self) -> int:
        """
        Get the hour component of the datetime.

        Returns:
            int: The hour component of the datetime.
        """
        return self._hour

    @property
    def minute(self) -> int:
        """
        Get the minute component of the datetime.

        Returns:
            int: The minute component of the datetime.
        """
        return self._minute

    @property
    def second(self) -> int:
        """
        Get the second component of the time.

        Returns:
            int: The second component of the time.
        """
        return self._second

    @property
    def microsecond(self) -> int:
        """
        Returns the microsecond component of the datetime.

        Returns:
            int: The microsecond component of the datetime.
        """
        return self._microsecond

    @property
    def tzinfo(self):
        """
        Returns the time zone information associated with this datetime object.

        :return: The time zone information.
        :rtype: tzinfo
        """
        return self._tzinfo

    @property
    def fold(self) -> int:
        """
        Returns the fold attribute (PEP 495), used to disambiguate wall times
        that occur twice, e.g. during a daylight saving time transition.

        Returns:
            int: 0 or 1.
        """
        return self._fold

    @classmethod
    def fromtimestamp(cls, t: _Timestamp, tz=None):
        """Return the Jalali datetime for a real-valued POSIX timestamp."""
        return cls(dt.fromtimestamp(_timestamp_value(t), tz))

    @classmethod
    def utcfromtimestamp(cls, t):
        warnings.warn(
            "JalaliDateTime.utcfromtimestamp() is deprecated and scheduled for removal in a future version. "
            "Use timezone-aware objects to represent datetimes in UTC: JalaliDateTime.fromtimestamp(t, tz=timezone.utc).",
            DeprecationWarning,
            stacklevel=2,
        )
        # Like datetime.utcfromtimestamp(), the result is naive UTC.
        return cls.fromtimestamp(t, tz=timezone.utc).replace(tzinfo=None)

    def date(self):
        return JalaliDate(self.year, self.month, self.day).to_gregorian()

    def jalali_date(self):
        return JalaliDate(self.year, self.month, self.day)

    def jdate(self):
        return self.jalali_date()

    def time(self):
        return _time(self.hour, self.minute, self.second, self.microsecond, fold=self.fold)

    def timetz(self):
        return _time(self.hour, self.minute, self.second, self.microsecond, self.tzinfo, fold=self.fold)

    def replace(
        self,
        year=None,
        month=None,
        day=None,
        hour=None,
        minute=None,
        second=None,
        microsecond=None,
        tzinfo=True,
        locale=None,
        *,
        fold=None,
    ):

        if year is None:
            year = self.year

        if month is None:
            month = self.month

        if day is None:
            day = self.day

        if hour is None:
            hour = self.hour

        if minute is None:
            minute = self.minute

        if second is None:
            second = self.second

        if microsecond is None:
            microsecond = self.microsecond

        if tzinfo is True:
            tzinfo = self.tzinfo

        if locale is None:
            locale = self.locale

        if fold is None:
            fold = self.fold

        return type(self)(year, month, day, hour, minute, second, microsecond, tzinfo, locale, fold=fold)

    @classmethod
    def now(cls, tz=None):
        return cls(dt.now(tz))

    @classmethod
    def today(cls):
        return cls.now()

    @classmethod
    def utcnow(cls):
        warnings.warn(
            "JalaliDateTime.utcnow() is deprecated and scheduled for removal in a future version. "
            "Use timezone-aware objects to represent datetimes in UTC: JalaliDateTime.now(timezone.utc).",
            DeprecationWarning,
            stacklevel=2,
        )
        # Like datetime.utcnow(), the result is naive UTC.
        return cls(dt.now(tz=timezone.utc).replace(tzinfo=None))

    @classmethod
    def fromisoformat(cls, date_string: str):
        """Construct a datetime from a string in one of the ISO 8601 formats."""
        if not isinstance(date_string, str):
            raise TypeError("fromisoformat: argument must be str")

        if len(date_string) < 7:
            raise ValueError(f"Invalid isoformat string: {date_string!r}")

        normalized = digits.fa_to_en(date_string)
        try:
            separator = cls._find_isoformat_datetime_separator(normalized)
            date_components = cls._parse_isoformat_date(normalized[:separator])
            time_components = [0, 0, 0, 0, None]
            if separator < len(normalized):
                time_components = cls._parse_isoformat_time(normalized[separator + 1 :])
        except _IsoFormatError:
            raise ValueError(f"Invalid isoformat string: {date_string!r}") from None

        if time_components[0] == 24:
            if any(time_components[1:4]):
                raise ValueError("minute, second, and microsecond must be 0 when hour is 24")
            ordinal = JalaliDate(*date_components).toordinal()
            date_components = list(_jalali_from_days(ordinal + 1))
            time_components[0] = 0
        return cls(*(date_components + time_components))

    @classmethod
    def _find_isoformat_datetime_separator(cls, dtstr: str):
        # See the comment in _datetimemodule.c:_find_isoformat_datetime_separator
        len_dtstr = len(dtstr)
        if len_dtstr == 7:
            return 7

        assert len_dtstr > 7
        date_separator = "-"
        week_indicator = "W"

        if dtstr[4] == date_separator:
            if dtstr[5] == week_indicator:
                if len_dtstr > 8 and dtstr[8] == date_separator:
                    if len_dtstr == 9:
                        raise _IsoFormatError("Invalid ISO string")
                    if len_dtstr > 10 and _is_ascii_digit(dtstr[10]):
                        # This is as far as we need to resolve the ambiguity for
                        # the moment - if we have YYYY-Www-##, the separator is
                        # either a hyphen at 8 or a number at 10.
                        #
                        # We'll assume it's a hyphen at 8 because it's way more
                        # likely that someone will use a hyphen as a separator than
                        # a number, but at this point it's really best effort
                        # because this is an extension of the spec anyway.
                        # TODO(pganssle): Document this
                        return 8
                    return 10
                else:
                    # YYYY-Www (8)
                    return 8
            else:
                # YYYY-MM-DD (10)
                return 10
        else:
            if dtstr[4] == week_indicator:
                # YYYYWww (7) or YYYYWwwd (8)
                idx = 7
                while idx < len_dtstr:
                    if not _is_ascii_digit(dtstr[idx]):
                        break
                    idx += 1

                if idx < 9:
                    return idx

                if idx % 2 == 0:
                    # If the index of the last number is even, it's YYYYWwwd
                    return 7
                else:
                    return 8
            else:
                # YYYYMMDD (8)
                return 8

    @classmethod
    def _parse_isoformat_time(cls, tstr: str):
        zone = re.search(r"[+Z-]", tstr)
        if zone is None:
            return [*cls._parse_hh_mm_ss_ff(tstr), None]

        parts = cls._parse_hh_mm_ss_ff(tstr[: zone.start()])
        return [*parts, cls._parse_offset(tstr[zone.start() :])]

    @classmethod
    def _parse_offset(cls, value: str) -> timezone:
        if value == "Z":
            return timezone.utc
        if value[0] not in "+-":
            raise _IsoFormatError("Invalid UTC offset")
        hour, minute, second, microsecond = cls._parse_hh_mm_ss_ff(value[1:])
        cls._check_time_fields(hour, minute, second, microsecond)
        offset = timedelta(hours=hour, minutes=minute, seconds=second, microseconds=microsecond)
        return timezone(-offset if value[0] == "-" else offset)

    @staticmethod
    def _parse_hh_mm_ss_ff(tstr: str):
        match = _ISO_TIME.fullmatch(tstr)
        if match is None:
            raise _IsoFormatError("Invalid ISO time")
        fraction = (match["fraction"] or "")[:6].ljust(6, "0")
        return [int(match["hour"]), int(match["minute"] or 0), int(match["second"] or 0), int(fraction)]

    @staticmethod
    def _check_tzinfo_arg(tz):
        if tz is not None and not isinstance(tz, tzinfo):
            raise TypeError(f"tzinfo argument must be None or of a tzinfo subclass, not type {type(tz).__name__!r}")

    @classmethod
    def combine(cls, jdate, time_v, tzinfo=_INHERIT_TZ):
        """Combine a Jalali date and a time, optionally overriding its time zone."""
        if not isinstance(jdate, JalaliDate):
            raise TypeError("date argument must be a JalaliDate instance")

        if not isinstance(time_v, _time):
            raise TypeError("time argument must be a time instance")

        return cls(
            jdate.year,
            jdate.month,
            jdate.day,
            time_v.hour,
            time_v.minute,
            time_v.second,
            time_v.microsecond,
            time_v.tzinfo if tzinfo is _INHERIT_TZ else tzinfo,
            fold=time_v.fold,
        )

    def timestamp(self):
        return self.to_gregorian().timestamp()

    def utctimetuple(self):
        "Return UTC time tuple compatible with time.gmtime()."
        return self.to_gregorian().utctimetuple()

    def astimezone(self, tz=None):
        """
        Convert the current JalaliDateTime to another timezone.

        This method returns a new JalaliDateTime object representing the same
        time instant in a different timezone. The returned object will have
        its `tzinfo` attribute set to the new timezone.

        Parameters:
        tz (tzinfo, optional): The timezone to convert the JalaliDateTime to.
                            If `None`, the method will use the system's local timezone.
                            The `tz` parameter must be an instance of a subclass of `datetime.tzinfo`.

        Returns:
        JalaliDateTime: A new JalaliDateTime object with the same time instant in the specified timezone.

        Raises:
        TypeError: If the `tz` parameter is not `None` and is not an instance of a subclass of `datetime.tzinfo`.

        Example:
        >>> from datetime import timezone, timedelta
        >>> jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=3)))
        >>> jdt_utc = jdt.astimezone(timezone.utc)
        >>> print(jdt_utc)
        JalaliDateTime(1400, 1, 1, 9, 30, 45, tzinfo=datetime.timezone.utc)

        >>> new_tz = timezone(timedelta(hours=5))
        >>> jdt_new_tz = jdt.astimezone(new_tz)
        >>> print(jdt_new_tz)
        JalaliDateTime(1400, 1, 1, 17, 30, 45, tzinfo=datetime.timezone(datetime.timedelta(seconds=18000)))
        """
        return type(self)(self.to_gregorian().astimezone(tz))

    def ctime(self):
        month_names = MONTH_NAMES_EN if self.locale == "en" else MONTH_NAMES_FA
        day_names = WEEKDAY_NAMES_EN if self.locale == "en" else WEEKDAY_NAMES_FA

        c = "%s %02d %s %d %02d:%02d:%02d" % (
            day_names[self.weekday()],
            self.day,
            month_names[self.month],
            self.year,
            self.hour,
            self.minute,
            self.second,
        )

        if self.locale == "fa":
            c = digits.en_to_fa(c)

        return c

    def isoformat(self, sep="T", timespec="auto") -> str:
        if not isinstance(sep, str) or len(sep) != 1:
            raise TypeError("sep must be a single character")
        return f"{self.year:04}-{self.month:02}-{self.day:02}{sep}{self._format_time(timespec)}" + _format_offset(
            self.utcoffset(), ":"
        )

    def _format_time(self, timespec):
        # Mirrors the timespec handling of datetime.datetime.isoformat()
        # (Python 3.6+).
        if not isinstance(timespec, str):
            raise TypeError(f"isoformat() argument 'timespec' must be str, not {type(timespec).__name__}")

        if timespec == "auto":
            timespec = "microseconds" if self._microsecond else "seconds"

        hour = self._hour
        minute = self._minute
        second = self._second

        if timespec == "hours":
            return "%02d" % hour

        if timespec == "minutes":
            return "%02d:%02d" % (hour, minute)

        if timespec == "seconds":
            return "%02d:%02d:%02d" % (hour, minute, second)

        if timespec == "milliseconds":
            return "%02d:%02d:%02d.%03d" % (hour, minute, second, self._microsecond // 1000)

        if timespec == "microseconds":
            return "%02d:%02d:%02d.%06d" % (hour, minute, second, self._microsecond)

        raise ValueError(f"Unknown timespec value: {timespec!r}")

    def utcoffset(self):
        if self._tzinfo is None:
            return None

        # tzinfo methods receive the equivalent Gregorian datetime, which
        # carries the same tzinfo and fold.
        offset = self._tzinfo.utcoffset(self.to_gregorian())
        self.check_utc_offset("utcoffset", offset)
        return offset

    def tzname(self):
        if self._tzinfo is None:
            return None

        name = self._tzinfo.tzname(self.to_gregorian())
        if name is not None and not isinstance(name, str):
            raise TypeError("tzinfo.tzname() must return None or string, not '%s'" % type(name))

        return name

    def dst(self):
        """Return the DST adjustment as returned by tzinfo.dst(), or None for a naive datetime.

        As with datetime.datetime, fixed-offset datetime.timezone instances return None.
        """
        if self._tzinfo is None:
            return None

        offset = self._tzinfo.dst(self.to_gregorian())
        self.check_utc_offset("dst", offset)
        return offset

    @staticmethod
    def check_utc_offset(name, offset):
        assert name in ("utcoffset", "dst")

        if offset is None:
            return

        if not isinstance(offset, timedelta):
            raise TypeError("tzinfo.%s() must return None " "or timedelta, not '%s'" % (name, type(offset)))

        if not -timedelta(1) < offset < timedelta(1):
            raise ValueError(
                "%s()=%s, must be strictly between" " -timedelta(hours=24) and timedelta(hours=24)" % (name, offset)
            )

    @classmethod
    def to_jalali(
        cls,
        year,
        month=None,
        day=None,
        hour=None,
        minute=None,
        second=None,
        microsecond=None,
        tzinfo=None,
    ):
        """
        Convert a Gregorian date or datetime to a Jalali (Persian) datetime.

        This method converts a given Gregorian date or datetime to its corresponding
        Jalali (Persian) date or datetime. The conversion considers all date and time
        components, including year, month, day, hour, minute, second, and microsecond.

        Parameters:
        year (int or datetime): The year of the Gregorian date, or a datetime object.
        month (int, optional): The month of the Gregorian date.
        day (int, optional): The day of the Gregorian date.
        hour (int, optional): The hour of the Gregorian datetime.
        minute (int, optional): The minute of the Gregorian datetime.
        second (int, optional): The second of the Gregorian datetime.
        microsecond (int, optional): The microsecond of the Gregorian datetime.
        tzinfo (tzinfo, optional): The timezone information.

        Returns:
        JalaliDateTime: A JalaliDateTime object representing the corresponding Jalali date and time.

        Example:
        >>> g_date = datetime(2021, 3, 21, 15, 30, 45)
        >>> j_date = JalaliDateTime.to_jalali(g_date)
        >>> print(j_date)
        JalaliDateTime(1400, 1, 1, 15, 30, 45)

        >>> j_date = JalaliDateTime.to_jalali(2021, 3, 21, 15, 30, 45)
        >>> print(j_date)
        JalaliDateTime(1400, 1, 1, 15, 30, 45)
        """
        fold = 0
        if month is None and isinstance(year, dt):
            month = year.month
            day = year.day
            hour = year.hour
            minute = year.minute
            second = year.second
            microsecond = year.microsecond
            tzinfo = year.tzinfo
            fold = year.fold
            year = year.year

        j_date = JalaliDate.to_jalali(year, month, day)

        hour = 0 if hour is None else hour
        minute = 0 if minute is None else minute
        second = 0 if second is None else second
        microsecond = 0 if microsecond is None else microsecond

        return cls.combine(
            j_date,
            _time(hour=hour, minute=minute, second=second, microsecond=microsecond, tzinfo=tzinfo, fold=fold),
        )

    def to_gregorian(self):
        """
        Convert a Jalali (Persian) datetime to a Gregorian datetime.

        This method converts the current Jalali (Persian) datetime instance to its
        corresponding Gregorian datetime. It considers both date and time components,
        including year, month, day, hour, minute, second, microsecond, and timezone.

        Returns:
        datetime: A datetime.datetime object representing the corresponding Gregorian datetime.

        Example:
        >>> j_datetime = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        >>> g_datetime = j_datetime.to_gregorian()
        >>> print(g_datetime)
        2021-03-21 15:30:45
        """
        g_date = super().to_gregorian()

        return dt.combine(
            g_date,
            _time(
                hour=self._hour,
                minute=self._minute,
                second=self._second,
                microsecond=self._microsecond,
                tzinfo=self._tzinfo,
                fold=self._fold,
            ),
        )

    @classmethod
    def strptime(cls, data_string: str, fmt: str, locale: str = "en"):
        """Parse a Jalali datetime using English or Persian names and digits."""
        fields = cls._strptime_fields(data_string, fmt, locale, date_only=False)
        year, month, day = cls._strptime_date_fields(fields)
        hour = fields.get("H", 0)
        # As in CPython, %p only affects %I; on its own it is ignored.
        if "I" in fields:
            hour = fields["I"] % 12 + (12 if fields.get("pm") else 0)

        tz: Optional[tzinfo] = None
        if "z" in fields:
            tz = cls._parse_offset(fields["z"])
            if "Z" in fields:
                # CPython names the fixed offset after %Z when both are given.
                tz = timezone(tz.utcoffset(None), fields["Z"])
        elif "Z" in fields:
            try:
                tz = ZoneInfo(fields["Z"])
            except (KeyError, ValueError):
                raise ValueError(f"Unknown time zone name: {fields['Z']}") from None

        return cls(year, month, day, hour, fields.get("M", 0), fields.get("S", 0), fields.get("f", 0), tz, locale)

    def __repr__(self):
        """Convert to formal string, for repr()."""
        d_datetime = [
            self._year,
            self._month,
            self._day,
            self._hour,
            self._minute,
            self._second,
            self._microsecond,
        ]

        if d_datetime[-1] == 0:
            del d_datetime[-1]

        if d_datetime[-1] == 0:
            del d_datetime[-1]

        s = ", ".join(map(str, d_datetime))
        s = f"{type(self).__qualname__}({s})"

        if self._tzinfo is not None:
            assert s[-1:] == ")"
            s = s[:-1] + ", tzinfo=%r" % self._tzinfo + ")"

        if self._fold:
            assert s[-1:] == ")"
            s = s[:-1] + ", fold=1)"

        return s

    def __str__(self):
        return self.isoformat(sep=" ")

    def __base_compare(self, other):
        assert isinstance(other, JalaliDateTime)

        t1 = (self._year, self._month, self._day, self._hour, self._minute, self._second, self._microsecond)
        t2 = (
            other._year,
            other._month,
            other._day,
            other._hour,
            other._minute,
            other._second,
            other._microsecond,
        )

        return (t1 > t2) - (t1 < t2)

    def _cmp(self, other, allow_mixed=False):
        """
        Compare the current JalaliDateTime object with another JalaliDateTime object.

        This method compares two JalaliDateTime objects, taking into account their
        timezone offsets. It returns:
        - 0 if both objects represent the same point in time.
        - 1 if the current object is later than the other.
        - -1 if the current object is earlier than the other.

        Parameters:
        other (JalaliDateTime): The other JalaliDateTime object to compare with.
        allow_mixed (bool, optional): If True, allows comparison between naive and aware datetimes,
                                    returning an arbitrary non-zero value. Defaults to False.

        Returns:
        int: 0 if both objects represent the same time, 1 if the current object is later,
            -1 if the current object is earlier.

        Raises:
        TypeError: If trying to compare naive and aware datetimes when allow_mixed is False.

        Example:
        >>> jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        >>> jdt2 = JalaliDateTime(1400, 1, 1, 13, 30, 45, tzinfo=timezone.utc)
        >>> jdt1._cmp(jdt2)
        -1
        >>> jdt2._cmp(jdt1)
        1
        >>> jdt1._cmp(jdt1)
        0
        """
        assert isinstance(other, JalaliDateTime)

        mytz = self._tzinfo
        ottz = other.tzinfo
        myoff = otoff = None

        if mytz is ottz:
            base_compare = True
        else:
            myoff = self.utcoffset()
            otoff = other.utcoffset()
            # Assume that allow_mixed means that we are called from __eq__:
            # an ambiguous wall time (where fold changes the offset) never
            # compares equal across zones (PEP 495).
            if allow_mixed:
                if myoff != self.replace(fold=not self.fold).utcoffset():
                    return 2
                if otoff != other.replace(fold=not other.fold).utcoffset():
                    return 2
            base_compare = myoff == otoff

        if base_compare:
            return self.__base_compare(other)

        if myoff is None or otoff is None:
            if allow_mixed:
                return 2  # arbitrary non-zero value
            raise TypeError("can't compare offset-naive and offset-aware datetimes")

        diff = self - other  # this will take offsets into account
        if diff.days < 0:
            return -1

        return diff and 1 or 0

    def _coerce(self, other):
        """Return `other` as a JalaliDateTime when it is a datetime of either calendar, else None."""
        if isinstance(other, JalaliDateTime):
            return other
        if isinstance(other, dt):
            return JalaliDateTime(other)
        return None

    def _compare_to(self, other, allow_mixed=False):
        """Three-way compare like datetime.datetime; None means NotImplemented.

        Dates (JalaliDate or datetime.date) never compare equal to a datetime
        and raise TypeError when ordered against one.
        """
        coerced = self._coerce(other)
        if coerced is not None:
            return self._cmp(coerced, allow_mixed=allow_mixed)
        if not isinstance(other, (JalaliDate, date)):
            return None
        if allow_mixed:
            return 2  # arbitrary non-zero value: a date is never equal to a datetime
        raise TypeError(f"can't compare '{type(self).__name__}' to '{type(other).__name__}'")

    def __eq__(self, other):
        c = self._compare_to(other, allow_mixed=True)
        return NotImplemented if c is None else c == 0

    def __le__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c <= 0

    def __lt__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c < 0

    def __ge__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c >= 0

    def __gt__(self, other):
        c = self._compare_to(other)
        return NotImplemented if c is None else c > 0

    def __add__(self, other):
        if not isinstance(other, timedelta):
            return NotImplemented

        delta = timedelta(
            self.toordinal(),
            hours=self._hour,
            minutes=self._minute,
            seconds=self._second,
            microseconds=self._microsecond,
        )
        delta += other
        hour, rem = divmod(delta.seconds, 3600)
        minute, second = divmod(rem, 60)

        if not 0 < delta.days <= _MAXORDINAL:
            raise OverflowError("result out of range")

        year, month, day = _jalali_from_days(delta.days)
        if type(self) is not JalaliDateTime:
            # As in datetime.datetime, arithmetic preserves subclasses.
            return type(self)(year, month, day, hour, minute, second, delta.microseconds, self._tzinfo)

        # Fast path: the resulting fields are all within their valid
        # ranges, so the instance can be populated directly. As with
        # JalaliDateTime.combine(), the result keeps this instance's
        # tzinfo, uses the default locale, and resets fold to 0.
        result = object.__new__(JalaliDateTime)
        result._year = year
        result._month = month
        result._day = day
        result._locale = "en"
        result._hashcode = -1
        result._hour = hour
        result._minute = minute
        result._second = second
        result._microsecond = delta.microseconds
        result._tzinfo = self._tzinfo
        result._fold = 0
        return result

    __radd__ = __add__

    def __sub__(self, other):
        if isinstance(other, timedelta):
            return self + -other

        other = self._coerce(other)
        if other is None:
            return NotImplemented

        days1 = self.toordinal()
        days2 = other.toordinal()
        secs1 = self._second + self._minute * 60 + self._hour * 3600
        secs2 = other.second + other.minute * 60 + other.hour * 3600
        base = timedelta(days1 - days2, secs1 - secs2, self._microsecond - other.microsecond)

        if self._tzinfo is other.tzinfo:
            return base

        myoff = self.utcoffset()
        otoff = other.utcoffset()
        if myoff == otoff:
            return base

        if myoff is None or otoff is None:
            raise TypeError("can't subtract offset-naive and offset-aware datetimes")

        return base + otoff - myoff

    # Defining __eq__ resets __hash__, so restore the inherited one, which
    # hashes the equivalent Gregorian datetime (honoring fold and offset).
    __hash__ = JalaliDate.__hash__

    def __getstate__(self):
        yhi, ylo = divmod(self._year, 256)
        us2, us3 = divmod(self._microsecond, 256)
        us1, us2 = divmod(us2, 256)
        # fold is encoded in the month byte, as in datetime.datetime (PEP 495)
        month = self._month + 128 * self._fold
        basestate = bytes(
            [
                yhi,
                ylo,
                month,
                self._day,
                self._hour,
                self._minute,
                self._second,
                us1,
                us2,
                us3,
            ]
        )
        if self._tzinfo is None:
            return (basestate,)

        return basestate, self._tzinfo

    def __setstate__(self, string, tzinfo):
        (
            yhi,
            ylo,
            month,
            self._day,
            self._hour,
            self._minute,
            self._second,
            us1,
            us2,
            us3,
        ) = string

        if month > 127:
            self._fold = 1
            self._month = month - 128
        else:
            self._fold = 0
            self._month = month

        self._year = yhi * 256 + ylo
        self._microsecond = (((us1 << 8) | us2) << 8) | us3

        if tzinfo is None or isinstance(tzinfo, _tzinfo_class):
            self._tzinfo = tzinfo
        else:
            raise TypeError("bad tzinfo state arg %r" % tzinfo)

    def __reduce__(self):
        return self.__class__, self.__getstate__()


JalaliDateTime.min = JalaliDateTime(MINYEAR, 1, 1)
JalaliDateTime.max = JalaliDateTime(MAXYEAR, 12, JalaliDate.days_in_month(12, MAXYEAR), 23, 59, 59, 999999)
