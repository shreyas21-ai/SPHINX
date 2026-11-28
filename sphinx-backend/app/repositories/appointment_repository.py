from typing import Optional, List
from datetime import datetime, date, timezone
from app.extensions import db
from app.models.appointment import Appointment
from app.utils.timezone import get_ist_day_bounds_utc, utcnow_naive


class AppointmentRepository:
    @staticmethod
    def get_by_id(appointment_id: int) -> Optional[Appointment]:
        return db.session.get(Appointment, appointment_id)

    @staticmethod
    def get_by_public_id(public_id: str) -> Optional[Appointment]:
        return Appointment.query.filter_by(public_id=public_id).first()

    @staticmethod
    def get_by_patient_id(patient_id: int) -> List[Appointment]:
        return Appointment.query.filter_by(patient_id=patient_id).order_by(Appointment.appointment_date.desc()).all()

    @staticmethod
    def get_by_doctor_id(doctor_id: int) -> List[Appointment]:
        return Appointment.query.filter_by(doctor_id=doctor_id).order_by(Appointment.appointment_date.desc()).all()

    @staticmethod
    def get_by_nurse_id(nurse_id: int) -> List[Appointment]:
        return Appointment.query.filter_by(nurse_id=nurse_id).order_by(Appointment.appointment_date.desc()).all()

    @staticmethod
    def create(appointment: Appointment) -> Appointment:
        db.session.add(appointment)
        db.session.commit()
        return appointment

    @staticmethod
    def update(appointment: Appointment) -> Appointment:
        db.session.commit()
        return appointment

    @staticmethod
    def delete(appointment: Appointment) -> None:
        db.session.delete(appointment)
        db.session.commit()

    @staticmethod
    def count_today_appointments() -> int:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return Appointment.query.filter(Appointment.appointment_date >= start_utc, Appointment.appointment_date <= end_utc).count()

    @staticmethod
    def count_today_appointments_for_doctor(doctor_id: int) -> int:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return Appointment.query.filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date >= start_utc,
            Appointment.appointment_date <= end_utc
        ).count()

    @staticmethod
    def count_today_appointments_for_nurse(nurse_id: int) -> int:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return Appointment.query.filter(
            Appointment.nurse_id == nurse_id,
            Appointment.appointment_date >= start_utc,
            Appointment.appointment_date <= end_utc
        ).count()

    @staticmethod
    def count_upcoming_appointments() -> int:
        start_utc, _ = get_ist_day_bounds_utc()
        return Appointment.query.filter(
            Appointment.appointment_date >= start_utc,
            Appointment.status == Appointment.STATUS_SCHEDULED
        ).count()

    @staticmethod
    def get_today_appointments() -> List[Appointment]:
        start_utc, end_utc = get_ist_day_bounds_utc()
        return Appointment.query.filter(
            Appointment.appointment_date >= start_utc,
            Appointment.appointment_date <= end_utc
        ).order_by(Appointment.appointment_date.asc()).all()

    @staticmethod
    def get_upcoming_appointments(limit: int = 5) -> List[Appointment]:
        start_utc, _ = get_ist_day_bounds_utc()
        return Appointment.query.filter(
            Appointment.appointment_date >= start_utc,
            Appointment.status == Appointment.STATUS_SCHEDULED
        ).order_by(Appointment.appointment_date.asc()).limit(limit).all()

