from typing import Optional, List
from app.extensions import db
from app.models.billing import BillingRecord, PatientInsurancePolicy, InsurancePreAuthorization


class BillingRepository:
    @staticmethod
    def create(billing_record: BillingRecord) -> BillingRecord:
        db.session.add(billing_record)
        db.session.commit()
        return billing_record

    @staticmethod
    def update(billing_record: BillingRecord) -> BillingRecord:
        db.session.commit()
        return billing_record

    @staticmethod
    def get_by_public_id(public_id: str) -> Optional[BillingRecord]:
        return BillingRecord.query.filter_by(public_id=public_id).first()

    @staticmethod
    def get_by_idempotency_key(idempotency_key: str) -> Optional[BillingRecord]:
        if not idempotency_key:
            return None
        return BillingRecord.query.filter_by(idempotency_key=idempotency_key).first()

    @staticmethod
    def get_by_patient_id(patient_id: int) -> List[BillingRecord]:
        return BillingRecord.query.filter_by(patient_id=patient_id).order_by(BillingRecord.created_at.desc()).all()

    @staticmethod
    def get_policy_by_patient_id(patient_id: int) -> Optional[PatientInsurancePolicy]:
        return PatientInsurancePolicy.query.filter_by(patient_id=patient_id).order_by(PatientInsurancePolicy.updated_at.desc()).first()

    @staticmethod
    def get_policy_by_public_id(public_id: str) -> Optional[PatientInsurancePolicy]:
        return PatientInsurancePolicy.query.filter_by(public_id=public_id).first()

    @staticmethod
    def save_policy(policy: PatientInsurancePolicy) -> PatientInsurancePolicy:
        if policy.id is None:
            db.session.add(policy)
        db.session.commit()
        return policy

    @staticmethod
    def create_pre_auth(pre_auth: InsurancePreAuthorization) -> InsurancePreAuthorization:
        db.session.add(pre_auth)
        db.session.commit()
        return pre_auth

    @staticmethod
    def get_pre_auth_by_public_id(public_id: str) -> Optional[InsurancePreAuthorization]:
        return InsurancePreAuthorization.query.filter_by(public_id=public_id).first()

    @staticmethod
    def get_pre_auths_by_patient_id(patient_id: int) -> List[InsurancePreAuthorization]:
        return InsurancePreAuthorization.query.filter_by(patient_id=patient_id).order_by(InsurancePreAuthorization.created_at.desc()).all()

    @staticmethod
    def update_pre_auth(pre_auth: InsurancePreAuthorization) -> InsurancePreAuthorization:
        db.session.commit()
        return pre_auth
