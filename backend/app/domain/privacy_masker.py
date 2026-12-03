"""Backend-only privacy masking for TV displays and voice announcements.

Hard rules:
- Masking is ALWAYS applied on the backend before payloads leave the server.
- Default display privacy is TOKEN_ONLY.
- Patient-level opt-out / preference overrides clinic setting.
- Patient-ID display is off by default; requires BOTH hospital policy AND patient consent.
"""

from dataclasses import dataclass

from app.domain.enums import PrivacyMode


@dataclass(frozen=True)
class MaskedPatientView:
    token_number: str
    display_name: str | None
    patient_code: str | None
    effective_mode: PrivacyMode


def mask_full_name(full_name: str) -> str:
    parts = [p for p in full_name.strip().split() if p]
    masked: list[str] = []
    for part in parts:
        if len(part) <= 2:
            masked.append(part[0] + "*")
        else:
            masked.append(f"{part[0]}{'*' * (len(part) - 2)}{part[-1]}")
    return " ".join(masked)


def resolve_effective_privacy_mode(
    *,
    clinic_mode: PrivacyMode,
    display_mode: PrivacyMode,
    patient_mode: PrivacyMode,
    patient_name_opt_in: bool,
) -> PrivacyMode:
    if not patient_name_opt_in:
        return PrivacyMode.TOKEN_ONLY
    if patient_mode == PrivacyMode.TOKEN_ONLY:
        return PrivacyMode.TOKEN_ONLY
    if display_mode == PrivacyMode.TOKEN_ONLY or clinic_mode == PrivacyMode.TOKEN_ONLY:
        return PrivacyMode.TOKEN_ONLY
    # Restrictive precedence: MASKED_NAME < PREFERRED_NAME < FULL_NAME
    order = [
        PrivacyMode.TOKEN_ONLY,
        PrivacyMode.MASKED_NAME,
        PrivacyMode.PREFERRED_NAME,
        PrivacyMode.FULL_NAME,
    ]
    candidates = [
        m if m in order else PrivacyMode.TOKEN_ONLY
        for m in (clinic_mode, display_mode, patient_mode)
    ]
    return min(candidates, key=order.index)


def build_masked_patient_view(
    *,
    token_number: str,
    full_name: str,
    preferred_display_name: str | None,
    patient_code: str,
    clinic_mode: PrivacyMode,
    display_mode: PrivacyMode,
    patient_mode: PrivacyMode,
    patient_name_opt_in: bool,
    hospital_allow_patient_id: bool,
    patient_id_consent: bool,
) -> MaskedPatientView:
    effective = resolve_effective_privacy_mode(
        clinic_mode=clinic_mode,
        display_mode=display_mode,
        patient_mode=patient_mode,
        patient_name_opt_in=patient_name_opt_in,
    )

    display_name: str | None
    if effective == PrivacyMode.TOKEN_ONLY:
        display_name = None
    elif effective == PrivacyMode.MASKED_NAME:
        display_name = mask_full_name(full_name)
    elif effective == PrivacyMode.PREFERRED_NAME:
        display_name = preferred_display_name or mask_full_name(full_name)
    else:
        display_name = full_name

    exposed_code = (
        patient_code if (hospital_allow_patient_id and patient_id_consent) else None
    )

    return MaskedPatientView(
        token_number=token_number,
        display_name=display_name,
        patient_code=exposed_code,
        effective_mode=effective,
    )
