"""Decoupled SWI-Prolog engine abstraction supporting Janus and subprocess modes.

Security & concurrency rules:
- Never concatenate untrusted user input directly into Prolog query strings.
- All operations exposed by PrologEngine accept strictly validated Python types
  and pass structured JSON through parameterized Janus bindings or subprocess stdin.
- Enforce bounded payload size, component/candidate count, and global wall-clock deadlines
  including Janus RLock acquisition wait time.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, cast
from uuid import UUID

from app.core.config import Settings, get_settings
from app.functional.compatibility_contract import (
    ChipsetMatrixEntry,
    CompatibilityEvaluationResult,
    EvidenceQuality,
    LogicalConclusion,
    NormalizedComponent,
    RuleEvaluation,
    serialize_evaluation_payload,
)
from app.functional.component_roles import ComponentRole
from app.functional.provenance import VerificationStatus
from app.functional.recommendation_contract import (
    DEFAULT_MAX_SEARCH_NODES,
    PricedCandidateComponent,
    PrologProposalItem,
    PrologProposalRecord,
    PrologRecommendationResult,
    RecommendationProfileSpec,
    RecommendationStopReason,
    serialize_recommendation_payload,
)

logger = logging.getLogger(__name__)

PrologMode = Literal["janus", "subprocess", "unavailable"]

MAX_EVALUATION_COMPONENTS = 32
MAX_CHIPSET_MATRIX_ROWS = 500
CANDIDATES_PER_BATCH = 32
MAX_EVALUATION_PAYLOAD_BYTES = 262_144  # 256 KiB
MAX_RECOMMENDATION_PAYLOAD_BYTES = 524_288  # 512 KiB
MAX_RECOMMENDATION_TOTAL_CANDIDATES = 180
DEFAULT_EVALUATION_TIMEOUT_SECONDS = 3.0
DEFAULT_RECOMMENDATION_TIMEOUT_SECONDS = 5.0
MAX_EVALUATION_TIMEOUT_SECONDS = 10.0

_VALID_CONCLUSIONS: frozenset[str] = frozenset(
    {"COMPATIBLE", "CONFLICTO", "CONDICIONAL", "INDETERMINADO", "NO_EVALUABLE"}
)
_VALID_EVIDENCE_QUALITIES: frozenset[str] = frozenset(
    {"COMERCIAL_POR_VERIFICAR", "MATRIZ_GENERICA_CHIPSET", "CERTIFICADA", "INSUFICIENTE"}
)
_VALID_STOP_REASONS: frozenset[str] = frozenset(
    {"EXHAUSTED", "MAX_NODES_REACHED", "TIME_LIMIT_REACHED", "INSUFFICIENT_CATALOG"}
)

_WINDOWS_DEFAULT_SWIPL_CANDIDATES: tuple[Path, ...] = (
    Path(r"C:\Program Files\swipl\bin\swipl.exe"),
    Path(r"C:\Program Files (x86)\swipl\bin\swipl.exe"),
)


class PrologEvaluationError(RuntimeError):
    """Structured error raised when SWI-Prolog evaluation or search fails."""


class PrologTimeoutError(PrologEvaluationError):
    """Raised when a Prolog operation or Janus lock wait exceeds its time limit."""


class PrologPayloadTooLargeError(PrologEvaluationError):
    """Raised when a request exceeds safe component, candidate, or byte limits."""


@dataclass(frozen=True, slots=True)
class PrologStatus:
    """Snapshot of the SWI-Prolog / Janus runtime availability."""

    available: bool
    mode: PrologMode
    swipl_path: str | None
    janus_available: bool
    smoke_check_passed: bool
    detail: str


def detect_swipl_executable(configured_path: str | None = None) -> Path | None:
    """Locate the swipl executable without modifying global system PATH."""
    if configured_path:
        candidate = Path(configured_path).expanduser()
        if candidate.is_file():
            return candidate
        logger.warning("Configured SWIPL_PATH does not point to an existing file: %s", candidate)

    which_path = shutil.which("swipl")
    if which_path:
        return Path(which_path)

    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        candidates = list(_WINDOWS_DEFAULT_SWIPL_CANDIDATES)
        if local_app_data:
            candidates.append(Path(local_app_data) / "Programs" / "swipl" / "bin" / "swipl.exe")
        for candidate in candidates:
            if candidate.is_file():
                return candidate

    return None


def _prepare_windows_dll_path(swipl_executable: Path | None) -> None:
    """Make libswipl.dll discoverable to the current Python process on Windows only."""
    if sys.platform != "win32" or swipl_executable is None:
        return

    bin_dir = str(swipl_executable.parent)
    if hasattr(os, "add_dll_directory"):
        try:
            os.add_dll_directory(bin_dir)
        except OSError:
            logger.debug("Could not add DLL directory %s", bin_dir)

    current_path = os.environ.get("PATH", "")
    if bin_dir.lower() not in current_path.lower():
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{current_path}"


def _validate_timeout(timeout_seconds: float) -> float:
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or timeout_seconds <= 0
        or timeout_seconds > MAX_EVALUATION_TIMEOUT_SECONDS
    ):
        raise ValueError(
            f"timeout_seconds must be in (0, {MAX_EVALUATION_TIMEOUT_SECONDS}], "
            f"got {timeout_seconds!r}."
        )
    return float(timeout_seconds)


def _validate_and_encode_payload(
    components: Sequence[NormalizedComponent],
    chipset_matrix: Sequence[ChipsetMatrixEntry],
    timeout_seconds: float,
) -> tuple[str, float]:
    bounded_timeout = _validate_timeout(timeout_seconds)

    if len(components) > MAX_EVALUATION_COMPONENTS:
        raise PrologPayloadTooLargeError(
            f"Configuration exceeds max component limit ({len(components)} > "
            f"{MAX_EVALUATION_COMPONENTS})."
        )

    if len(chipset_matrix) > MAX_CHIPSET_MATRIX_ROWS:
        raise PrologPayloadTooLargeError(
            f"Chipset matrix exceeds max row limit ({len(chipset_matrix)} > "
            f"{MAX_CHIPSET_MATRIX_ROWS})."
        )

    payload = serialize_evaluation_payload(components, chipset_matrix)
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    size_bytes = len(encoded.encode("utf-8"))
    if size_bytes > MAX_EVALUATION_PAYLOAD_BYTES:
        raise PrologPayloadTooLargeError(
            f"Serialized evaluation payload exceeds limit ({size_bytes} > "
            f"{MAX_EVALUATION_PAYLOAD_BYTES} bytes)."
        )

    return encoded, bounded_timeout


def _validate_and_encode_recommendation_payload(
    *,
    budget_pen: Decimal,
    profile: RecommendationProfileSpec,
    candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
    chipset_matrix: Sequence[ChipsetMatrixEntry],
    max_alternatives: int,
    max_nodes: int,
    timeout_seconds: float,
    soft_time_limit_seconds: float | None,
) -> tuple[str, float]:
    bounded_timeout = _validate_timeout(timeout_seconds)

    if max_alternatives < 1 or max_alternatives > 3:
        raise ValueError(f"max_alternatives must be in [1, 3], got {max_alternatives!r}.")
    if max_nodes < 1 or max_nodes > 50_000:
        raise ValueError(f"max_nodes must be in [1, 50000], got {max_nodes!r}.")

    total_candidates = sum(len(pool) for pool in candidates_by_role.values())
    if total_candidates > MAX_RECOMMENDATION_TOTAL_CANDIDATES:
        raise PrologPayloadTooLargeError(
            f"Recommendation candidate pool exceeds limit ({total_candidates} > "
            f"{MAX_RECOMMENDATION_TOTAL_CANDIDATES})."
        )

    if len(chipset_matrix) > MAX_CHIPSET_MATRIX_ROWS:
        raise PrologPayloadTooLargeError(
            f"Chipset matrix exceeds max row limit ({len(chipset_matrix)} > "
            f"{MAX_CHIPSET_MATRIX_ROWS})."
        )

    effective_soft = (
        max(0.05, bounded_timeout * 0.85)
        if soft_time_limit_seconds is None
        else min(bounded_timeout, max(0.05, float(soft_time_limit_seconds)))
    )
    payload = serialize_recommendation_payload(
        budget_pen=budget_pen,
        profile=profile,
        candidates_by_role=candidates_by_role,
        chipset_matrix=chipset_matrix,
        max_alternatives=max_alternatives,
        max_nodes=max_nodes,
        soft_time_limit_seconds=effective_soft,
    )
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    size_bytes = len(encoded.encode("utf-8"))
    if size_bytes > MAX_RECOMMENDATION_PAYLOAD_BYTES:
        raise PrologPayloadTooLargeError(
            f"Serialized recommendation payload exceeds limit ({size_bytes} > "
            f"{MAX_RECOMMENDATION_PAYLOAD_BYTES} bytes)."
        )

    return encoded, bounded_timeout


def _as_str_tuple(raw: Any, field_name: str) -> tuple[str, ...]:
    if not isinstance(raw, list):
        raise PrologEvaluationError(f"Expected list for '{field_name}', got {type(raw).__name__}.")
    return tuple(str(item) for item in raw)


def _parse_evaluation_result(
    raw_json: str,
    *,
    engine_mode: PrologMode,
) -> CompatibilityEvaluationResult:
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise PrologEvaluationError(f"Invalid JSON returned by Prolog engine: {exc}") from exc

    if not isinstance(data, dict):
        raise PrologEvaluationError("Expected JSON object from Prolog engine.")

    try:
        overall_status = VerificationStatus(str(data["overall_status"]))
        is_complete = bool(data["is_complete"])
        present_roles = _as_str_tuple(data["present_roles"], "present_roles")
        missing_roles = _as_str_tuple(data["missing_roles"], "missing_roles")
        omitted_rules = _as_str_tuple(data["omitted_rules"], "omitted_rules")
        conditions = _as_str_tuple(data["conditions"], "conditions")
        missing_data = _as_str_tuple(data["missing_data"], "missing_data")
        raw_rules = data["rules"]
    except (KeyError, ValueError) as exc:
        raise PrologEvaluationError(f"Malformed evaluation payload from Prolog: {exc}") from exc

    if not isinstance(raw_rules, list):
        raise PrologEvaluationError("Expected list for 'rules' in Prolog evaluation payload.")

    parsed_rules: list[RuleEvaluation] = []
    for item in raw_rules:
        if not isinstance(item, dict):
            raise PrologEvaluationError("Each rule entry from Prolog must be a JSON object.")
        try:
            conclusion = str(item["logical_conclusion"])
            evidence_q = str(item["evidence_quality"])
            if conclusion not in _VALID_CONCLUSIONS:
                raise ValueError(f"Unknown logical_conclusion: {conclusion!r}")
            if evidence_q not in _VALID_EVIDENCE_QUALITIES:
                raise ValueError(f"Unknown evidence_quality: {evidence_q!r}")

            parsed_rules.append(
                RuleEvaluation(
                    rule_code=str(item["rule_code"]),
                    status=VerificationStatus(str(item["status"])),
                    logical_conclusion=cast(LogicalConclusion, conclusion),
                    evidence_quality=cast(EvidenceQuality, evidence_q),
                    component_ids=_as_str_tuple(item["component_ids"], "rule.component_ids"),
                    roles=_as_str_tuple(item["roles"], "rule.roles"),
                    explanation=str(item["explanation"]),
                    conditions=_as_str_tuple(item["conditions"], "rule.conditions"),
                    missing_data=_as_str_tuple(item["missing_data"], "rule.missing_data"),
                )
            )
        except (KeyError, ValueError) as exc:
            raise PrologEvaluationError(f"Malformed rule entry from Prolog: {exc}") from exc

    return CompatibilityEvaluationResult(
        overall_status=overall_status,
        is_complete=is_complete,
        present_roles=present_roles,
        missing_roles=missing_roles,
        omitted_rules=omitted_rules,
        rules=tuple(parsed_rules),
        conditions=conditions,
        missing_data=missing_data,
        engine_mode=engine_mode,
    )


def _parse_recommendation_result(
    raw_json: str,
    *,
    engine_mode: PrologMode,
) -> PrologRecommendationResult:
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise PrologEvaluationError(
            f"Invalid JSON returned by Prolog recommendation engine: {exc}"
        ) from exc

    if not isinstance(data, dict):
        raise PrologEvaluationError("Expected JSON object from Prolog recommendation engine.")

    try:
        stop_reason = str(data["stop_reason"])
        if stop_reason not in _VALID_STOP_REASONS:
            raise ValueError(f"Unknown stop_reason: {stop_reason!r}")
        nodes_explored = int(data["nodes_explored"])
        valid_found = int(data["valid_combinations_found"])
        search_truncated = bool(data["search_truncated"])
        raw_proposals = data["proposals"]
    except (KeyError, ValueError, TypeError) as exc:
        raise PrologEvaluationError(f"Malformed recommendation payload from Prolog: {exc}") from exc

    if not isinstance(raw_proposals, list):
        raise PrologEvaluationError("Expected list for 'proposals' in Prolog recommendation.")

    parsed_proposals: list[PrologProposalRecord] = []
    for entry in raw_proposals:
        if not isinstance(entry, dict):
            raise PrologEvaluationError("Each proposal entry from Prolog must be a JSON object.")
        try:
            raw_items = entry["items"]
            if not isinstance(raw_items, list):
                raise ValueError("Proposal 'items' must be a list.")
            parsed_items = tuple(
                PrologProposalItem(
                    product_id=UUID(str(item["product_id"])),
                    role=ComponentRole(str(item["role"])),
                    quantity=int(item["quantity"]),
                )
                for item in raw_items
            )
            parsed_proposals.append(
                PrologProposalRecord(
                    signature=str(entry["signature"]),
                    total_cents=int(entry["total_cents"]),
                    conditional_rule_count=int(entry["conditional_rule_count"]),
                    allocation_deviation_penalty_bp=int(entry["allocation_deviation_penalty_bp"]),
                    unused_budget_cents=int(entry["unused_budget_cents"]),
                    items=parsed_items,
                )
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise PrologEvaluationError(f"Malformed proposal entry from Prolog: {exc}") from exc

    return PrologRecommendationResult(
        proposals=tuple(parsed_proposals),
        nodes_explored=nodes_explored,
        valid_combinations_found=valid_found,
        search_truncated=search_truncated,
        stop_reason=cast(RecommendationStopReason, stop_reason),
        engine_mode=engine_mode,
    )


def _candidate_batch_json(
    candidates: Sequence[tuple[UUID, Sequence[NormalizedComponent]]],
    matrix: Sequence[ChipsetMatrixEntry],
) -> str:
    if len(matrix) > MAX_CHIPSET_MATRIX_ROWS:
        raise PrologPayloadTooLargeError("Chipset matrix exceeds the evaluation limit.")
    entries = []
    for product_id, components in candidates:
        if len(components) > MAX_EVALUATION_COMPONENTS:
            raise PrologPayloadTooLargeError("Candidate exceeds the component limit.")
        payload = serialize_evaluation_payload(components)
        entries.append({"id": str(product_id), "components": payload["components"]})
    return json.dumps(
        {
            "candidates": entries,
            "chipset_matrix": serialize_evaluation_payload((), matrix)["chipset_matrix"],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )


class PrologEngine(ABC):
    """Abstract interface decoupling SmartPC services from the Prolog transport."""

    @property
    @abstractmethod
    def mode(self) -> PrologMode:
        """Return active backend mode ('janus' or 'subprocess')."""

    @abstractmethod
    def verify_engine_ready(self) -> bool:
        """Verify that prolog/main.pl loads and reports smartpc_engine_status(ready)."""

    @abstractmethod
    def verify_smoke_add(self, left: int, right: int) -> int:
        """Execute isolated integer addition predicate smartpc_smoke_add/3."""

    @abstractmethod
    def evaluate_compatibility(
        self,
        components: Sequence[NormalizedComponent],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        *,
        timeout_seconds: float = DEFAULT_EVALUATION_TIMEOUT_SECONDS,
    ) -> CompatibilityEvaluationResult:
        """Evaluate compatibility of normalized components via SWI-Prolog rules."""

    def evaluate_candidates(
        self,
        candidates: Sequence[tuple[UUID, Sequence[NormalizedComponent]]],
        chipset_matrix: Sequence[ChipsetMatrixEntry],
        *,
        timeout_seconds: float,
    ) -> list[VerificationStatus]:
        """Evaluate only rules relevant to each candidate, in bounded batches."""
        deadline = time.monotonic() + _validate_timeout(timeout_seconds)
        statuses: list[VerificationStatus] = []
        for start in range(0, len(candidates), CANDIDATES_PER_BATCH):
            batch = candidates[start : start + CANDIDATES_PER_BATCH]
            payload = _candidate_batch_json(batch, chipset_matrix)
            if len(payload.encode("utf-8")) > MAX_EVALUATION_PAYLOAD_BYTES * CANDIDATES_PER_BATCH:
                raise PrologPayloadTooLargeError("Candidate batch exceeds the payload limit.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise PrologTimeoutError("Candidate evaluation exceeded its deadline.")
            output = self._run_candidate_batch(payload, remaining)
            try:
                values = [VerificationStatus(value) for value in json.loads(output)["statuses"]]
                if len(values) != len(batch) or VerificationStatus.VERIFICADA in values:
                    raise ValueError("Unexpected candidate statuses")
            except (ValueError, TypeError, KeyError) as exc:
                raise PrologEvaluationError("Invalid candidate evaluation response.") from exc
            statuses.extend(values)
        return statuses

    def _run_candidate_batch(self, payload: str, timeout: float) -> str:
        raise PrologEvaluationError("Candidate evaluation is unavailable on this transport.")

    @abstractmethod
    def recommend_configurations(
        self,
        *,
        budget_pen: Decimal,
        profile: RecommendationProfileSpec,
        candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        max_alternatives: int = 3,
        max_nodes: int = DEFAULT_MAX_SEARCH_NODES,
        timeout_seconds: float = DEFAULT_RECOMMENDATION_TIMEOUT_SECONDS,
        soft_time_limit_seconds: float | None = None,
    ) -> PrologRecommendationResult:
        """Execute bounded declarative constraint search in SWI-Prolog."""


class JanusPrologEngine(PrologEngine):
    """In-process SWI-Prolog bridge powered by official janus_swi with bounded lock timeouts."""

    def __init__(self, main_pl: Path, swipl_executable: Path | None = None) -> None:
        _prepare_windows_dll_path(swipl_executable)
        import janus_swi as janus

        self._janus = janus
        self._main_pl = main_pl.resolve()
        self._lock = threading.RLock()
        with self._lock:
            self._janus.consult(self._main_pl.as_posix())

    @property
    def mode(self) -> PrologMode:
        return "janus"

    @contextmanager
    def _acquire_lock_with_deadline(self, deadline: float) -> Generator[float, None, None]:
        """Acquire the Janus RLock within the remaining global budget and yield remaining secs."""
        remaining_before = deadline - time.monotonic()
        if remaining_before <= 0:
            raise PrologTimeoutError("Global timeout expired before acquiring Janus engine lock.")

        acquired = self._lock.acquire(blocking=True, timeout=remaining_before)
        if not acquired:
            raise PrologTimeoutError("Timed out waiting to acquire Janus engine lock.")
        try:
            remaining_after = deadline - time.monotonic()
            if remaining_after <= 0:
                raise PrologTimeoutError(
                    "Global timeout expired while waiting for Janus engine lock."
                )
            yield remaining_after
        finally:
            self._lock.release()

    def verify_engine_ready(self) -> bool:
        deadline = time.monotonic() + DEFAULT_EVALUATION_TIMEOUT_SECONDS
        with self._acquire_lock_with_deadline(deadline):
            result = self._janus.query_once("smartpc_main:smartpc_engine_status(Status)")
        return bool(result and result.get("truth") and result.get("Status") == "ready")

    def verify_smoke_add(self, left: int, right: int) -> int:
        if not isinstance(left, int) or isinstance(left, bool):
            raise TypeError("left must be an integer")
        if not isinstance(right, int) or isinstance(right, bool):
            raise TypeError("right must be an integer")

        deadline = time.monotonic() + DEFAULT_EVALUATION_TIMEOUT_SECONDS
        with self._acquire_lock_with_deadline(deadline):
            result = self._janus.query_once(
                "smartpc_main:smartpc_smoke_add(A, B, Sum)",
                {"A": left, "B": right},
            )
        if not result or not result.get("truth"):
            raise RuntimeError("Prolog predicate smartpc_smoke_add/3 returned false.")
        return int(result["Sum"])

    def evaluate_compatibility(
        self,
        components: Sequence[NormalizedComponent],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        *,
        timeout_seconds: float = DEFAULT_EVALUATION_TIMEOUT_SECONDS,
    ) -> CompatibilityEvaluationResult:
        payload_json, bounded_timeout = _validate_and_encode_payload(
            components, chipset_matrix, timeout_seconds
        )
        deadline = time.monotonic() + bounded_timeout
        try:
            with self._acquire_lock_with_deadline(deadline) as remaining_timeout:
                result = self._janus.query_once(
                    "smartpc_main:evaluate_configuration_json(InputJson, Timeout, OutputJson)",
                    {"InputJson": payload_json, "Timeout": remaining_timeout},
                )
        except PrologTimeoutError:
            raise
        except Exception as exc:  # noqa: BLE001 - wrap janus_swi.PrologError cleanly
            message = str(exc)
            if "time_limit_exceeded" in message:
                raise PrologTimeoutError(
                    f"Prolog compatibility evaluation exceeded {bounded_timeout:.2f}s via janus."
                ) from exc
            raise PrologEvaluationError(f"Janus Prolog evaluation failed: {message}") from exc

        if not result or not result.get("truth") or "OutputJson" not in result:
            raise PrologEvaluationError(
                "Prolog predicate evaluate_configuration_json/3 returned no solution."
            )

        return _parse_evaluation_result(str(result["OutputJson"]), engine_mode="janus")

    def _run_candidate_batch(self, payload: str, timeout: float) -> str:
        try:
            with self._acquire_lock_with_deadline(time.monotonic() + timeout) as remaining:
                result = self._janus.query_once(
                    "smartpc_main:evaluate_candidates_json(Input, Timeout, Output)",
                    {"Input": payload, "Timeout": remaining},
                )
        except PrologTimeoutError:
            raise
        except Exception as exc:  # noqa: BLE001 - Janus transport error
            if "time_limit_exceeded" in str(exc):
                raise PrologTimeoutError("Candidate evaluation exceeded its deadline.") from exc
            raise PrologEvaluationError("Janus candidate evaluation failed.") from exc
        if not result or not result.get("truth") or "Output" not in result:
            raise PrologEvaluationError("Janus candidate evaluation returned no result.")
        return str(result["Output"])

    def recommend_configurations(
        self,
        *,
        budget_pen: Decimal,
        profile: RecommendationProfileSpec,
        candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        max_alternatives: int = 3,
        max_nodes: int = DEFAULT_MAX_SEARCH_NODES,
        timeout_seconds: float = DEFAULT_RECOMMENDATION_TIMEOUT_SECONDS,
        soft_time_limit_seconds: float | None = None,
    ) -> PrologRecommendationResult:
        payload_json, bounded_timeout = _validate_and_encode_recommendation_payload(
            budget_pen=budget_pen,
            profile=profile,
            candidates_by_role=candidates_by_role,
            chipset_matrix=chipset_matrix,
            max_alternatives=max_alternatives,
            max_nodes=max_nodes,
            timeout_seconds=timeout_seconds,
            soft_time_limit_seconds=soft_time_limit_seconds,
        )
        deadline = time.monotonic() + bounded_timeout
        try:
            with self._acquire_lock_with_deadline(deadline) as remaining_timeout:
                result = self._janus.query_once(
                    "smartpc_main:recommend_configurations_json(InputJson, Timeout, OutputJson)",
                    {"InputJson": payload_json, "Timeout": remaining_timeout},
                )
        except PrologTimeoutError:
            raise
        except Exception as exc:  # noqa: BLE001 - wrap janus_swi.PrologError cleanly
            message = str(exc)
            if "time_limit_exceeded" in message:
                raise PrologTimeoutError(
                    f"Prolog recommendation search exceeded {bounded_timeout:.2f}s via janus."
                ) from exc
            raise PrologEvaluationError(f"Janus Prolog recommendation failed: {message}") from exc

        if not result or not result.get("truth") or "OutputJson" not in result:
            raise PrologEvaluationError(
                "Prolog predicate recommend_configurations_json/3 returned no solution."
            )

        return _parse_recommendation_result(str(result["OutputJson"]), engine_mode="janus")


class SubprocessPrologEngine(PrologEngine):
    """Controlled SWI-Prolog subprocess fallback when janus_swi is unavailable."""

    def __init__(self, main_pl: Path, swipl_executable: Path, timeout_seconds: float = 5.0) -> None:
        self._main_pl = main_pl.resolve()
        self._swipl_executable = swipl_executable
        self._timeout_seconds = timeout_seconds

    @property
    def mode(self) -> PrologMode:
        return "subprocess"

    def _run_goal(
        self,
        goal: str,
        *,
        stdin_text: str | None = None,
        timeout_seconds: float | None = None,
    ) -> str:
        effective_timeout = (
            self._timeout_seconds if timeout_seconds is None else float(timeout_seconds)
        )
        try:
            completed = subprocess.run(
                [
                    str(self._swipl_executable),
                    "-q",
                    "-s",
                    self._main_pl.as_posix(),
                    "-g",
                    goal,
                    "-t",
                    "halt",
                ],
                input=stdin_text,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=effective_timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise PrologTimeoutError(
                f"Prolog subprocess operation exceeded {effective_timeout:.2f}s."
            ) from exc

        if completed.returncode != 0:
            stderr_clean = completed.stderr.strip()
            if "time_limit_exceeded" in stderr_clean:
                raise PrologTimeoutError(
                    f"Prolog operation exceeded internal time limit: {stderr_clean}"
                )
            raise PrologEvaluationError(
                f"SWI-Prolog exited with code {completed.returncode}: {stderr_clean}"
            )
        return completed.stdout.strip()

    def verify_engine_ready(self) -> bool:
        output = self._run_goal("smartpc_main:smartpc_engine_status(S), writeln(S)")
        return output == "ready"

    def verify_smoke_add(self, left: int, right: int) -> int:
        if not isinstance(left, int) or isinstance(left, bool):
            raise TypeError("left must be an integer")
        if not isinstance(right, int) or isinstance(right, bool):
            raise TypeError("right must be an integer")

        # Strict integer validation above prevents any query injection.
        output = self._run_goal(f"smartpc_main:smartpc_smoke_add({left}, {right}, S), writeln(S)")
        return int(output)

    def evaluate_compatibility(
        self,
        components: Sequence[NormalizedComponent],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        *,
        timeout_seconds: float = DEFAULT_EVALUATION_TIMEOUT_SECONDS,
    ) -> CompatibilityEvaluationResult:
        payload_json, bounded_timeout = _validate_and_encode_payload(
            components, chipset_matrix, timeout_seconds
        )
        output = self._run_goal(
            "smartpc_main:evaluate_stdin_json",
            stdin_text=payload_json,
            timeout_seconds=bounded_timeout,
        )
        return _parse_evaluation_result(output, engine_mode="subprocess")

    def _run_candidate_batch(self, payload: str, timeout: float) -> str:
        return self._run_goal(
            "smartpc_main:evaluate_candidates_stdin_json",
            stdin_text=payload,
            timeout_seconds=timeout,
        )

    def recommend_configurations(
        self,
        *,
        budget_pen: Decimal,
        profile: RecommendationProfileSpec,
        candidates_by_role: Mapping[ComponentRole, Sequence[PricedCandidateComponent]],
        chipset_matrix: Sequence[ChipsetMatrixEntry] = (),
        max_alternatives: int = 3,
        max_nodes: int = DEFAULT_MAX_SEARCH_NODES,
        timeout_seconds: float = DEFAULT_RECOMMENDATION_TIMEOUT_SECONDS,
        soft_time_limit_seconds: float | None = None,
    ) -> PrologRecommendationResult:
        payload_json, bounded_timeout = _validate_and_encode_recommendation_payload(
            budget_pen=budget_pen,
            profile=profile,
            candidates_by_role=candidates_by_role,
            chipset_matrix=chipset_matrix,
            max_alternatives=max_alternatives,
            max_nodes=max_nodes,
            timeout_seconds=timeout_seconds,
            soft_time_limit_seconds=soft_time_limit_seconds,
        )
        output = self._run_goal(
            "smartpc_main:recommend_stdin_json",
            stdin_text=payload_json,
            timeout_seconds=bounded_timeout,
        )
        return _parse_recommendation_result(output, engine_mode="subprocess")


def create_prolog_engine(settings: Settings | None = None) -> PrologEngine | None:
    """Create the preferred available PrologEngine (Janus first, subprocess fallback)."""
    cfg = settings or get_settings()
    main_pl = cfg.prolog_dir / "main.pl"
    if not main_pl.is_file():
        return None

    swipl_executable = detect_swipl_executable(cfg.swipl_path)

    try:
        return JanusPrologEngine(main_pl=main_pl, swipl_executable=swipl_executable)
    except Exception as exc:  # noqa: BLE001 - optional native bridge may be absent or incompatible
        logger.debug("Janus bridge unavailable (%s); checking subprocess fallback.", exc)

    if swipl_executable is not None:
        return SubprocessPrologEngine(main_pl=main_pl, swipl_executable=swipl_executable)

    return None


def probe_prolog_runtime(settings: Settings | None = None) -> PrologStatus:
    """Safely inspect Prolog and Janus availability without raising on missing tools."""
    cfg = settings or get_settings()
    swipl_executable = detect_swipl_executable(cfg.swipl_path)
    main_pl = cfg.prolog_dir / "main.pl"

    if not main_pl.is_file():
        return PrologStatus(
            available=False,
            mode="unavailable",
            swipl_path=str(swipl_executable) if swipl_executable else None,
            janus_available=False,
            smoke_check_passed=False,
            detail="prolog/main.pl was not found.",
        )

    engine = create_prolog_engine(cfg)
    if engine is None:
        return PrologStatus(
            available=False,
            mode="unavailable",
            swipl_path=None,
            janus_available=False,
            smoke_check_passed=False,
            detail="Neither janus_swi nor swipl executable is available.",
        )

    try:
        ready = engine.verify_engine_ready()
        return PrologStatus(
            available=True,
            mode=engine.mode,
            swipl_path=str(swipl_executable) if swipl_executable else None,
            janus_available=(engine.mode == "janus"),
            smoke_check_passed=ready,
            detail=(
                f"SWI-Prolog operational via {engine.mode}."
                if ready
                else f"SWI-Prolog loaded via {engine.mode} but smoke predicate failed."
            ),
        )
    except Exception as exc:  # noqa: BLE001
        return PrologStatus(
            available=False,
            mode=engine.mode,
            swipl_path=str(swipl_executable) if swipl_executable else None,
            janus_available=(engine.mode == "janus"),
            smoke_check_passed=False,
            detail=f"Prolog probe failed: {exc}",
        )
