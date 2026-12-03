"""Сопоставление находок с требованиями requirements.json."""

from ...schemas.review.act_document import ActDocument
from ...schemas.review.act_unit_kind import ActUnitKind
from ...schemas.review.requirement import Requirement
from ...schemas.review.requirement_check import RequirementCheck
from ...schemas.review.requirement_status import RequirementStatus
from ...schemas.review.requirements_document import RequirementsDocument
from ...schemas.review.requirements_report import RequirementsReport
from ...schemas.review.review_finding import ReviewFinding

_AUTO_TYPES: dict[str, set[str]] = {
    "R01": {"TYPE_NOT_DETECTED", "KIND_MISMATCH", "ISSUER_MISMATCH"},
    "R02": {"PLACE_MISSING", "PLACE_MISMATCH"},
    "R03": {"TITLE_MISSING", "TITLE_TRAILING_PERIOD"},
    "R04": {
        "CLAUSES_MISSING",
        "CLAUSE_TEXT_EMPTY",
        "CLAUSE_NUMBER_INVALID",
        "CLAUSE_NUMBER_DUPLICATE",
        "CLAUSE_NUMBER_GAP",
        "SUBCLAUSE_WITHOUT_PARENT",
        "SUBCLAUSE_PARENT_MISMATCH",
        "SUBCLAUSE_NUMBER_INVALID",
        "SUBCLAUSE_NUMBER_DUPLICATE",
        "SUBCLAUSE_NUMBER_GAP",
        "CHAPTER_NUMBER_INVALID",
        "CHAPTER_NUMBER_DUPLICATE",
        "CHAPTER_NUMBER_GAP",
        "ARTICLE_NUMBER_INVALID",
        "ARTICLE_NUMBER_DUPLICATE",
        "ARTICLE_NUMBER_GAP",
        "INTERNAL_REFERENCE_MISSING",
    },
    "R06": {"DATE_MISSING", "REGISTRATION_NUMBER_MISSING"},
    "R07": {"SIGNATURE_MISSING", "SIGNATURE_TEXT_SHORT"},
    "R09": {"ATTACHMENT_MISSING", "ATTACHMENT_TITLE_MISSING"},
}

_MANUAL_MESSAGES: dict[str, str] = {
    "R05": (
        "Проверить ссылки на правовые основания вручную: "
        "не должно быть выдуманных норм."
    ),
    "R10": (
        "Проверить адресатов, действия и сроки в пунктах с поручениями."
    ),
    "R11": (
        "Проверить вступление в силу, опубликование и контроль "
        "по предмету и виду акта."
    ),
    "R12": (
        "Проверить изменяемый акт, его актуальную редакцию и структурную единицу."
    ),
    "R13": "Проверить пояснительную записку и чек-лист комплектности пакета.",
    "R14": "Проверить визы и маршрут согласования по Регламенту.",
    "R15": "Проверить подпись, регистрацию, исполнение и передачу в архив.",
    "R16": "Проверить бланк, герб и вёрстку по утверждённому шаблону.",
}


class RequirementsChecker:
    """Проверяет выполнение требований по структуре и реквизитам."""

    def check(
        self,
        document: ActDocument,
        catalog: RequirementsDocument,
        structure_findings: list[ReviewFinding] | None = None,
    ) -> RequirementsReport:
        findings = structure_findings or []
        checks = [
            self._evaluate(requirement, document, findings)
            for requirement in catalog.requirements
        ]
        return RequirementsReport(
            catalog_version=catalog.version,
            total=len(checks),
            passed=self._count(checks, RequirementStatus.PASSED),
            failed=self._count(checks, RequirementStatus.FAILED),
            manual=self._count(checks, RequirementStatus.MANUAL),
            not_applicable=self._count(
                checks,
                RequirementStatus.NOT_APPLICABLE,
            ),
            unknown=self._count(checks, RequirementStatus.UNKNOWN),
            checks=checks,
        )

    def _evaluate(
        self,
        requirement: Requirement,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> RequirementCheck:
        if requirement.id == "R08":
            return self._check_executor(requirement, document)
        if requirement.id == "R09":
            return self._check_attachments(requirement, document, findings)
        if requirement.id in _AUTO_TYPES:
            return self._check_types(
                requirement,
                findings,
                _AUTO_TYPES[requirement.id],
            )
        if requirement.id in _MANUAL_MESSAGES:
            return self._manual(requirement, _MANUAL_MESSAGES[requirement.id])
        if requirement.level.casefold() in {
            "workflow",
            "rendering",
            "package",
            "review_required",
        }:
            return self._manual(
                requirement,
                "Требование проверяется вручную по регламенту и комплектности.",
            )
        if requirement.level.casefold() == "conditional":
            return self._manual(
                requirement,
                "Условное требование: применимость проверяется вручную.",
            )
        return RequirementCheck(
            requirement_id=requirement.id,
            status=RequirementStatus.UNKNOWN,
            message="Для требования не реализована автоматическая проверка.",
        )

    def _check_types(
        self,
        requirement: Requirement,
        findings: list[ReviewFinding],
        types: set[str],
    ) -> RequirementCheck:
        relevant = [finding for finding in findings if finding.type in types]
        if relevant:
            return RequirementCheck(
                requirement_id=requirement.id,
                status=RequirementStatus.FAILED,
                message="; ".join(finding.title for finding in relevant),
                finding_ids=[finding.id for finding in relevant],
            )
        return RequirementCheck(
            requirement_id=requirement.id,
            status=RequirementStatus.PASSED,
            message="Формальных нарушений не найдено.",
        )

    def _check_executor(
        self,
        requirement: Requirement,
        document: ActDocument,
    ) -> RequirementCheck:
        has_executor = any(
            unit.kind is ActUnitKind.EXECUTOR for unit in document.units
        )
        if has_executor:
            return RequirementCheck(
                requirement_id=requirement.id,
                status=RequirementStatus.PASSED,
                message="Исполнитель найден в документе.",
            )
        return self._manual(
            requirement,
            (
                "В публичном скане исполнитель может отсутствовать; "
                "для проекта акта проверить ФИО и телефон на обороте."
            ),
        )

    def _check_attachments(
        self,
        requirement: Requirement,
        document: ActDocument,
        findings: list[ReviewFinding],
    ) -> RequirementCheck:
        relevant = [
            finding
            for finding in findings
            if finding.type in _AUTO_TYPES["R09"]
        ]
        if relevant:
            return RequirementCheck(
                requirement_id=requirement.id,
                status=RequirementStatus.FAILED,
                message="; ".join(finding.title for finding in relevant),
                finding_ids=[finding.id for finding in relevant],
            )
        has_mentions = any(
            "приложени" in unit.text.casefold() for unit in document.units
        )
        if not document.attachments and not has_mentions:
            return RequirementCheck(
                requirement_id=requirement.id,
                status=RequirementStatus.NOT_APPLICABLE,
                message="Ссылок на приложения и приложений не найдено.",
            )
        return RequirementCheck(
            requirement_id=requirement.id,
            status=RequirementStatus.PASSED,
            message="Ссылки на приложения формально согласованы.",
        )

    def _manual(self, requirement: Requirement, message: str) -> RequirementCheck:
        return RequirementCheck(
            requirement_id=requirement.id,
            status=RequirementStatus.MANUAL,
            message=message,
        )

    def _count(
        self,
        checks: list[RequirementCheck],
        status: RequirementStatus,
    ) -> int:
        return sum(1 for check in checks if check.status is status)
