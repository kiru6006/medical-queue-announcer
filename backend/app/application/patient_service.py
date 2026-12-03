import csv
import io
import uuid

from fastapi import status
from openpyxl import load_workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth_service import AuthenticatedPrincipal
from app.core.errors import AppError
from app.domain.csv_safety import sanitize_spreadsheet_cell
from app.models.clinical import Patient
from app.repositories.auth_repo import AuthRepository
from app.repositories.queue_repo import QueueRepository
from app.schemas.queue import (
    ImportConfirmRequest,
    ImportConfirmResponse,
    ImportPreviewResponse,
    ImportRowPreview,
    PatientCreateRequest,
    PatientResponse,
    PatientUpdateRequest,
)


def _to_patient_response(
    patient: Patient, *, duplicate_codes: list[str] | None = None
) -> PatientResponse:
    return PatientResponse(
        id=patient.id,
        hospital_id=patient.hospital_id,
        patient_code=patient.patient_code,
        full_name=patient.full_name,
        preferred_display_name=patient.preferred_display_name,
        preferred_pronunciation=patient.preferred_pronunciation,
        age=patient.age,
        gender=patient.gender,
        mobile_number=patient.mobile_number,
        preferred_language=patient.preferred_language,
        name_announcement_opt_in=patient.name_announcement_opt_in,
        patient_id_display_consent=patient.patient_id_display_consent,
        privacy_preference=patient.privacy_preference,
        potential_duplicates=duplicate_codes or [],
    )


class PatientService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = QueueRepository(session)
        self._audit = AuthRepository(session)

    async def list_patients(
        self, *, hospital_id: uuid.UUID, query: str | None = None
    ) -> list[PatientResponse]:
        patients = await self._repo.list_patients(hospital_id=hospital_id, query=query)
        return [_to_patient_response(p) for p in patients]

    async def register_patient(
        self,
        *,
        principal: AuthenticatedPrincipal,
        payload: PatientCreateRequest,
    ) -> PatientResponse:
        hospital_id = principal.hospital_id
        if payload.patient_code:
            existing = await self._repo.find_patient_by_code(hospital_id, payload.patient_code)
            if existing is not None:
                raise AppError(
                    status_code=status.HTTP_409_CONFLICT,
                    code="DUPLICATE_PATIENT_CODE",
                    message=f"Patient code {payload.patient_code} already exists",
                )
            patient_code = payload.patient_code.strip()
        else:
            count = await self._repo.count_patients(hospital_id)
            patient_code = f"PT{10001 + count}-{uuid.uuid4().hex[:4].upper()}"

        duplicates = await self._repo.find_duplicate_patients(
            hospital_id=hospital_id,
            full_name=payload.full_name,
            mobile_number=payload.mobile_number,
        )
        dup_codes = [d.patient_code for d in duplicates]

        patient = Patient(
            hospital_id=hospital_id,
            patient_code=patient_code,
            full_name=payload.full_name.strip(),
            preferred_display_name=payload.preferred_display_name,
            preferred_pronunciation=payload.preferred_pronunciation,
            age=payload.age,
            gender=payload.gender,
            mobile_number=payload.mobile_number,
            preferred_language=payload.preferred_language,
            name_announcement_opt_in=payload.name_announcement_opt_in,
            patient_id_display_consent=payload.patient_id_display_consent,
            privacy_preference=payload.privacy_preference.value,
        )
        self._session.add(patient)
        await self._session.flush()

        await self._repo.enqueue_outbox_event(
            hospital_id=hospital_id,
            event_type="patient.registered",
            scope_type="hospital",
            scope_id=str(hospital_id),
            payload={"patient_id": str(patient.id), "patient_code": patient.patient_code},
        )
        await self._audit.add_audit_event(
            hospital_id=hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="patient.registered",
            entity_type="patient",
            entity_id=str(patient.id),
        )
        await self._session.commit()
        return _to_patient_response(patient, duplicate_codes=dup_codes)

    async def update_patient(
        self,
        *,
        principal: AuthenticatedPrincipal,
        patient_id: uuid.UUID,
        payload: PatientUpdateRequest,
    ) -> PatientResponse:
        patient = await self._repo.get_patient(principal.hospital_id, patient_id)
        if patient is None:
            raise AppError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="PATIENT_NOT_FOUND",
                message="Patient not found",
            )
        update_data = payload.model_dump(exclude_unset=True)
        for field_name, value in update_data.items():
            if field_name == "privacy_preference" and value is not None:
                setattr(patient, field_name, value.value)
            else:
                setattr(patient, field_name, value)
        await self._audit.add_audit_event(
            hospital_id=principal.hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="patient.updated",
            entity_type="patient",
            entity_id=str(patient.id),
        )
        await self._session.commit()
        return _to_patient_response(patient)

    def _parse_tabular_bytes(
        self, *, filename: str, content: bytes
    ) -> list[dict[str, str]]:
        lower = filename.lower()
        if lower.endswith(".csv"):
            text = content.decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            return [
                {
                    (k or "").strip().lower(): (v or "").strip()
                    for k, v in row.items()
                }
                for row in reader
            ]
        if lower.endswith(".xlsx"):
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            ws = wb.active
            if ws is None:
                return []
            rows_iter = ws.iter_rows(values_only=True)
            headers_raw = next(rows_iter, None)
            if not headers_raw:
                return []
            headers = [str(h or "").strip().lower() for h in headers_raw]
            parsed: list[dict[str, str]] = []
            for row_vals in rows_iter:
                item = {
                    headers[i]: ("" if v is None else str(v).strip())
                    for i, v in enumerate(row_vals)
                    if i < len(headers)
                }
                if any(item.values()):
                    parsed.append(item)
            wb.close()
            return parsed
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="UNSUPPORTED_FILE_FORMAT",
            message="Only .csv and .xlsx files are supported",
        )

    async def preview_import(
        self,
        *,
        hospital_id: uuid.UUID,
        filename: str,
        content: bytes,
    ) -> ImportPreviewResponse:
        raw_rows = self._parse_tabular_bytes(filename=filename, content=content)
        previews: list[ImportRowPreview] = []
        valid_count = 0
        invalid_count = 0
        duplicate_count = 0
        seen_codes: set[str] = set()

        for idx, row in enumerate(raw_rows, start=2):
            errors: list[str] = []
            full_name = row.get("full_name", "")
            patient_code = row.get("patient_code") or None
            mobile = row.get("mobile_number") or None
            gender = row.get("gender") or None
            lang = row.get("preferred_language") or "en-IN"
            age_raw = row.get("age", "")
            age_val: int | None = None

            if len(full_name) < 2:
                errors.append("full_name is required (min 2 chars)")
            if age_raw:
                try:
                    age_val = int(age_raw)
                    if age_val < 0 or age_val > 130:
                        errors.append("age must be between 0 and 130")
                except ValueError:
                    errors.append("age must be an integer")

            is_dup = False
            if patient_code:
                if patient_code in seen_codes:
                    is_dup = True
                    errors.append("duplicate patient_code within uploaded file")
                elif await self._repo.find_patient_by_code(hospital_id, patient_code):
                    is_dup = True
                    errors.append("patient_code already exists (will not overwrite)")
                seen_codes.add(patient_code)

            if not errors and full_name:
                dups = await self._repo.find_duplicate_patients(
                    hospital_id=hospital_id, full_name=full_name, mobile_number=mobile
                )
                if dups:
                    is_dup = True
                    errors.append(
                        f"matches existing patient(s): {', '.join(d.patient_code for d in dups)}"
                    )

            if is_dup:
                row_status = "DUPLICATE"
                duplicate_count += 1
            elif errors:
                row_status = "INVALID"
                invalid_count += 1
            else:
                row_status = "VALID"
                valid_count += 1

            previews.append(
                ImportRowPreview(
                    row_number=idx,
                    patient_code=patient_code,
                    full_name=full_name,
                    age=age_val,
                    gender=gender,
                    mobile_number=mobile,
                    preferred_language=lang,
                    status=row_status,
                    errors=errors,
                )
            )

        return ImportPreviewResponse(
            total_rows=len(previews),
            valid_count=valid_count,
            invalid_count=invalid_count,
            duplicate_count=duplicate_count,
            rows=previews,
        )

    async def confirm_import(
        self,
        *,
        principal: AuthenticatedPrincipal,
        payload: ImportConfirmRequest,
    ) -> ImportConfirmResponse:
        hospital_id = principal.hospital_id
        inserted_codes: list[str] = []
        skipped_rows: list[dict[str, str]] = []
        base_count = await self._repo.count_patients(hospital_id)

        for idx, row in enumerate(payload.rows, start=1):
            if row.patient_code:
                existing = await self._repo.find_patient_by_code(hospital_id, row.patient_code)
                if existing is not None:
                    skipped_rows.append(
                        {
                            "patient_code": row.patient_code,
                            "reason": "duplicate patient_code (no silent overwrite)",
                        }
                    )
                    continue
                code = row.patient_code.strip()
            else:
                code = f"PT{10001 + base_count + idx}-{uuid.uuid4().hex[:4].upper()}"

            patient = Patient(
                hospital_id=hospital_id,
                patient_code=code,
                full_name=row.full_name.strip(),
                age=row.age,
                gender=row.gender,
                mobile_number=row.mobile_number,
                preferred_language=row.preferred_language,
                name_announcement_opt_in=False,
            )
            self._session.add(patient)
            inserted_codes.append(code)

        await self._session.flush()
        await self._audit.add_audit_event(
            hospital_id=hospital_id,
            actor_user_id=principal.user_id,
            actor_role=next(iter(sorted(r.value for r in principal.roles)), None),
            action="patients.import.confirmed",
            entity_type="patient_import",
            entity_id=None,
            metadata={
                "inserted_count": len(inserted_codes),
                "skipped_duplicate_count": len(skipped_rows),
            },
        )
        await self._session.commit()
        return ImportConfirmResponse(
            inserted_count=len(inserted_codes),
            skipped_duplicate_count=len(skipped_rows),
            inserted_patient_codes=inserted_codes,
            skipped_rows=skipped_rows,
        )

    async def export_patients_csv(self, *, hospital_id: uuid.UUID) -> str:
        patients = await self._repo.list_patients(hospital_id=hospital_id, limit=5000)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "patient_code",
                "full_name",
                "age",
                "gender",
                "preferred_language",
                "privacy_preference",
            ]
        )
        for p in patients:
            writer.writerow(
                [
                    sanitize_spreadsheet_cell(p.patient_code),
                    sanitize_spreadsheet_cell(p.full_name),
                    sanitize_spreadsheet_cell(p.age),
                    sanitize_spreadsheet_cell(p.gender),
                    sanitize_spreadsheet_cell(p.preferred_language),
                    sanitize_spreadsheet_cell(p.privacy_preference),
                ]
            )
        return buf.getvalue()
