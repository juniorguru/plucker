import re
from collections.abc import Generator
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from scrapy import Request, Spider as BaseSpider
from scrapy.http import TextResponse

from jg.plucker.items import Meetup
from jg.plucker.scrapers import UnexpectedDataError


HoursT = tuple[time, time]


DATE_RE = re.compile(r"(\d{1,2})\.(?:–(\d{1,2})\.)?\s+(\w+)\s+(\d{4})")

MONTHS = {
    "ledna": 1,
    "února": 2,
    "března": 3,
    "dubna": 4,
    "května": 5,
    "června": 6,
    "července": 7,
    "srpna": 8,
    "září": 9,
    "října": 10,
    "listopadu": 11,
    "prosince": 12,
}

HOURS_RE = re.compile(r"(\d{1,2}):(\d{2})[–-](\d{1,2}):(\d{2})")

WEEKDAY_HOURS_RE = re.compile(r"(\w+) (\d{1,2})[–-](\d{1,2})")

WEEKDAYS = {"SO": 5, "NE": 6}

# The site puts this in the same kind of element as the hours
FREE_ENTRY_TEXT = "vstup zdarma"


class Spider(BaseSpider):
    name = "meetups-makerfaire"

    start_urls = ["https://makerfaire.cz/"]

    min_items = 1

    prague_tz = ZoneInfo("Europe/Prague")

    default_start_time = time(8, 0)

    default_end_time = time(18, 0)

    def parse(self, response: TextResponse) -> Generator[Request]:
        self.logger.debug(f"Parsing {response.url}")
        # Extract city URLs from the index page
        city_links = response.xpath(
            '//a[contains(@class, "mf-festival__row")]/@href'
        ).getall()
        self.logger.info(f"Found {len(city_links)} city links")

        for link in city_links:
            url = response.urljoin(link)
            self.logger.debug(f"Following city link: {url}")
            yield Request(url=url, callback=self.parse_city)

    def parse_city(self, response: TextResponse) -> Generator[Meetup]:
        # Extract city name from heading
        city_title = response.xpath('//h1[@class="brxe-heading"]/text()').get()
        if not city_title:
            self.logger.error(f"Could not find city title at {response.url}")
            return

        # The heading can contain more than the city, e.g. "& REUSE festival"
        city_name = parse_city_name(
            response.xpath('//meta[@property="og:title"]/@content').getall()
        )

        # Extract date range
        date_text = response.xpath(
            '//div[contains(@class, "city-hero__date")]/text()'
        ).get()
        if not date_text:
            self.logger.error(f"Could not find date at {response.url}")
            return

        # Extract address/venue
        address_nodes = response.xpath(
            '//*[contains(@class, "city-hero__place")]//text()'
        ).getall()
        address_text = " ".join(
            part.strip() for part in address_nodes if part and part.strip()
        )
        if not address_text:
            self.logger.error(f"Could not find address at {response.url}")
            return

        # Full location includes both venue and city
        location = f"{address_text}, {city_name}"

        time_texts = response.xpath(
            '//div[contains(@class, "city-hero__time")]/text()'
        ).getall()

        self.logger.debug(f"Parsing dates: {date_text}, times: {time_texts}")
        days = parse_days(date_text)
        hours = parse_hours(time_texts, days)
        for day_index, day in enumerate(days, start=1):
            title = f"{city_title} ({day_index}. den)" if len(days) > 1 else city_title
            yield self.create_meetup(title, location, response.url, day, hours.get(day))

    def create_meetup(
        self,
        title: str,
        location: str,
        source_url: str,
        event_date: date,
        hours: HoursT | None,
    ) -> Meetup:
        """Create a meetup item with the given parameters."""
        start_time, end_time = hours or (self.default_start_time, self.default_end_time)
        self.logger.info(f"Event: {title} ({event_date})")
        return Meetup(
            title=title,
            url=source_url,
            description=None,
            starts_at=datetime.combine(event_date, start_time, tzinfo=self.prague_tz),
            ends_at=datetime.combine(event_date, end_time, tzinfo=self.prague_tz),
            location=location,
            source_url=source_url,
            series_name="Maker Faire",
            series_org="komunita technologických kutilů",
            series_url="https://makerfaire.cz/",
        )


def parse_city_name(og_titles: list[str]) -> str:
    """
    Pick the city name from the page's og:title values

    Pages have one with just the city name, some also have an SEO title,
    e.g. "Maker Faire Brno | 16. října 2027".
    """
    city_names = [
        og_title for og_title in og_titles if not og_title.startswith("Maker Faire ")
    ]
    if len(city_names) != 1:
        raise UnexpectedDataError(f"Could not find city name in: {og_titles!r}")
    return city_names[0]


def parse_days(date_text: str) -> list[date]:
    """
    Parse days of the event

    The text is either a single day, e.g. "23. května 2026", or a range within
    one month, e.g. "17.–18. října 2026".
    """
    match = DATE_RE.fullmatch(date_text.strip())
    if not match or match[3] not in MONTHS:
        raise UnexpectedDataError(f"Could not parse date: {date_text!r}")
    first_day, last_day = int(match[1]), int(match[2] or match[1])
    if first_day > last_day:
        raise UnexpectedDataError(f"Invalid date range: {date_text!r}")
    month, year = MONTHS[match[3]], int(match[4])
    return [date(year, month, day) for day in range(first_day, last_day + 1)]


def parse_hours(time_texts: list[str], days: list[date]) -> dict[date, HoursT]:
    """
    Find out opening hours for each of the days

    The hours are either the same for all days, e.g. "10:00–17:00", or given
    by weekday, e.g. "SO 10–18, NE 10-16". Returns an empty dict if there are none.
    """
    texts = [text.strip() for text in time_texts]
    texts = [text for text in texts if text and text != FREE_ENTRY_TEXT]
    if not texts:
        return {}
    if len(texts) > 1:
        raise UnexpectedDataError(f"Found more than one text with hours: {texts!r}")
    text = texts[0]

    if match := HOURS_RE.fullmatch(text):
        start_hour, start_minute, end_hour, end_minute = map(int, match.groups())
        hours = (time(start_hour, start_minute), time(end_hour, end_minute))
        return dict.fromkeys(days, hours)

    hours_by_weekday: dict[int, HoursT] = {}
    for part in text.split(", "):
        match = WEEKDAY_HOURS_RE.fullmatch(part)
        if not match or match[1] not in WEEKDAYS:
            raise UnexpectedDataError(f"Could not parse hours: {text!r}")
        weekday = WEEKDAYS[match[1]]
        if weekday in hours_by_weekday:
            raise UnexpectedDataError(f"Repeated weekday in hours: {text!r}")
        hours_by_weekday[weekday] = (time(int(match[2])), time(int(match[3])))
    if sorted(hours_by_weekday) != sorted(day.weekday() for day in days):
        raise UnexpectedDataError(f"Days {days!r} don't match hours: {text!r}")
    return {day: hours_by_weekday[day.weekday()] for day in days}
