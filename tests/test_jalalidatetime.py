import os
import pickle
import time
from datetime import date, datetime
from datetime import time as _time
from datetime import timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from unittest import TestCase
from zoneinfo import ZoneInfo

import pytest

from persiantools import digits
from persiantools.jdatetime import MAXYEAR, MINYEAR, JalaliDate, JalaliDateTime, _is_ascii_digit


class TestJalaliDateTime(TestCase):
    def test_shamsi_to_gregorian(self):
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 14, 0, 0, 0).to_gregorian(),
            datetime(1988, 5, 4, 14, 0, 0, 0),
        )
        self.assertEqual(
            JalaliDateTime(1399, 11, 23, 13, 12, 0, 0).to_gregorian(),
            datetime(2021, 2, 11, 13, 12, 0, 0),
        )
        self.assertEqual(
            JalaliDateTime(1404, 1, 1, 13, 12, 0, 0).to_gregorian(),
            datetime(2025, 3, 21, 13, 12, 0, 0),
        )

    def test_gregorian_to_shamsi(self):
        self.assertEqual(
            JalaliDateTime(datetime(1990, 9, 23, 14, 14, 1, 1111)),
            JalaliDateTime(1369, 7, 1, 14, 14, 1, 1111),
        )
        self.assertEqual(
            JalaliDateTime.to_jalali(datetime(1988, 5, 4, 14, 0, 0, 0)),
            JalaliDateTime(1367, 2, 14, 14, 0, 0, 0),
        )

    def test_base(self):
        self.assertEqual(
            JalaliDateTime(1369, 7, 1, 14, 14, 1, 9111),
            JalaliDateTime(JalaliDateTime(1369, 7, 1, 14, 14, 1, 9111)),
        )
        tehran_tz = timezone(timedelta(hours=3, minutes=30))
        aware_source = JalaliDateTime(1404, 2, 8, 12, 0, 0, tzinfo=tehran_tz)
        self.assertEqual(JalaliDateTime(aware_source).tzinfo, tehran_tz)
        self.assertEqual(JalaliDateTime(aware_source, tzinfo=timezone.utc).tzinfo, timezone.utc)

        fa_source = JalaliDateTime(1400, 1, 1, 12, 0, locale="fa")
        self.assertEqual(JalaliDateTime(fa_source).locale, "fa")
        self.assertEqual(JalaliDateTime(JalaliDate(1400, 1, 1, "fa")).locale, "fa")
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 4, 4444).jalali_date(),
            JalaliDate(1367, 2, 14),
        )

        g = JalaliDateTime.now()
        self.assertEqual(g.time(), _time(g.hour, g.minute, g.second, g.microsecond))

        g = g.replace(tzinfo=ZoneInfo("America/Los_Angeles"))
        self.assertEqual(
            g.timetz(),
            _time(
                g.hour,
                g.minute,
                g.second,
                g.microsecond,
                ZoneInfo("America/Los_Angeles"),
            ),
        )

        self.assertEqual(
            JalaliDateTime.fromtimestamp(578723400, timezone.utc),
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0, timezone.utc),
        )
        with pytest.warns(DeprecationWarning):
            # like datetime.utcfromtimestamp(), the result is naive UTC
            utc = JalaliDateTime.utcfromtimestamp(578723400)
        self.assertIsNone(utc.tzinfo)
        self.assertEqual(utc, JalaliDateTime(1367, 2, 14, 4, 30))

        with pytest.raises(TypeError):
            JalaliDateTime._check_time_fields("20", 1, 61, 1000)

        with pytest.raises(ValueError):
            JalaliDateTime(1367, 2, 14, 25, 0, 0, 0)

        with pytest.raises(ValueError):
            JalaliDateTime(1367, 2, 14, 22, 61, 0, 0)

        with pytest.raises(ValueError):
            JalaliDateTime(1367, 2, 14, 22, 1, 722, 0)

        with pytest.raises(ValueError):
            JalaliDateTime(1367, 2, 14, 22, 1, 0, 1000000)

    def test_timetuple(self):
        self.assertEqual(
            JalaliDateTime(1398, 3, 17, 18, 36, 30, 811090).timetuple(),
            time.struct_time((2019, 6, 7, 18, 36, 30, 4, 158, -1)),
        )
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 14, 0, 0, 0).utctimetuple(),
            time.struct_time((1988, 5, 4, 14, 0, 0, 2, 125, 0)),
        )

    def test_check_utc_offset(self):
        JalaliDateTime.check_utc_offset("utcoffset", None)
        JalaliDateTime.check_utc_offset("dst", None)

        offset = timedelta(minutes=30)
        JalaliDateTime.check_utc_offset("utcoffset", offset)
        JalaliDateTime.check_utc_offset("dst", offset)

        with pytest.raises(AssertionError):
            JalaliDateTime.check_utc_offset("invalid", timedelta(minutes=30))

        with pytest.raises(TypeError):
            JalaliDateTime.check_utc_offset("utcoffset", 30)

        JalaliDateTime.check_utc_offset("dst", timedelta(seconds=61))
        for offset in (timedelta(days=1), -timedelta(days=1)):
            with pytest.raises(ValueError):
                JalaliDateTime.check_utc_offset("utcoffset", offset)

    def test_others(self):
        self.assertTrue(JalaliDateTime.fromtimestamp(time.time() - 10) <= JalaliDateTime.now())
        self.assertEqual(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0, timezone.utc).timestamp(), 578723400)
        self.assertEqual(
            JalaliDateTime.fromtimestamp(578723400, timezone.utc),
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0, timezone.utc),
        )
        self.assertEqual(JalaliDateTime(1367, 2, 14, 4, 30, 4, 4444).jdate(), JalaliDate(1367, 2, 14))
        self.assertEqual(JalaliDateTime(1367, 2, 14, 4, 30, 4, 4444).date(), date(1988, 5, 4))
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0).replace(tzinfo=timezone.utc).__repr__(),
            "JalaliDateTime(1367, 2, 14, 4, 30, tzinfo=datetime.timezone.utc)",
        )
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 4, 4444).replace(year=1395, day=3, minute=59),
            JalaliDateTime(1395, 2, 3, 4, 59, 4, 4444),
        )

        self.assertEqual(JalaliDateTime.now(timezone.utc).tzname(), "UTC")
        self.assertIsNone(JalaliDateTime.today().tzname())
        self.assertIsNone(JalaliDateTime.today().dst())

        # datetime.timezone has no DST information, so dst() is None like datetime.datetime
        dt = JalaliDateTime(1367, 2, 14, 4, 30, 0, 0, timezone.utc)
        self.assertIsNone(dt.dst())
        self.assertIsNone(dt.to_gregorian().dst())

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0).ctime(),
            "Chaharshanbeh 14 Ordibehesht 1367 04:30:00",
        )
        self.assertEqual(
            JalaliDateTime(1396, 7, 27, 21, 48, 0, 0).ctime(),
            "Panjshanbeh 27 Mehr 1396 21:48:00",
        )
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0).replace(locale="fa").ctime(),
            "چهارشنبه ۱۴ اردیبهشت ۱۳۶۷ ۰۴:۳۰:۰۰",
        )
        self.assertEqual(
            JalaliDateTime(1397, 12, 1, 23, 32, 0, 0).replace(locale="fa").ctime(),
            "چهارشنبه ۰۱ اسفند ۱۳۹۷ ۲۳:۳۲:۰۰",
        )

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 1, timezone.utc).isoformat(),
            "1367-02-14T04:30:00.000001+00:00",
        )
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 1, timezone.utc).__str__(),
            "1367-02-14 04:30:00.000001+00:00",
        )

    def test_dst_fixed_offset_is_none(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 0, 0, tzinfo=timezone(timedelta(hours=3)))
        assert jdt.dst() is None
        assert jdt.dst() == jdt.to_gregorian().dst()

    def test_tzname_fixed_offset(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 0, 0, tzinfo=timezone(timedelta(hours=-4, minutes=-45)))
        # stdlib datetime.timezone tzname format is "UTC±HH:MM"
        assert jdt.tzname() == "UTC-04:45"

    def test_strptime_Z_with_zoneinfo(self):
        # 1402-01-01 (2023-03-21) after Iran removed DST; Asia/Tehran is fixed +03:30
        s = "1402-01-01 12:00:00 Asia/Tehran"
        fmt = "%Y-%m-%d %H:%M:%S %Z"
        jdt = JalaliDateTime.strptime(s, fmt)
        assert isinstance(jdt.tzinfo, ZoneInfo)
        assert jdt.utcoffset() == timedelta(hours=3, minutes=30)

    def test_strptime_Z_invalid_name(self):
        s = "1400-01-01 12:00:00 Mars/Phobos"
        fmt = "%Y-%m-%d %H:%M:%S %Z"
        with pytest.raises(ValueError):
            JalaliDateTime.strptime(s, fmt)

    def test_operators(self):
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) + timedelta(days=30, seconds=15, milliseconds=1),
            JalaliDateTime(1367, 3, 13, 4, 30, 15, 1000),
        )
        self.assertEqual(
            JalaliDateTime(1397, 12, 27, 4, 30, 0, 0) + timedelta(days=4),
            JalaliDateTime(1398, 1, 2, 4, 30, 0, 0),
        )
        self.assertEqual(
            JalaliDateTime(1395, 2, 14, 4, 30, 0, 0) - JalaliDateTime(1367, 2, 14, 4, 30, 0, 0),
            timedelta(days=10226),
        )
        self.assertEqual(
            JalaliDateTime(1395, 2, 14, 4, 30, 0, 0) - datetime(1988, 5, 4, 4, 30, 0, 0),
            timedelta(days=10226),
        )
        self.assertEqual(
            JalaliDateTime(1395, 4, 16, 20, 14, 30, 0) - timedelta(days=1, seconds=31),
            JalaliDateTime(1395, 4, 15, 20, 13, 59, 0),
        )

        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == JalaliDateTime(1367, 2, 14, 4, 30, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == datetime(1988, 5, 4, 4, 30, 0, 0))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == date(1988, 5, 4))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == JalaliDate(1988, 5, 4))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) != JalaliDateTime(1367, 2, 14, 4, 30, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) != datetime(1989, 5, 4, 4, 30, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) != date(1988, 5, 4))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) != JalaliDate(1367, 5, 5))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) < JalaliDateTime(1369, 7, 1, 1, 0, 0, 0))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) < datetime(1988, 5, 4, 4, 30, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) < JalaliDateTime(1367, 3, 14, 4, 30, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) <= JalaliDateTime(1369, 7, 1, 1, 0, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) <= datetime(1988, 5, 4, 4, 30, 0, 100))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) > JalaliDateTime(1369, 7, 1, 1, 0, 0, 0))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) > datetime(2019, 10, 11, 0, 30, 0, 100))
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) >= JalaliDateTime(1369, 7, 1, 1, 0, 0, 0))
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) >= datetime(1988, 5, 4, 0, 0, 0, 0))
        self.assertTrue(JalaliDateTime(1395, 4, 15, 20, 13, 59, 0) == JalaliDateTime(1395, 4, 15, 20, 13, 59, 0))
        self.assertTrue(
            JalaliDateTime(1395, 4, 15, 20, 13, 59, 0, timezone.utc) != JalaliDateTime(1395, 4, 15, 20, 13, 59, 0)
        )

        self.assertEqual(
            JalaliDateTime(1395, 4, 16, 20, 14, 30, 0, timezone.utc)
            - JalaliDateTime(1395, 4, 16, 20, 14, 30, 0, ZoneInfo("Asia/Tehran")),
            timedelta(hours=4, minutes=30),
        )

        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == {"year": 1367})
        self.assertFalse(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) == "")
        self.assertTrue(JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) != "string")

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) < 1.55

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) < date(1988, 4, 5)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) <= 100

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) <= JalaliDate(1367, 5, 5)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) > timedelta(days=30)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) > date(1988, 4, 5)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) >= timezone.utc

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) >= JalaliDate(1392, 4, 5)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) + JalaliDateTime(1367, 2, 14, 0, 0, 0, 0)

        with pytest.raises(TypeError):
            assert JalaliDateTime(1367, 2, 14, 4, 30, 0, 0) - []

    def test_hash(self):
        j1 = JalaliDateTime.today().replace(tzinfo=timezone.utc)
        j2 = JalaliDateTime(1369, 7, 1, 0, 0, 0, 0)
        j3 = JalaliDateTime(datetime(1990, 9, 23, 0, 0, 0, 0))

        self.assertEqual(
            {j1: "today", j2: "test1", j3: "test2"},
            {
                JalaliDateTime(
                    j1.year,
                    j1.month,
                    j1.day,
                    j1.hour,
                    j1.minute,
                    j1.second,
                    j1.microsecond,
                    j1.tzinfo,
                ): "today",
                JalaliDateTime(1369, 7, 1, 0, 0, 0, 0): "test2",
            },
        )

    def test_pickle(self):
        file = open("save.p", "wb")
        now = JalaliDateTime.now().replace(tzinfo=ZoneInfo("Asia/Tehran"))
        pickle.dump(now, file)
        file.close()

        file2 = open("save.p", "rb")
        j = pickle.load(file2)  # nosec B301
        file2.close()

        self.assertEqual(j, now)

        os.remove("save.p")

    def test_format(self):
        self.assertEqual(
            JalaliDateTime(1369, 7, 1, 14, 0, 10, 0, timezone.utc).strftime("%X %p %z %Z"),
            "14:00:10 PM +0000 UTC",
        )

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 14, 0, 10, 0, timezone.utc).strftime("%c"),
            "Chaharshanbeh 14 Ordibehesht 1367 14:00:10",
        )

        self.assertEqual(
            JalaliDateTime(1397, 11, 30, 14, 0, 10, 0, timezone.utc).strftime("%c"),
            "Seshanbeh 30 Bahman 1397 14:00:10",
        )

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 11, 0, 10, 553, timezone.utc).strftime("%I:%M:%S.%f %p"),
            "11:00:10.000553 AM",
        )

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 14, 0, 10, 553, timezone.utc).strftime("%I:%M:%S.%f %p"),
            "02:00:10.000553 PM",
        )

        jdt = JalaliDateTime(1367, 2, 14, 10, 10, 10, 10, locale="fa")
        self.assertEqual(jdt.strftime("%c"), "چهارشنبه ۱۴ اردیبهشت ۱۳۶۷ ۱۰:۱۰:۱۰")

        jdt = JalaliDateTime(1367, 2, 14, 10, 10, 10, 10)
        self.assertEqual(jdt.strftime("%c", "fa"), "چهارشنبه ۱۴ اردیبهشت ۱۳۶۷ ۱۰:۱۰:۱۰")

        jdt = JalaliDateTime(1400, 4, 25, 21, 45, 0, 0, locale="fa")
        self.assertEqual(jdt.strftime("%c"), "جمعه ۲۵ تیر ۱۴۰۰ ۲۱:۴۵:۰۰")

    def test_strptime(self):
        self.assertEqual(
            JalaliDateTime(1400, 6, 23, 1, 4, 1),
            JalaliDateTime.strptime("1400-06-23 01:04:01 am", "%Y-%m-%d %I:%M:%S %p"),
        )
        self.assertEqual(JalaliDateTime(1374, 4, 8, 13, 45, 10), JalaliDateTime.strptime("1374/4/8 13:45:10", "%x %X"))
        self.assertEqual(
            JalaliDateTime(1400, 1, 11, 23, 16, 7), JalaliDateTime.strptime("1400-01-11 23:16:07", "%Y-%m-%d %X")
        )
        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 1, 1, 1), JalaliDateTime.strptime("1367/02/14 01:01:01", "%Y/%m/%d %X")
        )

        persian_month = "اسفند"
        persian_period = "ب.ظ"
        self.assertEqual(
            JalaliDateTime(1379, 12, 1, 23, 16, 37),
            JalaliDateTime.strptime(
                f"1 {persian_month} 1379 11:16 {persian_period} 37", "%d %B %Y %I:%M %p %S", locale="fa"
            ),
        )

        self.assertEqual(
            JalaliDateTime(1367, 2, 14, 10, 10, 10),
            JalaliDateTime.strptime("چهارشنبه ۱۴ اردیبهشت ۱۳۶۷ ۱۰:۱۰:۱۰", "%c", locale="fa"),
        )
        self.assertEqual(
            JalaliDateTime(1400, 1, 1, 14, 0, 10, 553),
            JalaliDateTime.strptime("1400-01-01 02:00:10.000553 PM", "%Y-%m-%d %I:%M:%S.%f %p"),
        )

        jdt = JalaliDateTime(1374, 4, 8, 16, 28, 3, 227, timezone.utc)
        self.assertEqual(jdt, JalaliDateTime.strptime(jdt.strftime("%c %f %z %Z"), "%c %f %z %Z"))

        jdt_utc_combined = JalaliDateTime(1374, 4, 8, 16, 28, 3, 227, timezone.utc)
        self.assertEqual(
            jdt_utc_combined, JalaliDateTime.strptime(jdt_utc_combined.strftime("%c %f %z %Z"), "%c %f %z %Z")
        )

    def test_strptime_basic(self):
        date_string = "1400-01-01 12:30:45"
        fmt = "%Y-%m-%d %H:%M:%S"
        jdt = JalaliDateTime.strptime(date_string, fmt)
        self.assertEqual(jdt.year, 1400)
        self.assertEqual(jdt.month, 1)
        self.assertEqual(jdt.day, 1)
        self.assertEqual(jdt.hour, 12)
        self.assertEqual(jdt.minute, 30)
        self.assertEqual(jdt.second, 45)

    def test_strptime_with_timezone(self):
        date_string = "1400-01-01 12:30:45 +0330"
        fmt = "%Y-%m-%d %H:%M:%S %z"
        jdt = JalaliDateTime.strptime(date_string, fmt)
        self.assertEqual(jdt.year, 1400)
        self.assertEqual(jdt.month, 1)
        self.assertEqual(jdt.day, 1)
        self.assertEqual(jdt.hour, 12)
        self.assertEqual(jdt.minute, 30)
        self.assertEqual(jdt.second, 45)
        self.assertEqual(jdt.utcoffset(), timedelta(hours=3, minutes=30))

    def test_strptime_z_directive_valid_formats(self):
        base_dt_str = "1400-01-01 10:00:00"
        fmt_base = "%Y-%m-%d %H:%M:%S"

        valid_z_formats = [
            ("+0330", 3, 30),
            ("-0500", -5, 0),
            ("+0430", 4, 30),
            ("-0715", -7, -15),
            ("+0000", 0, 0),
            ("-0000", 0, 0),
            ("+1400", 14, 0),
            ("-1400", -14, 0),
            ("+0059", 0, 59),
        ]

        for tz_str, hours, minutes in valid_z_formats:
            date_string = f"{base_dt_str} {tz_str}"
            fmt = f"{fmt_base} %z"
            with self.subTest(date_string=date_string, fmt=fmt):
                jdt = JalaliDateTime.strptime(date_string, fmt)
                self.assertIsNotNone(jdt.tzinfo, f"tzinfo should not be None for {date_string}")
                self.assertIsInstance(jdt.tzinfo, timezone, f"tzinfo should be datetime.timezone for {date_string}")
                expected_offset = timedelta(hours=hours, minutes=minutes)
                self.assertEqual(jdt.utcoffset(), expected_offset, f"Offset mismatch for {date_string}")
                self.assertEqual(jdt.year, 1400)
                self.assertEqual(jdt.hour, 10)

    def test_strptime_z_directive_invalid_formats(self):
        base_dt_str = "1400-01-01 10:00:00"
        fmt_base = "%Y-%m-%d %H:%M:%S"

        invalid_z_formats = [
            "0330",  # Missing sign: In Python, the %z directive requires a leading '+' or '-' for the timezone offset.
            "+330",  # Incorrect number of digits (hour)
            "+033",  # Incorrect number of digits (minute)
            "+03:3",  # Incorrect number of digits (minute with colon)
            "+03-30",  # Invalid separator
            "03:30",  # Missing sign with colon
            "+03:300",  # Too many minute digits
            "+030:30",  # Too many hour digits
            "+0A30",  # Non-numeric hour
            "+03B0",  # Non-numeric minute
            "+2500",  # Hour out of range (max is +2359 or +1400 for this specific regex in Python for %z)
            "+2400",  # Hour part out of range (>=24)
            "-2400",
            "+0360",  # Minute part out of range (>=60)
            "-0360",
            "+03:60",
            "+0330 ",  # Trailing space after offset (will cause full string match failure)
            "GMT+0330",  # Non-standard prefix
        ]

        for tz_str in invalid_z_formats:
            date_string = f"{base_dt_str} {tz_str}"
            fmt = f"{fmt_base} %z"
            with self.subTest(date_string=date_string, fmt=fmt):
                with self.assertRaises(ValueError, msg=f"Failed for invalid tz string: {tz_str}"):
                    JalaliDateTime.strptime(date_string, fmt)

        # Test %z without enough characters following
        with self.assertRaises(ValueError):
            JalaliDateTime.strptime(f"{base_dt_str} +", f"{fmt_base} %z")
        with self.assertRaises(ValueError):
            JalaliDateTime.strptime(f"{base_dt_str} +03", f"{fmt_base} %z")

    def test_strptime_z_directive_locale_independence(self):
        base_dt_str = "1400-01-01 10:00:00"
        tz_str = "+0545"
        fmt = "%Y-%m-%d %H:%M:%S %z"
        date_string = f"{base_dt_str} {tz_str}"
        expected_offset = timedelta(hours=5, minutes=45)

        # Test with locale 'en'
        jdt_en = JalaliDateTime.strptime(date_string, fmt, locale="en")
        self.assertIsNotNone(jdt_en.tzinfo)
        self.assertEqual(jdt_en.utcoffset(), expected_offset)
        self.assertEqual(jdt_en.year, 1400)

        # Test with locale 'fa'
        jdt_fa = JalaliDateTime.strptime(date_string, fmt, locale="fa")
        self.assertIsNotNone(jdt_fa.tzinfo)
        self.assertEqual(jdt_fa.utcoffset(), expected_offset)
        self.assertEqual(jdt_fa.year, 1400)

        date_string_fa_main = f"۱۴۰۰-۰۱-۰۱ ۱۰:۰۰:۰۰ {tz_str}"
        jdt_fa_main = JalaliDateTime.strptime(date_string_fa_main, fmt, locale="fa")
        self.assertIsNotNone(jdt_fa_main.tzinfo)
        self.assertEqual(jdt_fa_main.utcoffset(), expected_offset)
        self.assertEqual(jdt_fa_main.year, 1400)

    def test_strptime_with_locale_fa(self):
        date_string = "۱۴۰۰-۰۱-۰۱ ۱۲:۳۰:۴۵"
        fmt = "%Y-%m-%d %H:%M:%S"
        jdt = JalaliDateTime.strptime(date_string, fmt, locale="fa")
        self.assertEqual(jdt.year, 1400)
        self.assertEqual(jdt.month, 1)
        self.assertEqual(jdt.day, 1)
        self.assertEqual(jdt.hour, 12)
        self.assertEqual(jdt.minute, 30)
        self.assertEqual(jdt.second, 45)

    def test_strptime_invalid_format(self):
        date_string = "1400/01/01"
        fmt = "%Y-%m-%d"
        with self.assertRaises(ValueError):
            JalaliDateTime.strptime(date_string, fmt)

    def test_strptime_invalid_locale(self):
        date_string = "1400-01-01 12:30:45"
        fmt = "%Y-%m-%d %H:%M:%S"
        with self.assertRaises(ValueError):
            JalaliDateTime.strptime(date_string, fmt, locale="invalid")

    def test_utcnow(self):
        now_utc = datetime.now(timezone.utc)
        with pytest.warns(DeprecationWarning):
            jalali_now = JalaliDateTime.utcnow()
        self.assertIsNone(jalali_now.tzinfo)
        gregorian_now = jalali_now.to_gregorian().replace(tzinfo=timezone.utc)

        self.assertTrue(
            abs(now_utc - gregorian_now) < timedelta(seconds=1),
            f"Expected the times to be close. now_utc: {now_utc}, gregorian_now: {gregorian_now}",
        )

    def test_check_tzinfo_arg_valid(self):
        JalaliDateTime._check_tzinfo_arg(None)
        JalaliDateTime._check_tzinfo_arg(timezone.utc)

    def test_check_tzinfo_arg_invalid(self):
        with self.assertRaises(TypeError):
            JalaliDateTime._check_tzinfo_arg(123)

        with self.assertRaises(TypeError):
            JalaliDateTime._check_tzinfo_arg("InvalidTzinfo")

    def test_combine(self):
        jdate = JalaliDate(1367, 2, 14)
        time_v = _time(4, 30, 1)
        combined = JalaliDateTime.combine(jdate, time_v)

        self.assertEqual(combined.year, 1367)
        self.assertEqual(combined.month, 2)
        self.assertEqual(combined.day, 14)
        self.assertEqual(combined.hour, 4)
        self.assertEqual(combined.minute, 30)
        self.assertEqual(combined.second, 1)

        aware = JalaliDateTime.combine(
            JalaliDate(1400, 1, 1),
            _time(23, 30, tzinfo=timezone.utc, fold=1),
        )
        self.assertEqual(aware.tzinfo, timezone.utc)
        self.assertEqual(aware.fold, 1)

        with self.assertRaises(TypeError):
            JalaliDateTime.combine("InvalidDate", _time(12, 30, 45))

        jdate = JalaliDate(1400, 1, 1)
        with self.assertRaises(TypeError):
            JalaliDateTime.combine(jdate, "InvalidTime")

    def test_astimezone_utc(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=3)))
        jdt_utc = jdt.astimezone(timezone.utc)

        gregorian_utc = jdt_utc.to_gregorian()
        expected_utc = datetime(2021, 3, 21, 9, 30, 45, tzinfo=timezone.utc)

        self.assertEqual(gregorian_utc, expected_utc)

    def test_astimezone_other(self):
        jdt = JalaliDateTime(1400, 1, 1, 20, 30, 45, tzinfo=timezone.utc)
        new_tz = timezone(timedelta(hours=5))
        jdt_new_tz = jdt.astimezone(new_tz)

        gregorian_new_tz = jdt_new_tz.to_gregorian()
        expected_new_tz = datetime(2021, 3, 22, 1, 30, 45, tzinfo=new_tz)  # 5 hours added, next day

        self.assertEqual(gregorian_new_tz, expected_new_tz)

    def test_astimezone_invalid(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        with self.assertRaises(TypeError):
            jdt.astimezone("InvalidTimezone")

    def test_isoformat_positive_offset(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=3, minutes=30)))
        iso_format = jdt.isoformat()
        expected_iso_format = "1400-01-01T12:30:45+03:30"
        self.assertEqual(iso_format, expected_iso_format)

    def test_isoformat_negative_offset(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(-timedelta(hours=4, minutes=45)))
        iso_format = jdt.isoformat()
        expected_iso_format = "1400-01-01T12:30:45-04:45"
        self.assertEqual(iso_format, expected_iso_format)

    def test_isoformat_no_offset(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45)
        iso_format = jdt.isoformat()
        expected_iso_format = "1400-01-01T12:30:45"
        self.assertEqual(iso_format, expected_iso_format)

    def test_isoformat_utc(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        iso_format = jdt.isoformat()
        expected_iso_format = "1400-01-01T12:30:45+00:00"
        self.assertEqual(iso_format, expected_iso_format)

    def test_cmp_naive_vs_aware(self):
        jdt_naive = JalaliDateTime(1400, 1, 1, 12, 30, 45)
        jdt_aware = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

        with self.assertRaises(TypeError):
            jdt_naive._cmp(jdt_aware)

    def test_cmp_aware_vs_naive(self):
        jdt_naive = JalaliDateTime(1400, 1, 1, 12, 30, 45)
        jdt_aware = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

        with self.assertRaises(TypeError):
            jdt_aware._cmp(jdt_naive)

    def test_cmp_aware_with_different_offsets(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=3)))
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=5)))

        self.assertEqual(jdt1._cmp(jdt2), 1)
        self.assertEqual(jdt2._cmp(jdt1), -1)

    def test_cmp_aware_with_same_offset(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

        self.assertEqual(jdt1._cmp(jdt2), 0)

    def test_cmp_diff_days(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        jdt2 = JalaliDateTime(1400, 1, 2, 12, 30, 45, tzinfo=timezone.utc)

        self.assertEqual(jdt1._cmp(jdt2), -1)
        self.assertEqual(jdt2._cmp(jdt1), 1)

    def test_cmp_diff_seconds(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 46, tzinfo=timezone.utc)

        self.assertEqual(jdt1._cmp(jdt2), -1)
        self.assertEqual(jdt2._cmp(jdt1), 1)

    def test_subtract_same_offset(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 46, tzinfo=timezone.utc)
        jdt2 = JalaliDateTime(1400, 1, 1, 10, 30, 45, tzinfo=timezone.utc)

        result = jdt1 - jdt2
        expected = timedelta(hours=2, seconds=1)

        self.assertEqual(result, expected)

    def test_subtract_different_offset(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=3)))
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone(timedelta(hours=5)))

        result = jdt1 - jdt2
        expected = timedelta(hours=2)  # jdt1 is 2 hours behind jdt2

        self.assertEqual(result, expected)

    def test_subtract_naive_and_aware(self):
        jdt1 = JalaliDateTime(1400, 1, 1, 12, 30, 45)
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

        with self.assertRaises(TypeError):
            _ = jdt1 - jdt2

    def test_subtract_with_timedelta(self):
        jdt = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        delta = timedelta(days=1, hours=1, minutes=30, seconds=15)

        result = jdt - delta
        expected = JalaliDateTime(1399, 12, 30, 11, 0, 30, tzinfo=timezone.utc)

        self.assertEqual(result, expected)

    def test_subtract_different_dates(self):
        jdt1 = JalaliDateTime(1400, 1, 2, 12, 30, 45, tzinfo=timezone.utc)
        jdt2 = JalaliDateTime(1400, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

        result = jdt1 - jdt2
        expected = timedelta(days=1)

        self.assertEqual(result, expected)

    def test_to_jalali_with_timezone(self):
        dt = datetime.now(timezone.utc)
        jdate = JalaliDateTime.to_jalali(dt)
        self.assertEqual(jdate.tzinfo, timezone.utc)

    def test_to_jalali_argument_forms(self):
        expected = JalaliDateTime(1403, 1, 1, 15, 30, 45, 123, timezone.utc)
        self.assertEqual(
            JalaliDateTime.to_jalali(2024, 3, 20, 15, 30, 45, 123, timezone.utc),
            expected,
        )
        self.assertEqual(JalaliDateTime.to_jalali(2024, 3, 20), JalaliDateTime(1403, 1, 1))
        self.assertEqual(
            JalaliDateTime.to_jalali(datetime(2024, 3, 20, 15, 30, 45, 123, tzinfo=timezone.utc)),
            expected,
        )

    def test_strftime_basic(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        self.assertEqual(jdate.strftime("%Y-%m-%d %H:%M:%S"), "1400-01-01 15:30:45")

    def test_strftime_locale_fa(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45, locale="fa")
        self.assertEqual(jdate.strftime("%Y-%m-%d %H:%M:%S", locale="fa"), "۱۴۰۰-۰۱-۰۱ ۱۵:۳۰:۴۵")

    def test_strftime_with_timezone_utc(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45, tzinfo=timezone.utc)
        self.assertEqual(jdate.strftime("%Y-%m-%d %H:%M:%S %Z"), "1400-01-01 15:30:45 UTC")

    def test_strftime_with_timezone_offset(self):
        tz = timezone(timedelta(hours=3, minutes=30))
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45, tzinfo=tz)
        self.assertEqual(jdate.strftime("%Y-%m-%d %H:%M:%S %z"), "1400-01-01 15:30:45 +0330")

    def test_strftime_with_abbreviated_month_day(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        self.assertEqual(jdate.strftime("%b %a"), "Far Yek")

    def test_strftime_with_full_month_day(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        self.assertEqual(jdate.strftime("%B %A"), "Farvardin Yekshanbeh")

    def test_strftime_with_custom_format(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        self.assertEqual(jdate.strftime("%d %B %Y - %H:%M"), "01 Farvardin 1400 - 15:30")

    def test_strftime_with_persian_locale(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45, locale="fa")
        self.assertEqual(jdate.strftime("%A, %d %B %Y - %H:%M", locale="fa"), "یکشنبه, ۰۱ فروردین ۱۴۰۰ - ۱۵:۳۰")

    def test_strftime_with_periodic_time(self):
        jdate = JalaliDateTime(1400, 1, 1, 15, 30, 45)
        self.assertEqual(jdate.strftime("%I:%M %p"), "03:30 PM")

    def test_strftime_edge_case_midnight(self):
        jdate = JalaliDateTime(1400, 1, 1, 0, 0, 0)
        self.assertEqual(jdate.strftime("%Y-%m-%d %H:%M:%S"), "1400-01-01 00:00:00")

    def test_fromisoformat_valid_date_and_time(self):
        jdt = JalaliDateTime.fromisoformat("1403-08-09T02:21:45.123456+04:30")
        self.assertEqual(jdt.year, 1403)
        self.assertEqual(jdt.month, 8)
        self.assertEqual(jdt.day, 9)
        self.assertEqual(jdt.hour, 2)
        self.assertEqual(jdt.minute, 21)
        self.assertEqual(jdt.second, 45)
        self.assertEqual(jdt.microsecond, 123456)
        self.assertEqual(jdt.tzinfo, timezone(timedelta(hours=4, minutes=30)))

    def test_fromisoformat_with_timezone(self):
        jdt = JalaliDateTime.fromisoformat("1403-08-09T02:21:45+04:30")
        self.assertEqual(jdt.tzinfo, timezone(timedelta(hours=4, minutes=30)))

    def test_fromisoformat_invalid_string(self):
        with self.assertRaises(ValueError):
            JalaliDateTime.fromisoformat("invalid-date-time")

        self.assertEqual(JalaliDateTime._find_isoformat_datetime_separator("2021W12"), 7)

        with pytest.raises(ValueError, match="Invalid ISO string"):
            JalaliDateTime._find_isoformat_datetime_separator("2021-W12-")

    def test_find_isoformat_datetime_separator(self):
        separator = JalaliDateTime._find_isoformat_datetime_separator("1403-08-09T02:21:45")
        self.assertEqual(separator, 10)

    def test_parse_isoformat_time_with_microseconds(self):
        time_components = JalaliDateTime._parse_isoformat_time("02:21:45.123456")
        self.assertEqual(time_components, [2, 21, 45, 123456, None])

    def test_parse_isoformat_time_with_timezone(self):
        time_components = JalaliDateTime._parse_isoformat_time("02:21:45+04:30")
        self.assertEqual(time_components, [2, 21, 45, 0, timezone(timedelta(hours=4, minutes=30))])

    def test_parse_hh_mm_ss_ff_with_microseconds(self):
        time_components = JalaliDateTime._parse_hh_mm_ss_ff("02:21:45.123456")
        self.assertEqual(time_components, [2, 21, 45, 123456])

    def test_is_ascii_digit(self):
        self.assertTrue(_is_ascii_digit("5"))
        self.assertFalse(_is_ascii_digit("a"))

    def test_isoformat_round_trip(self):
        original = JalaliDateTime(1403, 8, 9, 2, 21, 45, 123456, tzinfo=timezone.utc)
        iso_format = original.isoformat()
        parsed = JalaliDateTime.fromisoformat(iso_format)
        self.assertEqual(original, parsed)

    def test_isoformat_timezone_representation(self):
        # 1. UTC Timezone
        jdt_utc = JalaliDateTime(1400, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(jdt_utc.isoformat(), "1400-01-01T12:00:00+00:00")

        # 2. Positive Offset Timezones
        tz_plus_3_30 = timezone(timedelta(hours=3, minutes=30))
        jdt_plus_3_30 = JalaliDateTime(1401, 2, 15, 10, 30, 0, tzinfo=tz_plus_3_30)
        self.assertEqual(jdt_plus_3_30.isoformat(), "1401-02-15T10:30:00+03:30")

        tz_plus_5 = timezone(timedelta(hours=5))
        jdt_plus_5 = JalaliDateTime(1402, 3, 20, 8, 0, 0, tzinfo=tz_plus_5)
        self.assertEqual(jdt_plus_5.isoformat(), "1402-03-20T08:00:00+05:00")

        # 3. Negative Offset Timezones
        tz_minus_4_45 = timezone(timedelta(hours=-4, minutes=-45))
        jdt_minus_4_45 = JalaliDateTime(1403, 4, 10, 16, 15, 0, tzinfo=tz_minus_4_45)
        self.assertEqual(jdt_minus_4_45.isoformat(), "1403-04-10T16:15:00-04:45")

        tz_minus_4_45 = timezone(timedelta(hours=-4, minutes=45))
        jdt_minus_4_45 = JalaliDateTime(1403, 4, 10, 16, 15, 0, tzinfo=tz_minus_4_45)
        self.assertEqual(jdt_minus_4_45.isoformat(), "1403-04-10T16:15:00-03:15")

        tz_direct_minus_4_45 = timezone(timedelta(seconds=-(4 * 3600 + 45 * 60)))
        jdt_direct_minus_4_45 = JalaliDateTime(1403, 4, 10, 16, 15, 0, tzinfo=tz_direct_minus_4_45)
        self.assertEqual(jdt_direct_minus_4_45.isoformat(), "1403-04-10T16:15:00-04:45")

        tz_minus_8 = timezone(timedelta(hours=-8))
        jdt_minus_8 = JalaliDateTime(1399, 12, 29, 23, 30, 59, tzinfo=tz_minus_8)
        self.assertEqual(jdt_minus_8.isoformat(), "1399-12-29T23:30:59-08:00")

        # 4. Offsets with zero minutes (covered by +05:00 and -08:00 above)
        self.assertEqual(
            JalaliDateTime(1402, 3, 20, 8, 0, 0, tzinfo=timezone(timedelta(hours=5))).isoformat(),
            "1402-03-20T08:00:00+05:00",
        )

        # 5. Microseconds with timezone offset
        jdt_utc_ms = JalaliDateTime(1400, 1, 1, 12, 30, 45, 123456, tzinfo=timezone.utc)
        self.assertEqual(jdt_utc_ms.isoformat(), "1400-01-01T12:30:45.123456+00:00")

        jdt_offset_ms = JalaliDateTime(1400, 6, 10, 10, 20, 30, 654321, tzinfo=tz_plus_3_30)
        self.assertEqual(jdt_offset_ms.isoformat(), "1400-06-10T10:20:30.654321+03:30")

        # 6. Default Separator 'T' (implicitly tested in all above cases)
        self.assertIn("T", jdt_utc.isoformat())

        # 7. Custom Separator
        jdt_custom_sep = JalaliDateTime(1400, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(jdt_custom_sep.isoformat(sep=" "), "1400-01-01 12:00:00+00:00")

        jdt_custom_sep_offset = JalaliDateTime(1401, 5, 5, 10, 10, 10, tzinfo=tz_minus_8)
        self.assertEqual(jdt_custom_sep_offset.isoformat(sep="_"), "1401-05-05_10:10:10-08:00")

        # 8. Naive JalaliDateTime (no offset string)
        jdt_naive = JalaliDateTime(1398, 10, 5, 12, 30, 0)
        self.assertEqual(jdt_naive.isoformat(), "1398-10-05T12:30:00")
        # With microseconds
        jdt_naive_ms = JalaliDateTime(1398, 10, 5, 12, 30, 0, 123)
        self.assertEqual(jdt_naive_ms.isoformat(), "1398-10-05T12:30:00.000123")
        # With custom separator
        self.assertEqual(jdt_naive.isoformat(sep=" "), "1398-10-05 12:30:00")

    def test_isoformat_timespec(self):
        jdt = JalaliDateTime(1403, 1, 1, 12, 30, 45, 123456)

        self.assertEqual(jdt.isoformat(timespec="auto"), "1403-01-01T12:30:45.123456")
        self.assertEqual(jdt.isoformat(timespec="hours"), "1403-01-01T12")
        self.assertEqual(jdt.isoformat(timespec="minutes"), "1403-01-01T12:30")
        self.assertEqual(jdt.isoformat(timespec="seconds"), "1403-01-01T12:30:45")
        self.assertEqual(jdt.isoformat(timespec="milliseconds"), "1403-01-01T12:30:45.123")
        self.assertEqual(jdt.isoformat(timespec="microseconds"), "1403-01-01T12:30:45.123456")

        # auto without microseconds omits the fraction
        self.assertEqual(JalaliDateTime(1403, 1, 1, 12, 30, 45).isoformat(timespec="auto"), "1403-01-01T12:30:45")

        # timespec applies before the UTC offset
        aware = JalaliDateTime(1403, 1, 1, 12, 30, 45, 123456, tzinfo=timezone.utc)
        self.assertEqual(aware.isoformat(timespec="minutes"), "1403-01-01T12:30+00:00")

        with pytest.raises(ValueError):
            jdt.isoformat(timespec="nanoseconds")

    def test_fold(self):
        jdt = JalaliDateTime(1400, 6, 30, 23, 30)
        self.assertEqual(jdt.fold, 0)

        jdt_fold = JalaliDateTime(1400, 6, 30, 23, 30, fold=1)
        self.assertEqual(jdt_fold.fold, 1)

        # fold is keyword-only
        with pytest.raises(TypeError):
            JalaliDateTime(1400, 6, 30, 23, 30, 0, 0, None, "en", 1)

        with pytest.raises(ValueError):
            JalaliDateTime(1400, 6, 30, fold=2)

        # naive comparison and hashing ignore fold
        self.assertEqual(jdt, jdt_fold)
        self.assertEqual(hash(jdt), hash(jdt_fold))

        # replace() keeps fold unless overridden
        self.assertEqual(jdt_fold.replace(minute=45).fold, 1)
        self.assertEqual(jdt_fold.replace(fold=0).fold, 0)

        # repr shows fold only when set
        self.assertNotIn("fold", repr(jdt))
        self.assertIn("fold=1", repr(jdt_fold))

        # copy constructor and conversions preserve fold
        self.assertEqual(JalaliDateTime(jdt_fold).fold, 1)
        self.assertEqual(jdt_fold.to_gregorian().fold, 1)
        self.assertEqual(JalaliDateTime(jdt_fold.to_gregorian()).fold, 1)
        self.assertEqual(jdt_fold.time().fold, 1)
        self.assertEqual(jdt_fold.timetz().fold, 1)

    def test_fold_ambiguous_wall_time(self):
        # 1400-06-30 23:30 (2021-09-21 23:30) is ambiguous in Asia/Tehran:
        # DST ended at 24:00, repeating the 23:00-24:00 hour
        tehran = ZoneInfo("Asia/Tehran")
        first = JalaliDateTime(1400, 6, 30, 23, 30, tzinfo=tehran)
        second = first.replace(fold=1)

        self.assertEqual(first.utcoffset(), timedelta(hours=4, minutes=30))
        self.assertEqual(second.utcoffset(), timedelta(hours=3, minutes=30))
        self.assertEqual(second.timestamp() - first.timestamp(), 3600)

        # PEP 495: an ambiguous time never compares equal across zones
        as_utc = first.astimezone(timezone.utc)
        self.assertFalse(first == as_utc)
        self.assertFalse(second == as_utc)

        # unambiguous times are unaffected by fold
        plain = JalaliDateTime(1400, 6, 15, 12, 0, tzinfo=tehran)
        self.assertEqual(plain.utcoffset(), plain.replace(fold=1).utcoffset())

    def test_fold_pickle(self):
        jdt = JalaliDateTime(1400, 6, 30, 23, 30, tzinfo=ZoneInfo("Asia/Tehran"), fold=1)
        unpickled = pickle.loads(pickle.dumps(jdt))  # nosec B301

        self.assertEqual(unpickled.fold, 1)
        self.assertEqual(unpickled.month, 6)
        self.assertEqual(unpickled.replace(fold=0), jdt.replace(fold=0))

        naive = pickle.loads(pickle.dumps(JalaliDateTime(1367, 2, 14, 14, 0)))  # nosec B301
        self.assertEqual(naive.fold, 0)

    def test_fromisocalendar_datetime(self):
        jdt = JalaliDateTime.fromisocalendar(1398, 12, 7)

        self.assertIsInstance(jdt, JalaliDateTime)
        self.assertEqual(jdt, JalaliDateTime(1398, 3, 17, 0, 0, 0))

    def test_fromisoformat_expanded(self):
        self.assertEqual(
            JalaliDateTime.fromisoformat("14030101T123045"),
            JalaliDateTime(1403, 1, 1, 12, 30, 45),
        )
        self.assertEqual(
            JalaliDateTime.fromisoformat("1403-W01-5T12:30"),
            JalaliDateTime(1403, 1, 1, 12, 30),
        )
        self.assertEqual(
            JalaliDateTime.fromisoformat("1403-01-01T12:30:45,123456"),
            JalaliDateTime(1403, 1, 1, 12, 30, 45, 123456),
        )
        self.assertEqual(
            JalaliDateTime.fromisoformat("1403-01-01T12:30:45Z"),
            JalaliDateTime(1403, 1, 1, 12, 30, 45, tzinfo=timezone.utc),
        )
        self.assertEqual(
            JalaliDateTime.fromisoformat("۱۴۰۳-۰۱-۰۱T۱۲:۳۰:۴۵"),
            JalaliDateTime(1403, 1, 1, 12, 30, 45),
        )

    def test_fromisoformat_edge_cases(self):
        # date-only strings default to midnight
        self.assertEqual(JalaliDateTime.fromisoformat("1400-01-01"), JalaliDateTime(1400, 1, 1))
        self.assertEqual(JalaliDateTime.fromisoformat("1403-W12"), JalaliDateTime(1403, 3, 12))
        self.assertEqual(JalaliDateTime.fromisoformat("1403W12"), JalaliDateTime(1403, 3, 12))
        self.assertEqual(JalaliDateTime.fromisoformat("1403W123"), JalaliDateTime(1403, 3, 14))
        self.assertEqual(JalaliDateTime.fromisoformat("1403W123T12:30"), JalaliDateTime(1403, 3, 14, 12, 30))

        # fractions shorter than 6 digits are scaled to microseconds
        self.assertEqual(
            JalaliDateTime.fromisoformat("1400-01-01T12:30:45.123"),
            JalaliDateTime(1400, 1, 1, 12, 30, 45, 123000),
        )

        with pytest.raises(TypeError):
            JalaliDateTime.fromisoformat(14000101)

        invalid_strings = [
            "1400",  # too short
            "1400-01-01T1",  # isoformat time too short
            "1400-01-01T12:3",  # incomplete time component
            "1400-01-01T12:30_45",  # invalid time separator
            "1400-01-01T12:30:45a",  # invalid microsecond separator
            "1400-01-01T12:30:45.1234567a",  # non-digit values in unparsed fraction
            "1400-01-01T12:30+1",  # malformed time zone string
        ]
        for value in invalid_strings:
            with pytest.raises(ValueError):
                JalaliDateTime.fromisoformat(value)

    def test_tz_methods_with_zoneinfo(self):
        summer = JalaliDateTime(1404, 5, 1, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertEqual(summer.dst(), timedelta(hours=1))
        self.assertEqual(summer.utcoffset(), timedelta(hours=-4))
        self.assertEqual(summer.tzname(), "EDT")

        winter = JalaliDateTime(1404, 10, 15, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        self.assertEqual(winter.dst(), timedelta(0))
        self.assertEqual(winter.utcoffset(), timedelta(hours=-5))
        self.assertEqual(winter.tzname(), "EST")

    def test_strptime_p_without_i(self):
        # as in CPython, %p only adjusts %I and is otherwise ignored
        assert JalaliDateTime.strptime("1400-01-01 PM", "%Y-%m-%d %p") == JalaliDateTime(1400, 1, 1)
        assert JalaliDateTime.strptime("1400-01-01 PM 03", "%Y-%m-%d %p %H").hour == 3

    def test_add_overflow(self):
        with pytest.raises(OverflowError):
            JalaliDateTime.max + timedelta(days=1)

        with pytest.raises(OverflowError):
            JalaliDateTime.min - timedelta(days=1)

        aware = JalaliDateTime(1403, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.assertEqual((aware + timedelta(hours=1)).tzinfo, timezone.utc)

    def test_subtract_equal_offset_different_tzinfo(self):
        fixed = JalaliDateTime(1404, 5, 1, 12, 0, tzinfo=timezone(timedelta(hours=3, minutes=30)))
        zoned = JalaliDateTime(1404, 5, 1, 10, 0, tzinfo=ZoneInfo("Asia/Tehran"))
        self.assertEqual(fixed - zoned, timedelta(hours=2))
        self.assertEqual(zoned - fixed, timedelta(hours=-2))

    def test_setstate_invalid_tzinfo(self):
        jdt = JalaliDateTime(1400, 1, 1)
        with pytest.raises(TypeError, match="bad tzinfo state arg"):
            jdt.__setstate__(bytes([5, 87, 2, 14, 0, 0, 0, 0, 0, 0]), 123)

    def test_min_max_resolution(self):
        self.assertEqual(JalaliDateTime.min, JalaliDateTime(MINYEAR, 1, 1))
        self.assertEqual(JalaliDateTime.max, JalaliDateTime(MAXYEAR, 12, 30, 23, 59, 59, 999999))
        self.assertEqual(JalaliDateTime.resolution, timedelta(microseconds=1))

    def test_copy_replace(self):
        import sys

        if sys.version_info < (3, 13):
            self.skipTest("copy.replace() requires Python 3.13+")

        import copy

        jdt = JalaliDateTime(1403, 5, 14, 12, 30, 45, tzinfo=timezone.utc)

        self.assertEqual(copy.replace(jdt), jdt)
        self.assertEqual(copy.replace(jdt, hour=1).hour, 1)
        self.assertEqual(copy.replace(jdt, fold=1).fold, 1)
        self.assertIsNone(copy.replace(jdt, tzinfo=None).tzinfo)

    def test_strftime_colon_z(self):
        naive = JalaliDateTime(1403, 1, 1, 12, 0)
        self.assertEqual(naive.strftime("[%:z]"), "[]")

        aware = JalaliDateTime(1403, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=3, minutes=30)))
        self.assertEqual(aware.strftime("%:z"), "+03:30")
        self.assertEqual(aware.strftime("%z %:z"), "+0330 +03:30")

        negative = JalaliDateTime(1403, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=-8)))
        self.assertEqual(negative.strftime("%:z"), "-08:00")

        utc = JalaliDateTime(1403, 1, 1, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(utc.strftime("%:z"), "+00:00")

    def test_strptime_day_of_year(self):
        self.assertEqual(
            JalaliDateTime.strptime("1403 227 13:05", "%Y %j %H:%M"),
            JalaliDateTime(1403, 8, 11, 13, 5),
        )

        jdt = JalaliDateTime(1398, 3, 17, 18, 36)
        self.assertEqual(JalaliDateTime.strptime(jdt.strftime("%Y %j %H:%M"), "%Y %j %H:%M"), jdt)

        with pytest.raises(ValueError):
            JalaliDateTime.strptime("1402 366 00:00", "%Y %j %H:%M")

    def test_strptime_week_and_weekday(self):
        jdt = JalaliDateTime(1403, 5, 14, 8, 15)
        formatted = jdt.strftime("%Y %W %w %H:%M")
        self.assertEqual(JalaliDateTime.strptime(formatted, "%Y %W %w %H:%M"), jdt)

    def test_utcnow_deprecation(self):
        with pytest.warns(DeprecationWarning, match="utcnow"):
            JalaliDateTime.utcnow()

        with pytest.warns(DeprecationWarning, match="utcfromtimestamp"):
            JalaliDateTime.utcfromtimestamp(578723400)


@pytest.mark.parametrize("cls", [JalaliDate, JalaliDateTime])
def test_strptime_date_directives(cls):
    expected = cls(1403, 12, 30)
    for fmt, data in (
        ("%F", "1403-12-30"),
        ("%D", "12/30/03"),
        ("%m/%d/%y", "12/30/03"),
        ("%Y%n%m%t%d", "14031230"),
        ("%Y%t%m%n%d", "1403\t12 \n30"),
        ("[%F] %%d.%%Y", "[1403-12-30] %d.%Y"),
        ("%G-W%V-%u", expected.strftime("%G-W%V-%u")),
    ):
        assert cls.strptime(data, fmt) == expected
    for fmt in ("%F", "%D", "%Y%n%m%t%d", "%G-W%V-%u"):
        assert cls.strptime(expected.strftime(fmt, locale="fa"), fmt, locale="fa") == expected
    for fmt, data in (
        ("%F", "1402-12-30"),
        ("[%F]", "1403-12-30"),
        ("%F", "1403-12-30\n"),
        ("%G %V", "1403 12"),
        ("%V %u", "12 3"),
    ):
        with pytest.raises(ValueError):
            cls.strptime(data, fmt)


@pytest.mark.parametrize("cls", [JalaliDate, JalaliDateTime])
def test_strptime_day_requires_year(cls):
    for fmt, data in (("%m-%d", "01-02"), ("%%Y %m-%d", "%Y 01-02"), ("%%F %d", "%F 02")):
        with pytest.raises(ValueError, match="%d.*year"):
            cls.strptime(data, fmt)
    with pytest.warns(DeprecationWarning, match="day of month without a year"):
        assert cls.strptime("02- 3", "%m-%e") == cls(1, 2, 3)
    assert cls.strptime("1403-02- 3", "%Y-%m-%e") == cls(1403, 2, 3)
    assert cls.strptime("1403-02-03 %e", "%F %%e") == cls(1403, 2, 3)


@pytest.mark.parametrize("cls", [JalaliDate, JalaliDateTime])
def test_last_day_of_week_54(cls):
    last = cls(1399, 12, 30)
    assert last.isocalendar() == (1399, 54, 1)
    assert cls.fromisocalendar(*last.isocalendar()) == last
    assert cls.fromisoformat("1399-W54-1") == last
    for fmt in ("%G-W%V-%u", "%Y %U %w", "%Y %W %w"):
        assert cls.strptime(last.strftime(fmt), fmt) == last
    for year, day in ((1399, 2), (1400, 1)):
        with pytest.raises(ValueError):
            cls.fromisocalendar(year, 54, day)
    with pytest.raises(TypeError):
        cls.fromisocalendar(1399, 54.0, 1)
    for args in ((2**31, 1, 1), (1399, -(2**31) - 1, 1), (1399, 1, 2**32)):
        with pytest.raises(OverflowError):
            cls.fromisocalendar(*args)


@pytest.mark.parametrize("directive", ["%z", "%:z"])
def test_strptime_utc_offsets(directive):
    fmt = "%F %T.%f" + directive
    for suffix, offset in (
        ("", None),
        ("Z", timedelta(0)),
        ("+03:30", timedelta(hours=3, minutes=30)),
        ("-00:00:01.03", -timedelta(seconds=1, microseconds=30000)),
        ("+00:00:00.000001", timedelta(microseconds=1)),
    ):
        value = JalaliDateTime.strptime("1403-12-30 01:02:03.12" + suffix, fmt)
        assert value.utcoffset() == offset
        assert value.microsecond == 120000
        assert JalaliDateTime.strptime(value.strftime(fmt), fmt) == value
        assert JalaliDateTime.fromisoformat(value.isoformat()).utcoffset() == offset
        assert JalaliDate.strptime("1403-12-30" + suffix, "%F" + directive) == JalaliDate(1403, 12, 30)

    for suffix in ("+24:00", "+00:60", "-00:00:99", "+03:30.1", "+03:3001", "-0330:15", "z"):
        with pytest.raises(ValueError):
            JalaliDateTime.strptime("1403-01-01" + suffix, "%F" + directive)

    assert JalaliDateTime.strptime("-033015.25", "%z").utcoffset() == -timedelta(hours=3, minutes=30, seconds=15.25)
    with pytest.raises(ValueError):
        JalaliDateTime.strptime("-033015.25", "%:z")


@pytest.mark.parametrize("locale", ["en", "fa"])
def test_strptime_12_hour_round_trip(locale):
    for hour in range(24):
        value = JalaliDateTime(1403, 1, 1, hour, locale=locale)
        assert JalaliDateTime.strptime(value.strftime("%F %I %p"), "%F %I %p", locale) == value
    assert JalaliDateTime.strptime("12", "%I").hour == 0
    assert JalaliDateTime.strptime("03", "%I").hour == 3


@pytest.mark.parametrize("value", [Decimal("578723400.125"), Fraction(4629787201, 8)])
def test_real_timestamps(value):
    timestamp = float(value)
    assert JalaliDate.fromtimestamp(value).to_gregorian() == date.fromtimestamp(timestamp)
    for tz in (None, timezone.utc, ZoneInfo("America/New_York")):
        assert JalaliDateTime.fromtimestamp(value, tz).to_gregorian() == datetime.fromtimestamp(timestamp, tz)
    with pytest.warns(DeprecationWarning):
        assert JalaliDateTime.utcfromtimestamp(value).to_gregorian() == datetime.fromtimestamp(
            timestamp, timezone.utc
        ).replace(tzinfo=None)


def test_timestamp_numeric_protocols():
    class FloatTimestamp:
        def __float__(self):
            return 578723400.25

    class IndexTimestamp(FloatTimestamp):
        def __index__(self):
            return 578723401

    for factory in (JalaliDate.fromtimestamp, JalaliDateTime.fromtimestamp):
        assert factory(FloatTimestamp()) == factory(578723400.25)
        assert factory(IndexTimestamp()) == factory(578723401)
        for invalid in ("578723400", b"0", 3 + 0j):
            with pytest.raises(TypeError):
                factory(invalid)


def test_iso_end_of_jalali_day():
    for text, expected in (
        ("1403-06-31T24", JalaliDateTime(1403, 7, 1)),
        ("14031229T240000", JalaliDateTime(1403, 12, 30)),
        ("۱۴۰۳-۱۲-۳۰T۲۴:۰۰Z", JalaliDateTime(1404, 1, 1, tzinfo=timezone.utc)),
        ("1402-12-29T24:00+03:30", JalaliDateTime(1403, 1, 1, tzinfo=timezone(timedelta(hours=3.5)))),
    ):
        result = JalaliDateTime.fromisoformat(text)
        assert result == expected
        assert result.tzinfo == expected.tzinfo
    for clock in (
        "24:01",
        "24:00:01",
        "24:00:00.000001",
        "25:00",
        "12:30+01:60",
        "12:30-00:00:60",
        "12Z03:00",
        "12: 2",
        "12:00:०१",
        "12:00:00.",
        "",
    ):
        with pytest.raises(ValueError):
            JalaliDateTime.fromisoformat("1403-01-01T" + clock)
    for text in ("1402-12-30T24:00", JalaliDate.max.isoformat() + "T24:00"):
        with pytest.raises(ValueError):
            JalaliDateTime.fromisoformat(text)


@pytest.mark.parametrize("cls", [JalaliDate, JalaliDateTime])
def test_iso_rejects_malformed_date_fields(cls):
    for text in ("1401-+1-01", "1401-01- 1", "1401W+2", "1401010112", "1401-０１-01"):
        with pytest.raises(ValueError):
            cls.fromisoformat(text)


def test_combine_timezone_override():
    date_part = JalaliDate(1403, 1, 1)
    clock = _time(1, 30, tzinfo=timezone.utc, fold=1)
    assert JalaliDateTime.combine(date_part, clock).tzinfo is timezone.utc
    for tz in (None, ZoneInfo("Asia/Tehran")):
        result = JalaliDateTime.combine(date_part, clock, tzinfo=tz)
        assert result.tzinfo is tz
        assert result.fold == 1
        assert result.time() == clock.replace(tzinfo=None)


def test_iso_offset_range_and_separator_errors():
    with pytest.raises(ValueError, match="minute must be in 0..59"):
        JalaliDateTime.fromisoformat("1403-01-01T11:30+02:60")
    with pytest.raises(ValueError, match="day 30 must be in range 1..29"):
        JalaliDateTime.fromisoformat("1402-12-30T24:00")
    for clock in ("12:Z", "12:30:Z", "12:30:00:+03:30"):
        with pytest.raises(ValueError):
            JalaliDateTime.fromisoformat("1403-01-01T" + clock)
    for sep in (65, "", "TT"):
        with pytest.raises(TypeError):
            JalaliDateTime(1403, 1, 1).isoformat(sep)


def _outcome(func, *args):
    """The result, or the exception type, of calling func(*args)."""
    try:
        return func(*args)
    except Exception as exc:
        return type(exc)


_GREGORIAN_DATE = date(2021, 3, 21)
_GREGORIAN_DATETIME = datetime(2021, 3, 21, 12, 30)
_JALALI_DATE = JalaliDate(1400, 1, 1)
_JALALI_DATETIME = JalaliDateTime(1400, 1, 1, 12, 30)


@pytest.mark.parametrize(
    "op",
    [
        lambda a, b: a == b,
        lambda a, b: a != b,
        lambda a, b: a < b,
        lambda a, b: a <= b,
        lambda a, b: a > b,
        lambda a, b: a >= b,
        lambda a, b: a + b,
        lambda a, b: a - b,
    ],
)
@pytest.mark.parametrize(
    "jalali, gregorian",
    [
        ((_JALALI_DATE, 1), (_GREGORIAN_DATE, 1)),
        ((_JALALI_DATE, "x"), (_GREGORIAN_DATE, "x")),
        ((_JALALI_DATE, _JALALI_DATETIME), (_GREGORIAN_DATE, _GREGORIAN_DATETIME)),
        ((_JALALI_DATE, _GREGORIAN_DATETIME), (_GREGORIAN_DATE, _GREGORIAN_DATETIME)),
        ((_JALALI_DATETIME, 1.5), (_GREGORIAN_DATETIME, 1.5)),
        ((_JALALI_DATETIME, _JALALI_DATE), (_GREGORIAN_DATETIME, _GREGORIAN_DATE)),
        ((_JALALI_DATETIME, _GREGORIAN_DATE), (_GREGORIAN_DATETIME, _GREGORIAN_DATE)),
        ((_JALALI_DATE, timedelta(1)), (_GREGORIAN_DATE, timedelta(1))),
        ((_JALALI_DATETIME, timedelta(1)), (_GREGORIAN_DATETIME, timedelta(1))),
    ],
)
def test_operator_outcomes_match_stdlib(op, jalali, gregorian):
    # Unsupported operands raise TypeError (not NotImplementedError) in both
    # operand orders, and dates never compare or subtract with datetimes.
    for j_args, g_args in ((jalali, gregorian), (jalali[::-1], gregorian[::-1])):
        expected = _outcome(op, *g_args)
        actual = _outcome(op, *j_args)
        mixes_date_and_datetime = any(isinstance(arg, datetime) for arg in g_args) and any(
            isinstance(arg, date) and not isinstance(arg, datetime) for arg in g_args
        )
        if mixes_date_and_datetime and isinstance(expected, timedelta):
            # CPython's C datetime, the reference here, raises TypeError for
            # date/datetime subtraction; PyPy's pure-Python datetime returns a timedelta.
            expected = TypeError
        if isinstance(expected, type):
            assert actual is expected
        elif isinstance(expected, (bool, timedelta)):
            assert actual == expected
        else:
            jalali_cls = type(j_args[0]) if isinstance(j_args[0], JalaliDate) else type(j_args[1])
            assert actual == jalali_cls(expected)


@pytest.mark.parametrize(
    "jalali, gregorian",
    [
        (JalaliDate(1400, 1, 1), date(2021, 3, 21)),
        (JalaliDateTime(1400, 1, 1, 3, 30), datetime(2021, 3, 21, 3, 30)),
        (JalaliDateTime(1400, 1, 1, tzinfo=timezone.utc), datetime(2021, 3, 21, tzinfo=timezone.utc)),
        (
            JalaliDateTime(1400, 1, 1, 3, 30, tzinfo=timezone(timedelta(hours=3.5))),
            datetime(2021, 3, 21, tzinfo=timezone.utc),
        ),
        (
            JalaliDateTime(1400, 8, 16, 1, 30, tzinfo=ZoneInfo("America/New_York"), fold=1),
            datetime(2021, 11, 7, 1, 30, tzinfo=ZoneInfo("America/New_York"), fold=1),
        ),
    ],
)
def test_equal_objects_hash_equal(jalali, gregorian):
    assert jalali == gregorian
    assert hash(jalali) == hash(gregorian)
    assert gregorian in {jalali}
    assert jalali in {gregorian}


def test_time_fields_are_validated_like_datetime():
    for args in ((0, 1.5), (0, 0, 1.0), (0, 0, 0, 1.0), ("1",)):
        with pytest.raises(TypeError):
            JalaliDateTime(1400, 1, 1, *args)
    with pytest.raises(TypeError):
        JalaliDateTime(1400, 1, 1, fold=1.0)
    with pytest.raises(TypeError):
        JalaliDateTime(1400, 1, 1).replace(minute=1.0)
    with pytest.raises(ValueError, match="fold must be either 0 or 1, not 2"):
        JalaliDateTime(1400, 1, 1, fold=2)
    with pytest.raises(TypeError, match="not type 'int'"):
        JalaliDateTime(1400, 1, 1, tzinfo=1)
    value = JalaliDateTime(1400, 1, 1, True, fold=True)
    assert type(value.hour) is int and type(value.fold) is int
    assert value.hour == value.fold == 1
    # date fields and ordinals too (PyPy 3.10's operator.index() returns int subclasses unchanged)
    jdate = JalaliDate(1400, True, True)
    assert type(jdate.month) is int and type(jdate.day) is int
    assert type(JalaliDate.fromordinal(True).day) is int


def test_fromordinal_validation():
    with pytest.raises(ValueError, match="ordinal must be >= 1"):
        JalaliDate.fromordinal(0)
    with pytest.raises(ValueError, match="year must be in"):
        JalaliDate.fromordinal(JalaliDate.max.toordinal() + 1)
    for cls in (JalaliDate, JalaliDateTime):
        with pytest.raises(TypeError):
            cls.fromordinal(1.0)


def test_iso_week_errors_report_the_whole_string():
    for cls in (JalaliDate, JalaliDateTime):
        with pytest.raises(ValueError, match="Invalid isoformat string: '1400-W60-1'"):
            cls.fromisoformat("1400-W60-1")
    with pytest.raises(ValueError, match="year must be in"):
        JalaliDate.fromisocalendar(0, 1, 1)


def test_isoformat_timespec_type():
    with pytest.raises(TypeError):
        JalaliDateTime(1400, 1, 1).isoformat(timespec=1)


def test_tzinfo_errors_propagate():
    from datetime import tzinfo

    class Broken(tzinfo):
        def utcoffset(self, value):
            raise RuntimeError("utcoffset")

        def tzname(self, value):
            raise RuntimeError("tzname")

        def dst(self, value):
            raise RuntimeError("dst")

    value = JalaliDateTime(1400, 1, 1, tzinfo=Broken())
    for method in (value.utcoffset, value.tzname, value.dst):
        with pytest.raises(RuntimeError):
            method()
    with pytest.raises(ValueError, match=r"utcoffset\(\)=1 day, 0:00:00, must be strictly between"):
        JalaliDateTime.check_utc_offset("utcoffset", timedelta(days=1))


def test_naive_aware_messages():
    aware = JalaliDateTime(1400, 1, 1, tzinfo=timezone.utc)
    with pytest.raises(TypeError, match="can't compare offset-naive and offset-aware datetimes"):
        aware < JalaliDateTime(1400, 1, 1)  # noqa: B015
    with pytest.raises(TypeError, match="can't subtract offset-naive and offset-aware datetimes"):
        aware - JalaliDateTime(1400, 1, 1)


@pytest.mark.parametrize("locale", ["en", "fa"])
def test_extra_strftime_directives_round_trip(locale):
    for hour in (0, 9, 12, 21):
        value = JalaliDateTime(1403, 12, 30, hour, 5, 6, locale=locale)
        h12 = hour % 12 or 12
        expected = {
            "%C": "14",
            "%h": value.strftime("%b"),
            "%k": f"{hour:2}",
            "%l": f"{h12:2}",
            "%r": value.strftime("%I:%M:%S %p"),
        }
        if locale == "fa":
            expected = {key: digits.en_to_fa(text) for key, text in expected.items()}
        for directive, text in expected.items():
            assert value.strftime(directive) == text
        for fmt, parsed in (
            ("%F %k:%M", value.replace(second=0)),
            ("%F %l:%M %p", value.replace(second=0)),
            ("%F %r", value),
        ):
            assert JalaliDateTime.strptime(value.strftime(fmt), fmt, locale) == parsed


def test_strptime_matches_stdlib_parsing_rules():
    # whitespace in the format matches any run of whitespace
    assert JalaliDateTime.strptime("1400   1 \t 1", "%Y %m %d") == JalaliDateTime(1400, 1, 1)
    # space-padded hours, as produced by %k and %l
    assert JalaliDateTime.strptime("1400-01-01  3", "%F %H").hour == 3
    assert JalaliDateTime.strptime("1400-01-01  3 PM", "%F %I %p").hour == 15
    # %z and %Z together give a named fixed offset
    value = JalaliDateTime.strptime("1400-01-01 +0330 IRST", "%F %z %Z")
    assert value.utcoffset() == timedelta(hours=3, minutes=30)
    assert value.tzname() == "IRST"
    # CPython's error messages
    with pytest.raises(ValueError, match="stray % in format"):
        JalaliDate.strptime("1400%", "%Y%")
    with pytest.raises(ValueError, match="'Q' is a bad directive in format"):
        JalaliDate.strptime("1400", "%Y%Q")
    with pytest.raises(ValueError, match="time data '1400' does not match format"):
        JalaliDate.strptime("1400", "%Y-%m")
    with pytest.raises(ValueError, match="ISO week directive '%V' is incompatible with the year directive"):
        JalaliDate.strptime("1400 05 1", "%Y %V %u")
    with pytest.raises(ValueError, match="'%j' is not compatible with ISO year directive"):
        JalaliDate.strptime("1400 05 1 3", "%G %V %u %j")
    for args in ((1, "%Y"), ("1400", 1)):
        with pytest.raises(TypeError, match="strptime\\(\\) argument"):
            JalaliDate.strptime(*args)


def test_subclasses_are_preserved():
    class MyDate(JalaliDate):
        pass

    class MyDateTime(JalaliDateTime):
        pass

    d = MyDate(1400, 1, 1)
    for result in (d + timedelta(1), d - timedelta(1), d.replace(day=2), MyDate.fromordinal(5)):
        assert type(result) is MyDate
    assert ".MyDate(1400, 1, 1," in repr(d)

    t = MyDateTime(1400, 1, 1, tzinfo=timezone.utc)
    for result in (t + timedelta(1), t - timedelta(1), t.replace(day=2), t.astimezone(timezone.utc)):
        assert type(result) is MyDateTime
    assert ".MyDateTime(1400, 1, 1, 0, 0, tzinfo=" in repr(t)
