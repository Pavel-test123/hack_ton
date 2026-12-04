from docflow_agent.domain.review.document_type_classifier import (
    DocumentTypeClassifier,
)
from docflow_agent.domain.review.structure_checker import StructureChecker
from docflow_agent.infrastructure.parsing.act_normalizer import ActDocumentNormalizer
from docflow_agent.schemas.drafts.draft_type import DraftType
from docflow_agent.schemas.review.act_unit_kind import ActUnitKind
from docflow_agent.schemas.review.parse_quality_status import ParseQualityStatus


def test_normalizes_resolution_front_and_body() -> None:
    pages = [
        "\n".join(
            [
                "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                "ПОСТАНОВЛЕНИЕ",
                "от 16 февраля 2017 г. № 61",
                "Калининград",
                "Об установлении правил делопроизводства",
                "В соответствии с частью 2 статьи 11 Федерального закона "
                "Правительство Калининградской области постановляет:",
                "1. Установить правила делопроизводства.",
                "2. Постановление вступает в силу со дня опубликования.",
                "Губернатор Калининградской области А.А. Алиханов",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages, source_file="act.pdf")

    assert document.metadata.issuer == "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ"
    assert document.metadata.printed_kind == "ПОСТАНОВЛЕНИЕ"
    assert document.metadata.document_date == "16 февраля 2017 г."
    assert document.metadata.registration_number == "61"
    assert document.metadata.place == "Калининград"
    assert document.metadata.title == "Об установлении правил делопроизводства"
    assert document.parse_quality.status is ParseQualityStatus.OK

    assert [unit.kind for unit in document.units] == [
        ActUnitKind.HEADER,
        ActUnitKind.OTHER,
        ActUnitKind.OTHER,
        ActUnitKind.OTHER,
        ActUnitKind.TITLE,
        ActUnitKind.PREAMBLE,
        ActUnitKind.CLAUSE,
        ActUnitKind.CLAUSE,
        ActUnitKind.SIGNATURE,
    ]
    assert [unit.path for unit in document.units] == [
        "/header",
        "/kind",
        "/date",
        "/place",
        "/title",
        "/preamble",
        "/clauses/0",
        "/clauses/1",
        "/signature_block",
    ]
    assert all(unit.page_from == 1 for unit in document.units)


def test_builds_subclauses_and_attachments_across_pages() -> None:
    pages = [
        "\n".join(
            [
                "ПОСТАНОВЛЕНИЕ",
                "от 3 декабря 2026 г. № 12-п",
                "Об утверждении правил",
                "1. Утвердить правила:",
                "1.1. Первое требование.",
                "1.2. Второе требование.",
            ]
        ),
        "\n".join(
            [
                "2. Контроль возложить на министерство.",
                "ПРИЛОЖЕНИЕ № 1",
                "к постановлению",
                "ПРАВИЛА",
                "1. Общее положение.",
            ]
        ),
    ]

    document = ActDocumentNormalizer().normalize(pages)

    clause_1 = next(
        unit
        for unit in document.units
        if unit.kind is ActUnitKind.CLAUSE and unit.number == "1"
    )
    subclauses = [
        unit for unit in document.units if unit.kind is ActUnitKind.SUBCLAUSE
    ]

    assert [unit.number for unit in subclauses] == ["1.1", "1.2"]
    assert all(unit.parent_id == clause_1.id for unit in subclauses)
    assert clause_1.children_ids == [unit.id for unit in subclauses]
    assert subclauses[0].path == "/clauses/0/subclauses/0"
    assert subclauses[1].path == "/clauses/0/subclauses/1"

    attachment = next(
        unit for unit in document.units if unit.kind is ActUnitKind.ATTACHMENT
    )
    assert document.attachments[0].id == attachment.id
    assert document.attachments[0].title == "ПРИЛОЖЕНИЕ № 1"

    multi_page = next(
        unit for unit in document.units if "Второе требование" in unit.text
    )
    assert multi_page.page_from == 1
    assert multi_page.page_to is None


def test_finds_place_without_document_date() -> None:
    pages = [
        "\n".join(
            [
                "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                "ПОСТАНОВЛЕНИЕ",
                "Калининград, 2026",
                "О мерах поддержки семей",
                "1. Утвердить порядок предоставления мер поддержки.",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)

    assert document.metadata.document_date is None
    assert document.metadata.place == "Калининград, 2026"
    assert document.metadata.title == "О мерах поддержки семей"
    assert document.parse_quality.status is ParseQualityStatus.OK


def test_text_is_not_lost_during_normalization() -> None:
    pages = [
        "ПОСТАНОВЛЕНИЕ\nот 3 декабря 2026 г. № 12-п\nОб утверждении правил",
        "1. Установить порядок.\n2. Контроль возложить на министерство.",
    ]

    document = ActDocumentNormalizer().normalize(pages)

    source = " ".join(" ".join(page.splitlines()) for page in pages)
    normalized_source = " ".join(source.split())
    normalized_units = " ".join(
        " ".join(unit.text.splitlines()) for unit in document.units
    )
    assert normalized_source == " ".join(normalized_units.split())
    assert not any("Не весь текст" in item for item in document.parse_quality.warnings)


def test_empty_pages_are_failed_quality() -> None:
    document = ActDocumentNormalizer().normalize(["", ""])

    assert document.units == []
    assert document.parse_quality.status is ParseQualityStatus.FAILED
    assert document.parse_quality.text_coverage == 0.0
    assert document.parse_quality.warnings


def test_normalizer_and_classifier_work_together() -> None:
    pages = [
        "\n".join(
            [
                "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ",
                "ПОСТАНОВЛЕНИЕ",
                "от 16 февраля 2017 г. N2 61",
                "Калининград",
                "Об установлении правил делопроизводства",
                "Правительство Калининградской области постановляет:",
                "1. Установить правила.",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)
    result = DocumentTypeClassifier().classify(document)

    assert document.metadata.registration_number == "61"
    assert result.document_type is DraftType.GOVERNMENT_RESOLUTION


def test_splits_long_ocr_line_without_line_breaks() -> None:
    page = (
        "ПРАВИТЕЛЬСТВО КАЛИНИНГРАДСКОЙ ОБЛАСТИ ПОСТАНОВЛЕНИЕ "
        "от 16 февраля 2017 г. N2 61 Калининград "
        "Об установлении правил делопроизводства "
        "В соответствии с частью 2 статьи 11 Федерального закона "
        "Правительство Калининградской области постановляет: "
        "1. Установить правила делопроизводства. "
        "2. Постановление вступает в силу со дня опубликования. "
        "Губернатор Калининградской области А.А. Алиханов"
    )

    document = ActDocumentNormalizer().normalize([page])

    kinds = [unit.kind for unit in document.units]
    assert ActUnitKind.HEADER in kinds
    assert ActUnitKind.TITLE in kinds
    assert ActUnitKind.PREAMBLE in kinds
    assert kinds.count(ActUnitKind.CLAUSE) == 2
    assert ActUnitKind.SIGNATURE in kinds
    assert document.metadata.registration_number == "61"
    assert document.metadata.title == "Об установлении правил делопроизводства"


def test_ocr_clause_numbers_i_and_cyrillic_z() -> None:
    pages = [
        "\n".join(
            [
                "УКАЗ",
                "от 24 апреля 2025 г. № 42-у",
                "Калининград",
                "Об установлении ограничительных мероприятий",
                "В соответствии с частью второй статьи 17 Закона "
                "Российской Федерации постановляю:",
                "I. Установить ограничительные мероприятия.",
                "2. Определить:",
                "1) эпизоотическим очагом считать территорию.",
                "З) зоной наблюдения считать территорию.",
                "З. Запретить проведение мероприятий.",
                "4. Осуществить необходимые действия.",
                "5. Указ вступает в силу со дня опубликования.",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)

    clauses = [
        unit for unit in document.units if unit.kind is ActUnitKind.CLAUSE
    ]
    assert [unit.number for unit in clauses] == ["1", "2", "3", "4", "5"]
    findings = StructureChecker().check(document)
    assert not any(finding.type == "CLAUSE_NUMBER_GAP" for finding in findings)


def test_ocr_kind_line_and_signature_are_parsed() -> None:
    pages = [
        "\n".join(
            [
                "УКАЗ ГУБЕРНАТОРА КАЛИНИНГРАДСКОЙ ОБЛАСТИ "
                "от С5 мая 2025 г. N2 46—у",
                "Калининград",
                "О внесении изменений в Указ Губернатора",
                "В соответствии со статьей 7 постановляю:",
                "1. Внести изменения.",
                "2 2. Указ вступает в силу. "
                "Губернатор Калининградской област А.С. Беспрозванных",
            ]
        )
    ]

    document = ActDocumentNormalizer().normalize(pages)

    assert document.metadata.printed_kind == "УКАЗ"
    assert document.metadata.issuer == "Губернатор Калининградской области"
    assert document.metadata.registration_number == "46"
    assert any(
        unit.kind is ActUnitKind.SIGNATURE for unit in document.units
    )
    findings = StructureChecker().check(document)
    assert not any(finding.type == "KIND_MISSING" for finding in findings)
    assert not any(
        finding.type == "SIGNATURE_MISSING" for finding in findings
    )


def test_long_line_keeps_chapter_heading_intact() -> None:
    page = (
        "ПОСТАНОВЛЕНИЕ от 3 декабря 2026 г. № 12-п "
        "Об утверждении правил "
        "1. Утвердить правила согласно приложению. "
        "ПРИЛОЖЕНИЕ № 1 к постановлению "
        "ПРАВИЛА делопроизводства "
        "Глава 1. Общие положения "
        "1. Настоящие правила устанавливают порядок. "
        "2. Требования применяются ко всем органам."
    )

    document = ActDocumentNormalizer().normalize([page])

    chapter = next(
        unit for unit in document.units if unit.kind is ActUnitKind.CHAPTER
    )
    assert chapter.number == "1"
    assert "Общие положения" in chapter.text
    assert chapter.path == "/attachments/0/chapters/0"
