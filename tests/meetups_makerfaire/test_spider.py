from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from scrapy.http.response.html import HtmlResponse

from jg.plucker.items import Meetup
from jg.plucker.meetups_makerfaire.spider import (
    Spider,
    parse_city_name,
    parse_days,
    parse_hours,
)
from jg.plucker.scrapers import UnexpectedDataError


FIXTURES_DIR = Path(__file__).parent


def test_parse_index():
    """Test parsing the index page to extract city links."""
    response = HtmlResponse(
        "https://makerfaire.cz/",
        body=Path(FIXTURES_DIR / "index.html").read_bytes(),
    )
    requests = list(Spider().parse(response))

    assert [request.url for request in requests] == [
        "https://makerfaire.cz/rychnov-nad-kneznou/",
        "https://makerfaire.cz/praha/",
        "https://makerfaire.cz/vrchlabi/",
        "https://makerfaire.cz/mlada-boleslav/",
        "https://makerfaire.cz/ceske-budejovice/",
    ]


def test_parse_multi_day_event():
    """Test parsing detail page with 2-day event without time (Brno)."""
    response = HtmlResponse(
        "https://makerfaire.cz/brno/",
        body=Path(FIXTURES_DIR / "detail-multi-days.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 2

    # Check first day
    meetup1 = meetups[0]
    assert isinstance(meetup1, Meetup)
    assert meetup1["title"] == "Maker Faire Brno (1. den)"
    assert meetup1["location"] == "Brněnské výstaviště, Brno"
    assert meetup1["url"] == "https://makerfaire.cz/brno/"
    assert meetup1["source_url"] == "https://makerfaire.cz/brno/"
    assert meetup1["series_name"] == "Maker Faire"
    assert meetup1["series_org"] == "komunita technologických kutilů"
    assert meetup1["series_url"] == "https://makerfaire.cz/"
    assert meetup1["starts_at"] == datetime(
        2026, 10, 17, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup1["ends_at"] == datetime(
        2026, 10, 17, 18, 0, tzinfo=ZoneInfo("Europe/Prague")
    )

    # Check second day
    meetup2 = meetups[1]
    assert meetup2["title"] == "Maker Faire Brno (2. den)"
    assert meetup2["location"] == "Brněnské výstaviště, Brno"
    assert meetup2["starts_at"] == datetime(
        2026, 10, 18, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup2["ends_at"] == datetime(
        2026, 10, 18, 18, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


def test_parse_single_day_event():
    """Test parsing detail page with single-day event without time (Rychnov nad Kněžnou)."""
    response = HtmlResponse(
        "https://makerfaire.cz/rychnov-nad-kneznou/",
        body=Path(FIXTURES_DIR / "detail.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 1

    meetup = meetups[0]

    assert isinstance(meetup, Meetup)
    assert meetup["title"] == "Maker Faire Rychnov nad Kněžnou"
    assert meetup["location"] == "Zámecká jízdárna, Rychnov nad Kněžnou"
    assert meetup["url"] == "https://makerfaire.cz/rychnov-nad-kneznou/"
    assert meetup["source_url"] == "https://makerfaire.cz/rychnov-nad-kneznou/"
    assert meetup["starts_at"] == datetime(
        2026, 4, 19, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup["ends_at"] == datetime(
        2026, 4, 19, 18, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


def test_parse_single_day_with_time():
    """Test parsing detail page with single-day event with time (Ostrava)."""
    response = HtmlResponse(
        "https://makerfaire.cz/ostrava/",
        body=Path(FIXTURES_DIR / "detail-time.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 1

    meetup = meetups[0]

    assert isinstance(meetup, Meetup)
    assert meetup["title"] == "Maker Faire Ostrava"
    assert meetup["location"] == "Trojhalí Karolina, Ostrava"
    assert meetup["url"] == "https://makerfaire.cz/ostrava/"
    assert meetup["source_url"] == "https://makerfaire.cz/ostrava/"
    assert meetup["starts_at"] == datetime(
        2026, 5, 23, 10, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup["ends_at"] == datetime(
        2026, 5, 23, 17, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


def test_parse_something_that_looks_like_time_but_isnt():
    response = HtmlResponse(
        "https://makerfaire.cz/mlada-boleslav/",
        body=Path(FIXTURES_DIR / "detail-not-time.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 1

    meetup = meetups[0]

    assert isinstance(meetup, Meetup)
    assert meetup["title"] == "Maker Faire Mladá Boleslav"
    assert meetup["location"] == "Pluhárna, Mladá Boleslav"
    assert meetup["url"] == "https://makerfaire.cz/mlada-boleslav/"
    assert meetup["source_url"] == "https://makerfaire.cz/mlada-boleslav/"
    assert meetup["starts_at"] == datetime(
        2026, 9, 19, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup["ends_at"] == datetime(
        2026, 9, 19, 18, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


def test_parse_complicated_location():
    response = HtmlResponse(
        "https://makerfaire.cz/ceske-budejovice/",
        body=Path(FIXTURES_DIR / "detail-location.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 1

    meetup = meetups[0]

    assert isinstance(meetup, Meetup)
    assert meetup["title"] == "Maker Faire České Budějovice"
    assert (
        meetup["location"]
        == "Národní pavilon Z – Výstaviště České Budějovice, České Budějovice"
    )
    assert meetup["url"] == "https://makerfaire.cz/ceske-budejovice/"
    assert meetup["source_url"] == "https://makerfaire.cz/ceske-budejovice/"
    assert meetup["starts_at"] == datetime(
        2026, 10, 3, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )
    assert meetup["ends_at"] == datetime(
        2026, 10, 3, 18, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


def test_parse_heading_with_suffix():
    """Test that extra text in the heading doesn't leak to the location"""
    response = HtmlResponse(
        "https://makerfaire.cz/ceske-budejovice/",
        body=Path(FIXTURES_DIR / "detail-heading-suffix.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert len(meetups) == 1
    assert meetups[0]["title"] == "Maker Faire České Budějovice & REUSE festival"
    assert (
        meetups[0]["location"]
        == "Národní pavilon Z\u00a0– Výstaviště České Budějovice, České Budějovice"
    )
    assert meetups[0]["starts_at"] == datetime(
        2027, 10, 2, 8, 0, tzinfo=ZoneInfo("Europe/Prague")
    )


@pytest.mark.parametrize(
    "og_titles",
    [
        ["Brno"],
        ["Maker Faire Brno | 16. října 2027", "Brno"],
    ],
)
def test_parse_city_name(og_titles: list[str]):
    assert parse_city_name(og_titles) == "Brno"


@pytest.mark.parametrize(
    "og_titles",
    [
        [],
        ["Maker Faire Brno | 16. října 2027"],
        ["Brno", "Ostrava"],
    ],
)
def test_parse_city_name_unexpected(og_titles: list[str]):
    with pytest.raises(UnexpectedDataError, match="city name"):
        parse_city_name(og_titles)


def test_parse_weekday_hours():
    """Test parsing detail page with different hours for each day (Prague)"""
    response = HtmlResponse(
        "https://makerfaire.cz/praha/",
        body=Path(FIXTURES_DIR / "detail-weekday-hours.html").read_bytes(),
    )
    meetups = list(Spider().parse_city(response))

    assert [
        (meetup["title"], meetup["starts_at"], meetup["ends_at"]) for meetup in meetups
    ] == [
        (
            "Maker Faire Prague (1. den)",
            datetime(2027, 5, 22, 10, 0, tzinfo=ZoneInfo("Europe/Prague")),
            datetime(2027, 5, 22, 18, 0, tzinfo=ZoneInfo("Europe/Prague")),
        ),
        (
            "Maker Faire Prague (2. den)",
            datetime(2027, 5, 23, 10, 0, tzinfo=ZoneInfo("Europe/Prague")),
            datetime(2027, 5, 23, 16, 0, tzinfo=ZoneInfo("Europe/Prague")),
        ),
    ]


@pytest.mark.parametrize(
    "date_text, expected",
    [
        ("23. května 2026", [date(2026, 5, 23)]),
        ("2.\u00a0října 2027", [date(2027, 10, 2)]),
        ("17.–18. října 2026", [date(2026, 10, 17), date(2026, 10, 18)]),
        ("22.–23.\u00a0května 2027", [date(2027, 5, 22), date(2027, 5, 23)]),
    ],
)
def test_parse_days(date_text: str, expected: list[date]):
    assert parse_days(date_text) == expected


@pytest.mark.parametrize(
    "date_text",
    [
        "",
        "května 2026",
        "23. květen 2026",
        "23. května",
        "23. května 2026 a 24. května 2026",
        "18.–17. října 2026",
        "31. května – 1. června 2026",
    ],
)
def test_parse_days_unexpected(date_text: str):
    with pytest.raises(UnexpectedDataError, match="date"):
        parse_days(date_text)


SATURDAY = date(2027, 5, 22)

SUNDAY = date(2027, 5, 23)


@pytest.mark.parametrize(
    "time_text",
    [
        "10:00–17:00",  # en dash
        "10:00-17:00",  # hyphen
    ],
)
def test_parse_hours_same_for_all_days(time_text: str):
    assert parse_hours([time_text], [SATURDAY, SUNDAY]) == {
        SATURDAY: (time(10, 0), time(17, 0)),
        SUNDAY: (time(10, 0), time(17, 0)),
    }


def test_parse_hours_by_weekday():
    assert parse_hours(["SO 10–18, NE 10-16"], [SATURDAY, SUNDAY]) == {
        SATURDAY: (time(10, 0), time(18, 0)),
        SUNDAY: (time(10, 0), time(16, 0)),
    }


def test_parse_hours_ignores_free_entry():
    assert parse_hours(["10:00–17:00", "vstup zdarma"], [SATURDAY]) == {
        SATURDAY: (time(10, 0), time(17, 0)),
    }


@pytest.mark.parametrize("time_texts", [[], ["vstup zdarma"]])
def test_parse_hours_missing(time_texts: list[str]):
    assert parse_hours(time_texts, [SATURDAY]) == {}


@pytest.mark.parametrize(
    "time_texts, days",
    [
        pytest.param(["invalid"], [SATURDAY], id="unknown text"),
        pytest.param(["10:00—17:00"], [SATURDAY], id="em dash"),
        pytest.param(["10:00 – 17:00"], [SATURDAY], id="spaces"),
        pytest.param(["od 10:00–17:00"], [SATURDAY], id="extra text"),
        pytest.param(
            ["SO 10:00–18:00, NE 10:00–16:00"], [SATURDAY, SUNDAY], id="unseen format"
        ),
        pytest.param(["10:00–17:00", "9:00–12:00"], [SATURDAY], id="two hours"),
        pytest.param(["SO 10–18"], [SATURDAY, SUNDAY], id="day without hours"),
        pytest.param(["SO 10–18, NE 10-16"], [SATURDAY], id="hours without day"),
        pytest.param(["SO 10–18, SO 10-16"], [SATURDAY], id="repeated weekday"),
        pytest.param(["PÁ 10–18"], [date(2027, 5, 21)], id="unseen weekday"),
    ],
)
def test_parse_hours_unexpected(time_texts: list[str], days: list[date]):
    with pytest.raises(UnexpectedDataError, match="hours"):
        parse_hours(time_texts, days)
