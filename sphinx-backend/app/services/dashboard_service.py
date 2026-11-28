from typing import Dict, Any, Optional
from app.extensions import db
from app.repositories.patient_repository import PatientRepository
from app.repositories.user_repository import UserRepository
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.audit_repository import AuditRepository
from app.services.appointment_service import AppointmentService
from app.models.role import Role


class DashboardService:
    @staticmethod
    def get_dashboard_stats(user_id: Optional[int] = None, role_name: Optional[str] = None) -> Dict[str, Any]:
        """Gathers aggregated metric counts scoped to caller role."""
        if role_name == Role.DOCTOR and user_id:
            authorized_patient_ids = PatientRepository.get_authorized_patient_ids_for_doctor(user_id)
            today_appointments = AppointmentRepository.count_today_appointments_for_doctor(user_id)
            today_searches = AuditRepository.count_today_searches_for_user(user_id)
            upcoming_appointments = AppointmentService.get_doctor_appointments(user_id)

            return {
                'role': Role.DOCTOR,
                'statistics': {
                    'patient_count': len(authorized_patient_ids),
                    'today_appointments': today_appointments,
                    'today_searches': today_searches
                },
                'upcoming_appointments': upcoming_appointments[:5]
            }

        if role_name == Role.NURSE:
            nurse_appointments = AppointmentService.get_nurse_appointments(user_id) if user_id else []
            today_appointments = AppointmentRepository.count_today_appointments_for_nurse(user_id) if user_id else 0
            today_searches = AuditRepository.count_today_searches_for_user(user_id) if user_id else 0
            upcoming_count = len([a for a in nurse_appointments if a.get('status') == 'SCHEDULED'])
            unique_patients = len(set(a.get('patient_public_id') for a in nurse_appointments if a.get('patient_public_id')))

            return {
                'role': Role.NURSE,
                'statistics': {
                    'patient_count': unique_patients,
                    'today_appointments': today_appointments,
                    'upcoming_appointments_count': upcoming_count,
                    'today_searches': today_searches
                },
                'upcoming_appointments': nurse_appointments[:5]
            }

        if role_name == Role.RECEPTIONIST:
            total_patients = PatientRepository.count()
            today_appointments_count = AppointmentRepository.count_today_appointments()
            upcoming_appointments_count = AppointmentRepository.count_upcoming_appointments()
            today_appointments = AppointmentRepository.get_today_appointments()
            formatted_today = [AppointmentService.format_appointment(a) for a in today_appointments]
            upcoming_appointments = AppointmentRepository.get_upcoming_appointments(5)
            formatted_upcoming = [AppointmentService.format_appointment(a) for a in upcoming_appointments]

            from app.models.billing import BillingRecord
            from app.services.billing_service import BillingService
            all_claims = BillingRecord.query.all()
            total_claims = len(all_claims)
            total_bill_amount = 0.0
            approved_amount = 0.0
            patient_payable = 0.0
            for c in all_claims:
                amts = BillingService.get_decrypted_amounts(c)
                total_bill_amount += amts['total_bill']
                approved_amount += amts['approved_amount']
                patient_payable += amts['patient_payable']
            recent_claims = BillingRecord.query.order_by(BillingRecord.created_at.desc()).limit(10).all()
            formatted_recent_claims = [
                BillingService.format_billing_record(c, c.patient.public_id if c.patient else '')
                for c in recent_claims
            ]

            return {
                'role': Role.RECEPTIONIST,
                'statistics': {
                    'patient_count': total_patients,
                    'today_appointments': today_appointments_count,
                    'upcoming_appointments_count': upcoming_appointments_count,
                    'total_claims': total_claims,
                    'total_bill_amount': float(total_bill_amount),
                    'approved_amount': float(approved_amount),
                    'patient_payable': float(patient_payable),
                },
                'today_appointments': formatted_today,
                'upcoming_appointments': formatted_upcoming,
                'recent_claims': formatted_recent_claims,
            }

        # Default / Admin Hospital-wide Stats
        total_patients = PatientRepository.count()
        total_doctors = UserRepository.count_doctors()
        today_appointments = AppointmentRepository.count_today_appointments()
        upcoming_appointments = AppointmentRepository.count_upcoming_appointments()
        today_searches = AuditRepository.count_today_searches()
        audit_summary = AuditRepository.get_audit_summary()

        return {
            'role': role_name or Role.ADMIN,
            'statistics': {
                'patient_count': total_patients,
                'doctor_count': total_doctors,
                'today_appointments': today_appointments,
                'upcoming_appointments': upcoming_appointments,
                'today_searches': today_searches
            },
            'audit_summary': audit_summary
        }
