from typing import Dict, Any
from app.models.role import Role


class PrivacyMasker:
    """
    Role-Based Privacy Exposure Engine.
    Filters and redacts sensitive patient health information (PHI) fields
    according to strict role-based access rules.
    """

    REDACTED_TEXT = "[REDACTED_PRIVACY_POLICY]"
    REDACTED_EMERGENCY_SCOPE = "[REDACTED_EMERGENCY_SCOPE]"

    @classmethod
    def mask_patient_data(cls, patient_dict: Dict[str, Any], role_name: str, emergency_mode: bool = False) -> Dict[str, Any]:
        """Masks patient entity attributes based on caller role and emergency scope."""
        if not patient_dict:
            return {}

        masked = dict(patient_dict)

        if emergency_mode:
            # Emergency Break-Glass grants access ONLY to necessary emergency clinical demographics.
            # Unrelated billing, insurance, and administrative address info remain redacted.
            masked['insurance_provider'] = cls.REDACTED_EMERGENCY_SCOPE
            masked['policy_number'] = cls.REDACTED_EMERGENCY_SCOPE
            masked['address'] = cls.REDACTED_EMERGENCY_SCOPE
            return masked

        if role_name in (Role.ADMIN, Role.DOCTOR, Role.NURSE, Role.RECEPTIONIST):
            # These roles are allowed full demographic access
            return masked

        return masked

    @classmethod
    def mask_medical_record(cls, record_dict: Dict[str, Any], role_name: str, emergency_mode: bool = False) -> Dict[str, Any]:
        """
        Masks medical record clinical fields based on role (or emergency clinical scope):
        - Emergency Mode (DOCTOR, NURSE): Necessary emergency clinical info (disease, diagnosis,
          allergies, vitals, prescription, treatment_plan, medical_history, lab_reports);
          billing/insurance_details remain redacted.
        - DOCTOR: Full Record
        - NURSE: Vitals, Prescription/Medicines, Allergies, Treatment Plan
        - RECEPTIONIST: Redacts ALL clinical records
        - ADMIN: Redacts ALL clinical records
        """
        if not record_dict:
            return {}

        masked = dict(record_dict)

        if emergency_mode and role_name in (Role.DOCTOR, Role.NURSE):
            masked['insurance_details'] = cls.REDACTED_EMERGENCY_SCOPE
            return masked

        if role_name in (Role.DOCTOR, Role.PATIENT):
            # Doctor gets full authorized clinical exposure; Patient sees their own clinical care information
            return masked

        if role_name == Role.NURSE:
            # Nurse gets vitals, prescription/medicines, allergies, treatment_plan/care info
            # Nurse must NOT automatically see doctor notes, diagnosis, history, lab reports, insurance details
            masked['disease'] = cls.REDACTED_TEXT
            masked['diagnosis'] = cls.REDACTED_TEXT
            masked['medical_history'] = cls.REDACTED_TEXT
            masked['doctor_notes'] = cls.REDACTED_TEXT
            masked['lab_reports'] = cls.REDACTED_TEXT
            masked['insurance_details'] = cls.REDACTED_TEXT
            return masked

        if role_name in (Role.RECEPTIONIST, Role.ADMIN):
            # Receptionist & Admin get zero clinical details
            masked['disease'] = cls.REDACTED_TEXT
            masked['diagnosis'] = cls.REDACTED_TEXT
            masked['medical_history'] = cls.REDACTED_TEXT
            masked['prescription'] = cls.REDACTED_TEXT
            masked['lab_reports'] = cls.REDACTED_TEXT
            masked['doctor_notes'] = cls.REDACTED_TEXT
            masked['insurance_details'] = cls.REDACTED_TEXT
            masked['treatment_plan'] = cls.REDACTED_TEXT
            masked['allergies'] = cls.REDACTED_TEXT
            masked['vitals'] = cls.REDACTED_TEXT

        return masked
