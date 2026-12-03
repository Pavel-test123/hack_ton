from datetime import date
from pathlib import Path

from docflow_agent.domain.review.act_registry import ActRegistry
from docflow_agent.domain.review.reference_checker import ReferenceChecker
from docflow_agent.domain.review.reference_extractor import ReferenceExtractor
from docflow_agent.domain.review.reference_info_builder import ReferenceInfoBuilder
from docflow_agent.infrastructure.rules.act_registry_catalog import (
    ActRegistryCatalog,
)
from docflow_agent.schemas.review.act_document import ActDocument
from docflow_agent.schemas.review.act_record import ActRecord
from docflow_agent.schemas.review.act_status import ActStatus
from docflow_agent.schemas.review.act_unit import ActUnit
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.normative_reference import NormativeReference
from docflow_agent.schemas.review.review_category import ReviewCategory


def _fixture(name: str) -> ActDocument:
    path = Path(__file__).parent / "fixtures" / "review" / name
    return ActDocument.model_validate_json(path.read_text(encoding="utf-8"))


def _reference(
    *,
    act_type: str = "Постановление",
    number: str | None = "61",
    date_value: date | None = date(2017, 2, 16),
    date_text: str | None = "16 февраля 2017 г.",
    title: str | None = None,
    quote: str = "Ссылка на акт.",
) -> NormativeReference:
    return NormativeReference(
        id="REF-001",
        act_type=act_type,
        number=number,
        date=date_value,
        date_text=date_text,
        title=title,
        quote=quote,
    )


def test_extracts_reference_from_clean_fixture() -> None:
    references = ReferenceExtractor().extract(
        _fixture("act_document_clean.json")
    )

    assert len(references) == 1
    reference = references[0]
    assert reference.act_type == "Федеральный закон"
    assert reference.number == "149-ФЗ"
    assert reference.date == date(2006, 7, 27)
    assert reference.title == (
        "Об информации, информационных технологиях и о защите информации"
    )
    assert reference.page_from == 1


def test_extracts_incomplete_reference_without_date_and_number() -> None:
    document = ActDocument(
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.PREAMBLE,
                text=(
                    "В соответствии с Федеральным законом "
                    "«Об информации, информационных технологиях и о защите информации» "
                    "установить порядок."
                ),
                page_from=1,
                path="/preamble",
            )
        ]
    )

    references = ReferenceExtractor().extract(document)

    assert len(references) == 1
    assert references[0].act_type == "Федеральный закон"
    assert references[0].number is None
    assert references[0].date is None
    assert references[0].title == (
        "Об информации, информационных технологиях и о защите информации"
    )


def test_same_full_reference_is_listed_once() -> None:
    text = (
        "В соответствии с Федеральным законом от 27 июля 2006 года "
        "№ 149-ФЗ «Об информации, информационных технологиях и о защите "
        "информации» установить порядок."
    )
    document = ActDocument(
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.PREAMBLE,
                text=text,
                page_from=1,
                path="/preamble",
            ),
            ActUnit(
                id="u-2",
                kind=ActUnitKind.CLAUSE,
                number="1",
                text=text,
                page_from=2,
                path="/clauses/0",
            ),
        ]
    )

    references = ReferenceExtractor().extract(document)

    assert len(references) == 1
    assert references[0].number == "149-ФЗ"


def test_extracts_dotted_date_and_ocr_number() -> None:
    document = ActDocument(
        units=[
            ActUnit(
                id="u-1",
                kind=ActUnitKind.PREAMBLE,
                text=(
                    "В соответствии с Указом Губернатора Калининградской области "
                    "от 28.06.2024 № 58-у «Об утверждении инструкции»."
                ),
                page_from=1,
                path="/preamble",
            ),
            ActUnit(
                id="u-2",
                kind=ActUnitKind.PREAMBLE,
                text=(
                    "На основании постановления Правительства Российской Федерации "
                    "от 15 июня 2009 года N2 477 «Об утверждении Правил»."
                ),
                page_from=2,
                path="/preamble/1",
            ),
        ]
    )

    references = ReferenceExtractor().extract(document)

    assert len(references) == 2
    assert references[0].date == date(2024, 6, 28)
    assert references[0].number == "58-У"
    assert references[0].issuer == "Губернатор Калининградской области"
    assert references[1].date == date(2009, 6, 15)
    assert references[1].number == "477"
    assert references[1].issuer == "Правительство Российской Федерации"


def test_registry_catalog_and_lookup() -> None:
    catalog = ActRegistryCatalog().load()
    registry = ActRegistry(catalog.acts)
    reference = _reference(
        act_type="Федеральный закон",
        number="149-ФЗ",
        date_value=date(2006, 7, 27),
        date_text="27 июля 2006 года",
    )

    record = registry.find(reference)

    assert catalog.version == "v0"
    assert len(catalog.acts) == 6
    assert record is not None
    assert record.number == "149-ФЗ"


def test_clean_reference_passes() -> None:
    catalog = ActRegistryCatalog().load()
    references = ReferenceExtractor().extract(
        _fixture("act_document_clean.json")
    )
    checker = ReferenceChecker(
        ActRegistry(catalog.acts),
        today=date(2026, 12, 3),
    )

    assert checker.check(references) == []


def test_missing_reference_is_major() -> None:
    checker = ReferenceChecker(ActRegistry([]), today=date(2026, 12, 3))

    findings = checker.check([_reference(number="404")])

    assert findings[0].type == "REFERENCE_NOT_FOUND"
    assert findings[0].category is ReviewCategory.REFERENCE
    assert findings[0].severity.value == "major"


def test_repealed_reference_is_critical() -> None:
    record = ActRecord(
        act_type="Постановление",
        number="61",
        date=date(2017, 2, 16),
        title="Отменённое постановление",
        status=ActStatus.REPEALED,
    )
    checker = ReferenceChecker(ActRegistry([record]), today=date(2026, 12, 3))

    findings = checker.check([_reference()])

    assert findings[0].type == "REFERENCE_REPEALED"
    assert findings[0].severity.value == "critical"
    assert findings[0].requires_legal_review is True


def test_known_repealed_rasporyazhenie_100r_is_found() -> None:
    catalog = ActRegistryCatalog().load()
    registry = ActRegistry(catalog.acts)
    reference = _reference(
        act_type="Распоряжение",
        number="100-Р",
        date_value=date(2009, 4, 23),
        date_text="23 апреля 2009 года",
        title="Об образовании рабочей группы по делам казачества",
    )
    checker = ReferenceChecker(registry, today=date(2026, 12, 4))

    findings = checker.check([reference])

    assert findings[0].type == "REFERENCE_REPEALED"
    assert "Об образовании рабочей группы" in findings[0].explanation
    assert "утратил силу" in findings[0].explanation


def test_reference_info_marks_repealed_and_builds_official_search_url() -> None:
    registry = ActRegistry(ActRegistryCatalog().load().acts)
    reference = _reference(
        act_type="Распоряжение",
        number="100-Р",
        date_value=date(2009, 4, 23),
        date_text="23 апреля 2009 года",
        title="Об образовании рабочей группы по делам казачества",
    )

    info = ReferenceInfoBuilder(registry).build([reference])[0]

    assert info.found_in_registry is True
    assert info.status is ActStatus.REPEALED
    assert info.official_url_kind == "search"
    assert info.official_url.startswith("https://publication.pravo.gov.ru/search?q=")
    assert info.notes and "утратил силу" in info.notes


def test_reference_info_prefers_registry_source_url() -> None:
    registry = ActRegistry(ActRegistryCatalog().load().acts)
    reference = _reference(
        act_type="Указ",
        number="58-У",
        date_value=date(2024, 6, 28),
        date_text="28 июня 2024 года",
    )

    info = ReferenceInfoBuilder(registry).build([reference])[0]

    assert info.found_in_registry is True
    assert info.official_url_kind == "registry"
    assert (
        info.official_url
        == "https://publication.pravo.gov.ru/document/3900202406280006"
    )


def test_reference_info_not_found_still_has_official_search_url() -> None:
    registry = ActRegistry(ActRegistryCatalog().load().acts)
    reference = _reference(
        number="404",
        date_value=date(2020, 1, 1),
        date_text="1 января 2020 года",
    )

    info = ReferenceInfoBuilder(registry).build([reference])[0]

    assert info.found_in_registry is False
    assert info.status is None
    assert info.official_url_kind == "search"
    assert info.official_url.startswith("https://publication.pravo.gov.ru/search?q=")


def test_outdated_and_future_editions() -> None:
    outdated = ActRecord(
        act_type="Постановление",
        number="61",
        date=date(2017, 2, 16),
        title="Постановление",
        actual_to=date(2025, 1, 1),
    )
    future = ActRecord(
        act_type="Указ",
        number="58-у",
        date=date(2024, 6, 28),
        title="Указ",
        actual_from=date(2027, 1, 1),
    )

    outdated_findings = ReferenceChecker(
        ActRegistry([outdated]),
        today=date(2026, 12, 3),
    ).check([_reference()])
    future_findings = ReferenceChecker(
        ActRegistry([future]),
        today=date(2026, 12, 3),
    ).check(
        [
            _reference(
                act_type="Указ",
                number="58-у",
                date_value=date(2024, 6, 28),
                date_text="28 июня 2024 года",
            )
        ]
    )

    assert outdated_findings[0].type == "REFERENCE_OUTDATED"
    assert future_findings[0].type == "REFERENCE_NOT_YET_ACTIVE"


def test_incomplete_reference_and_date_mismatch() -> None:
    incomplete = _reference(number=None, date_value=None, date_text=None)
    record = ActRecord(
        act_type="Постановление",
        number="61",
        date=date(2018, 2, 16),
        title="Постановление",
    )
    mismatch = _reference(title="Совершенно другой заголовок")

    incomplete_findings = ReferenceChecker(
        ActRegistry([]),
        today=date(2026, 12, 3),
    ).check([incomplete])
    mismatch_findings = ReferenceChecker(
        ActRegistry([record]),
        today=date(2026, 12, 3),
    ).check([mismatch])

    assert incomplete_findings[0].type == "REFERENCE_INCOMPLETE"
    assert any(
        item.type == "REFERENCE_DETAILS_MISMATCH" for item in mismatch_findings
    )


def test_unknown_status_is_info() -> None:
    record = ActRecord(
        act_type="Постановление",
        number="61",
        date=date(2017, 2, 16),
        title="Постановление",
        status=ActStatus.UNKNOWN,
    )

    findings = ReferenceChecker(
        ActRegistry([record]),
        today=date(2026, 12, 3),
    ).check([_reference()])

    assert findings[0].type == "REFERENCE_NOT_VERIFIED"
    assert findings[0].severity.value == "info"
