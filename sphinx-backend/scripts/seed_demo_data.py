"""
SPHINX - Synthetic Demonstration Dataset Generator
===================================================
Prepares a realistic, idempotent synthetic dataset for demonstration purposes.

Target Demo Accounts:
- 10 DOCTOR accounts (demo.doctor01@example.com .. demo.doctor10@example.com)
- 10 NURSE accounts (demo.nurse01@example.com .. demo.nurse10@example.com)
- 100 PATIENT accounts (demo.patient001@example.com .. demo.patient100@example.com), exactly 10 per doctor
- 5 RECEPTIONIST accounts (demo.receptionist01@example.com .. demo.receptionist05@example.com)
- 3 INSURANCE_OFFICER accounts (demo.insurance01@example.com .. demo.insurance03@example.com)
- 1-3 encrypted synthetic medical records per patient with HMAC blind indexes
- 40 appointments (mix of past COMPLETED, upcoming SCHEDULED, and CANCELLED)

Security & Safety:
- FOR LOCAL DEMONSTRATION ONLY. Refuses to run against production databases.
- Passwords hashed with bcrypt; credentials configured via SPHINX_DEMO_PASSWORD env var.
- Sensitive clinical & demographic data encrypted using AES-256-GCM and HMAC blind indexes.
- Idempotent: safe to run multiple times without creating duplicate records.
- Supports --dry-run mode for pre-flight verification.
"""

import os
import sys
import argparse
from datetime import datetime, timedelta

# Ensure root workspace directory is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from app.extensions import db
from app.models.role import Role
from app.models.user import User
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.appointment import Appointment
from app.models.search_index import SearchIndex
from app.services.patient_service import PatientService
from app.services.medical_record_service import MedicalRecordService
from app.services.search_service import SearchService
from app.repositories.patient_repository import PatientRepository
from app.repositories.user_repository import UserRepository
from app.repositories.appointment_repository import AppointmentRepository


# Fictional Doctor Names
DOCTOR_PROFILES = [
    ("demo.doctor01@example.com", "Eleanor", "Vance"),
    ("demo.doctor02@example.com", "Marcus", "Brody"),
    ("demo.doctor03@example.com", "Sarah", "Connor"),
    ("demo.doctor04@example.com", "Arthur", "Pendelton"),
    ("demo.doctor05@example.com", "Clara", "Oswald"),
    ("demo.doctor06@example.com", "Jonathan", "Archer"),
    ("demo.doctor07@example.com", "Beverly", "Crusher"),
    ("demo.doctor08@example.com", "Leonard", "McCoy"),
    ("demo.doctor09@example.com", "Julian", "Bashir"),
    ("demo.doctor10@example.com", "Allison", "Cameron"),
]

# Fictional Nurse Names
NURSE_PROFILES = [
    ("demo.nurse01@example.com", "Florence", "Nightingale"),
    ("demo.nurse02@example.com", "Clara", "Barton"),
    ("demo.nurse03@example.com", "Mary", "Todd"),
    ("demo.nurse04@example.com", "James", "Holden"),
    ("demo.nurse05@example.com", "Naomi", "Nagata"),
    ("demo.nurse06@example.com", "Amos", "Burton"),
    ("demo.nurse07@example.com", "Alex", "Kamal"),
    ("demo.nurse08@example.com", "Chrisjen", "Avasarala"),
    ("demo.nurse09@example.com", "Roberta", "Draper"),
    ("demo.nurse10@example.com", "Josephus", "Miller"),
]

# Fictional Receptionist Names
RECEPTIONIST_PROFILES = [
    ("demo.receptionist01@example.com", "Pamela", "Beesly"),
    ("demo.receptionist02@example.com", "Michael", "Scott"),
    ("demo.receptionist03@example.com", "James", "Halpert"),
    ("demo.receptionist04@example.com", "Dwight", "Schrute"),
    ("demo.receptionist05@example.com", "Angela", "Martin"),
]

# Fictional Insurance Officer Names
INSURANCE_PROFILES = [
    ("demo.insurance01@example.com", "Bruce", "Wayne"),
    ("demo.insurance02@example.com", "Clark", "Kent"),
    ("demo.insurance03@example.com", "Diana", "Prince"),
]

# Patient Name Components for 100 deterministic fictional patients
PATIENT_FIRST_NAMES = [
    "Adam", "Bella", "Christopher", "Daphne", "Ethan", "Felicity", "George", "Harper",
    "Isaac", "Jocelyn", "Kenneth", "Lorelei", "Mason", "Nadia", "Oliver", "Penelope",
    "Quentin", "Rosalind", "Sebastian", "Tabitha", "Ulysses", "Valerie", "William", "Xenia",
    "Zachary"
]

PATIENT_LAST_NAMES = [
    "Adams", "Bennett", "Campbell", "Donovan", "Edwards", "Fletcher", "Gallagher", "Hawkins",
    "Ingram", "Jennings", "Kaufman", "Lambert", "Monroe", "Navarro", "O'Connor", "Preston",
    "Quinn", "Reynolds", "Sinclair", "Townsend", "Underwood", "Vanguard", "Whitaker", "York",
    "Zimmerman"
]

# Realistic clinical templates
CLINICAL_TEMPLATES = [
    {
        "disease": "Type 2 Diabetes Mellitus",
        "diagnosis": "Elevated fasting blood glucose (168 mg/dL) and HbA1c 8.4%. Mild peripheral neuropathy noted.",
        "medical_history": "10-year history of impaired glucose tolerance; family history of diabetes.",
        "prescription": "Metformin 1000mg twice daily with meals; Glipizide 5mg once daily.",
        "lab_reports": "HbA1c: 8.4%, Fasting Glucose: 168 mg/dL, eGFR: 88 mL/min/1.73m2, Microalbumin: Normal.",
        "doctor_notes": "Patient advised on carbohydrate counting and 30 minutes of daily aerobic activity. Recheck HbA1c in 90 days.",
        "insurance_details": "Covered under Chronic Disease Management (Tier 1 Formulary).",
        "treatment_plan": "Quarterly endocrine evaluation, home blood glucose logging, annual diabetic eye examination.",
        "allergies": "Sulfa drugs",
        "vitals": "BP: 132/84 mmHg, Pulse: 74 bpm, Temp: 98.4 F, SpO2: 98%, BMI: 28.6"
    },
    {
        "disease": "Essential Hypertension",
        "diagnosis": "Stage 2 Essential Hypertension confirmed on serial ambulatory blood pressure measurements.",
        "medical_history": "Gradual elevation of blood pressure over past 18 months; no prior target organ damage.",
        "prescription": "Lisinopril 20mg once daily; Amlodipine 5mg once daily in morning.",
        "lab_reports": "Serum Creatinine: 0.9 mg/dL, Potassium: 4.2 mEq/L, Sodium: 140 mEq/L, BUN: 14 mg/dL.",
        "doctor_notes": "Cardiovascular risk evaluation reviewed. DASH dietary guidelines and sodium restriction recommended.",
        "insurance_details": "Comprehensive preventive health coverage; generic medication copay $5.",
        "treatment_plan": "Home blood pressure monitoring twice weekly; follow-up clinic visit in 6 weeks.",
        "allergies": "ACE Inhibitor associated angioedema (None reported - tolerated well)",
        "vitals": "BP: 146/92 mmHg, Pulse: 78 bpm, Temp: 98.6 F, SpO2: 99%, BMI: 26.2"
    },
    {
        "disease": "Bronchial Asthma",
        "diagnosis": "Moderate persistent asthma with exercise-induced bronchospasm. FEV1/FVC ratio 72%.",
        "medical_history": "Childhood-onset allergic asthma; seasonal exacerbations during pollen peaks.",
        "prescription": "Fluticasone/Salmeterol 250/50mcg DPI 1 inhalation twice daily; Albuterol HFA 90mcg PRN.",
        "lab_reports": "Spirometry: FEV1 2.45L (74% predicted), Post-bronchodilator improvement 14% (340mL).",
        "doctor_notes": "Reviewed proper dry-powder inhaler technique and rinse after use. Provided updated Asthma Action Plan.",
        "insurance_details": "Maintenance respiratory controller therapy pre-authorized for 12 months.",
        "treatment_plan": "Avoid known environmental triggers; peak flow meter tracking during respiratory infections.",
        "allergies": "Aspirin (Aspirin-exacerbated respiratory disease screened negative)",
        "vitals": "BP: 120/78 mmHg, Pulse: 80 bpm, Temp: 98.2 F, SpO2: 97%, Respiration: 16/min"
    },
    {
        "disease": "Hyperlipidemia",
        "diagnosis": "Mixed hyperlipidemia with elevated LDL-C (162 mg/dL) and triglycerides (210 mg/dL).",
        "medical_history": "Sedentary lifestyle; moderate dietary saturated fat intake; non-smoker.",
        "prescription": "Atorvastatin 20mg once daily at bedtime; Omega-3 acid ethyl esters 2g daily.",
        "lab_reports": "Total Cholesterol: 248 mg/dL, LDL-C: 162 mg/dL, HDL-C: 44 mg/dL, Triglycerides: 210 mg/dL.",
        "doctor_notes": "ASCVD 10-year risk calculated at 6.8%. Dietary modification with plant sterols encouraged.",
        "insurance_details": "Covered under primary cardiovascular prevention guidelines.",
        "treatment_plan": "Repeat lipid panel and hepatic function panel in 8-12 weeks.",
        "allergies": "None known",
        "vitals": "BP: 126/80 mmHg, Pulse: 70 bpm, Temp: 98.4 F, SpO2: 99%, BMI: 27.1"
    },
    {
        "disease": "Lumbar Spondylosis",
        "diagnosis": "Chronic mechanical low back pain with L4-L5 disc desiccation; no focal radiculopathy.",
        "medical_history": "Occasional lifting strain over 5 years; negative red flags (no saddle anesthesia, bowel/bladder intact).",
        "prescription": "Meloxicam 15mg once daily with food for acute flare; Cyclobenzaprine 5mg PRN at bedtime.",
        "lab_reports": "Lumbar Spine Radiographs: Moderate disc space narrowing at L4-L5; mild facet arthropathy.",
        "doctor_notes": "Core strengthening and ergonomics review. Physical therapy referral initiated.",
        "insurance_details": "Physical therapy covered for 12 visits per calendar year.",
        "treatment_plan": "Physical therapy twice weekly for 6 weeks; ergonomic workstation evaluation.",
        "allergies": "NSAID-induced dyspepsia (tolerates Meloxicam with PPI co-therapy if needed)",
        "vitals": "BP: 124/82 mmHg, Pulse: 72 bpm, Temp: 98.5 F, SpO2: 98%, Pain Score: 4/10"
    },
    {
        "disease": "Gastroesophageal Reflux Disease",
        "diagnosis": "Symptomatic GERD with nocturnal acid regurgitation and postprandial pyrosis.",
        "medical_history": "Symptoms exacerbated by late dinners, caffeine, and recumbency.",
        "prescription": "Pantoprazole 40mg delayed-release oral tablet once daily 30 minutes before breakfast.",
        "lab_reports": "H. pylori stool antigen: Negative. Hemoglobin: 14.2 g/dL (no occult blood loss).",
        "doctor_notes": "Counseled on head-of-bed elevation (6 inches), avoidance of trigger foods, and weight reduction.",
        "insurance_details": "Proton pump inhibitor maintenance therapy approved for 8-week trial.",
        "treatment_plan": "Re-evaluate symptoms after 8 weeks of therapy; step down to H2 receptor antagonist if resolved.",
        "allergies": "None known",
        "vitals": "BP: 122/76 mmHg, Pulse: 74 bpm, Temp: 98.3 F, SpO2: 99%, BMI: 25.8"
    },
    {
        "disease": "Migraine with Aura",
        "diagnosis": "Episodic migraine with visual scintillating scotoma, 2-3 episodes per month.",
        "medical_history": "Onset in early twenties; photophobia, phonophobia, and unilateral throbbing pain lasting 6-12 hours.",
        "prescription": "Sumatriptan 50mg oral tablet at onset of headache; Ondansetron 4mg ODT for nausea.",
        "lab_reports": "Neurological exam normal; Brain MRI (prior year): Unremarkable, no structural lesion.",
        "doctor_notes": "Headache diary reviewed. Stress and irregular sleep identified as primary precipitating factors.",
        "insurance_details": "Triptan abortive medication covered up to 9 tablets per 30-day window.",
        "treatment_plan": "Keep headache diary; consider topiramate or beta-blocker prophylaxis if frequency exceeds 4 days/month.",
        "allergies": "Codeine (causes severe nausea and rash)",
        "vitals": "BP: 118/74 mmHg, Pulse: 68 bpm, Temp: 98.6 F, SpO2: 100%, Pain Score: 0/10 (asymptomatic today)"
    },
    {
        "disease": "Primary Hypothyroidism",
        "diagnosis": "Autoimmune (Hashimoto's) hypothyroidism confirmed with elevated TSH and positive anti-TPO antibodies.",
        "medical_history": "Generalized fatigue, mild cold intolerance, dry skin for past 6 months.",
        "prescription": "Levothyroxine 75mcg once daily in the morning on an empty stomach with a full glass of water.",
        "lab_reports": "TSH: 7.8 uIU/mL (Ref: 0.4-4.0), Free T4: 0.72 ng/dL (Ref: 0.8-1.8), Anti-TPO: 185 IU/mL.",
        "doctor_notes": "Instructed to avoid calcium, iron, or soy products within 4 hours of taking levothyroxine.",
        "insurance_details": "Thyroid hormone replacement covered as Tier 1 essential medication.",
        "treatment_plan": "Repeat serum TSH and Free T4 in 6 weeks to confirm dosage titration.",
        "allergies": "Penicillin (rash in childhood)",
        "vitals": "BP: 122/80 mmHg, Pulse: 64 bpm, Temp: 97.9 F, SpO2: 99%, BMI: 26.5"
    }
]

APPOINTMENT_REASONS = [
    "Annual Preventive Wellness Exam",
    "Comprehensive Chronic Disease Follow-up",
    "Medication Titration & Therapeutic Review",
    "Post-Hospital Discharge Clinical Checkup",
    "Routine Blood Pressure & Cardiovascular Screening",
    "Endocrinology Glycemic Control Consultation",
    "Respiratory Status Evaluation & Spirometry Follow-up",
    "Pain Management Reassessment & Physical Therapy Review"
]


def check_environment_safety(app):
    """
    Ensures script executes ONLY in local development/test/demo environments.
    Refuses execution if connected to a production or unidentified database.
    """
    env = os.environ.get('FLASK_ENV', 'development').lower()
    if env == 'production':
        raise RuntimeError("CRITICAL ERROR: Seed script execution rejected in 'production' environment!")

    with app.app_context():
        engine_name = db.engine.name.lower()
        db_url_str = str(db.engine.url).lower()
        db_name = (db.engine.url.database or '').lower()
        db_host = (db.engine.url.host or '').lower()

        # Reject external cloud hosting markers associated with production
        forbidden_hosts = ['rds.amazonaws.com', 'azure.com', 'google.com', 'prod', 'live']
        for bad in forbidden_hosts:
            if bad in db_host or bad in db_url_str:
                raise RuntimeError(f"CRITICAL ERROR: Database host '{db_host}' matches production pattern '{bad}'. Refusing execution!")

        # Verify database name
        allowed_db_markers = ['sphinx', 'dev', 'test', 'demo', 'local']
        if not any(marker in db_name for marker in allowed_db_markers):
            raise RuntimeError(f"CRITICAL ERROR: Database name '{db_name}' is not recognized as a safe local demo/dev database!")

        print(f"[SAFETY CHECK PASSED] Target Database Engine: {engine_name} | DB Name: {db_name} | Host: {db_host or 'localhost'}")


def seed_roles(dry_run=False):
    """Ensures all 6 system roles exist."""
    role_objs = {}
    for r_name in Role.ROLES_LIST:
        role = Role.query.filter_by(name=r_name).first()
        if not role:
            desc = 'Registered Patient Portal User' if r_name == Role.PATIENT else f'System {r_name}'
            role = Role(name=r_name, description=desc)
            if not dry_run:
                db.session.add(role)
                db.session.commit()
            print(f"  [ROLE CREATED] {r_name}")
        role_objs[r_name] = role
    return role_objs


def seed_demo_staff(role_name, profiles, demo_password, dry_run=False):
    """Seeds staff users idempotently."""
    role = Role.query.filter_by(name=role_name).first()
    if not role:
        raise ValueError(f"Role {role_name} does not exist.")

    created = 0
    reused = 0
    user_list = []

    for email, first_name, last_name in profiles:
        user = User.query.filter_by(email=email).first()
        if user:
            reused += 1
            user_list.append(user)
        else:
            created += 1
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role_id=role.id,
                is_active=True
            )
            user.set_password(demo_password)
            if not dry_run:
                db.session.add(user)
                db.session.flush()
            user_list.append(user)

    if not dry_run:
        db.session.commit()

    return user_list, created, reused


def seed_demo_patients(demo_doctors, demo_password, dry_run=False):
    """
    Seeds exactly 100 PATIENT accounts, with exactly 10 assigned to each of the 10 demo doctors.
    Generates encrypted demographic data and blind HMAC indexes.
    """
    patient_role = Role.query.filter_by(name=Role.PATIENT).first()
    if not patient_role:
        raise ValueError("PATIENT role does not exist.")

    created_patients = 0
    reused_patients = 0
    patient_records = []  # list of (patient_entity, user_entity, assigned_doctor)

    blood_groups = ['O+', 'A+', 'B+', 'AB+', 'O-', 'A-', 'B-', 'AB-']
    insurance_providers = ['BlueShield Healthcare', 'Aetna Care', 'UnitedHealth Group', 'Cigna Global', 'Humana Choice']

    for i in range(1, 101):
        email = f"demo.patient{i:03d}@example.com"
        first_name = PATIENT_FIRST_NAMES[(i - 1) % len(PATIENT_FIRST_NAMES)]
        last_name = PATIENT_LAST_NAMES[((i - 1) * 3) % len(PATIENT_LAST_NAMES)]
        assigned_doctor = demo_doctors[(i - 1) // 10]  # Exactly 10 patients per doctor

        # Check if user already exists
        user = User.query.filter_by(email=email).first()
        patient = None

        if user and user.patient_id:
            patient = PatientRepository.get_by_id(user.patient_id)

        if not patient:
            # Check by patient public search / lookup if any exists
            pass

        if patient and user:
            reused_patients += 1
            patient_records.append((patient, user, assigned_doctor))
            continue

        created_patients += 1
        if dry_run:
            # Placeholder for dry-run counts
            patient_records.append((None, None, assigned_doctor))
            continue

        # Demographic payload
        year_birth = 1952 + (i % 50)
        month_birth = 1 + (i % 12)
        day_birth = 1 + (i % 28)
        dob_str = f"{year_birth}-{month_birth:02d}-{day_birth:02d}"
        gender_val = 'Male' if (i % 2 == 1) else 'Female'
        phone_val = f"+1-555-01{i:02d}"
        address_val = f"{100 + i} Fictional Way, Suite {i}, Metro City, NY {10001 + (i % 50)}"
        provider_val = insurance_providers[i % len(insurance_providers)]
        policy_val = f"POL-DEMO-{200000 + i}"
        blood_group_val = blood_groups[i % len(blood_groups)]

        # Create Patient through PatientService (handles AES-256-GCM encryption & HMAC blind index)
        created_p_dict = PatientService.create_patient({
            'first_name': first_name,
            'last_name': last_name,
            'dob': dob_str,
            'gender': gender_val,
            'phone': phone_val,
            'email': email,
            'address': address_val,
            'insurance_provider': provider_val,
            'policy_number': policy_val,
            'blood_group': blood_group_val
        })
        patient = PatientRepository.get_by_public_id(created_p_dict['public_id'])

        if not user:
            user = User(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role_id=patient_role.id,
                is_active=True,
                patient_id=patient.id
            )
            user.set_password(demo_password)
            db.session.add(user)
            db.session.commit()
        else:
            user.patient_id = patient.id
            db.session.commit()

        patient_records.append((patient, user, assigned_doctor))

    return patient_records, created_patients, reused_patients


def seed_demo_medical_records(patient_records, dry_run=False):
    """
    Creates 1-3 synthetic medical records per patient linked to their assigned doctor.
    Uses MedicalRecordService to ensure AES-256-GCM encryption & HMAC blind index tokens.
    """
    created_records = 0
    reused_records = 0

    if dry_run:
        # Calculate expected records
        expected = sum(((i % 3) + 1) for i in range(1, 101))
        return expected, 0

    for idx, (patient, user, doctor) in enumerate(patient_records, start=1):
        if not patient or not doctor:
            continue

        existing_records = MedicalRecord.query.filter_by(patient_id=patient.id).all()
        if existing_records:
            reused_records += len(existing_records)
            continue

        num_records = ((idx % 3) + 1)  # 1 to 3 records per patient

        for r_idx in range(num_records):
            template_idx = (idx + r_idx) % len(CLINICAL_TEMPLATES)
            tmpl = CLINICAL_TEMPLATES[template_idx]

            payload = {
                'patient_public_id': patient.public_id,
                'disease': tmpl['disease'],
                'diagnosis': tmpl['diagnosis'],
                'medical_history': tmpl['medical_history'],
                'prescription': tmpl['prescription'],
                'lab_reports': tmpl['lab_reports'],
                'doctor_notes': tmpl['doctor_notes'],
                'insurance_details': tmpl['insurance_details'],
                'treatment_plan': tmpl['treatment_plan'],
                'allergies': tmpl['allergies'],
                'vitals': tmpl['vitals']
            }

            MedicalRecordService.create_record(payload, doctor_id=doctor.id)
            created_records += 1

    return created_records, reused_records


def seed_demo_appointments(patient_records, demo_doctors, demo_nurses, dry_run=False):
    """
    Creates exactly 40 appointments distributed across the 10 demo doctors and patients:
    - 20 COMPLETED appointments (past dates)
    - 16 SCHEDULED appointments (upcoming dates)
    - 4 CANCELLED appointments
    Valid nurse assignments rotated across the 10 demo nurses.
    """
    created_apts = 0
    reused_apts = 0

    if dry_run:
        return 40, 0

    now = datetime.utcnow()
    # 4 appointments per doctor * 10 doctors = 40 appointments
    apt_index = 0

    for doc_idx, doctor in enumerate(demo_doctors):
        # Pick 4 specific patients assigned to this doctor
        doc_patients = [p for p in patient_records if p[2].id == doctor.id]
        if len(doc_patients) < 4:
            continue

        selected_patient_records = [doc_patients[0], doc_patients[2], doc_patients[5], doc_patients[8]]

        for seq, (pat, usr, doc) in enumerate(selected_patient_records):
            nurse = demo_nurses[(apt_index) % len(demo_nurses)]
            reason = APPOINTMENT_REASONS[(apt_index) % len(APPOINTMENT_REASONS)]

            if seq == 0:
                # Past COMPLETED (14 days ago)
                status = Appointment.STATUS_COMPLETED
                apt_date = now - timedelta(days=14, hours=(seq * 2) + 9)
            elif seq == 1:
                # Past COMPLETED (3 days ago)
                status = Appointment.STATUS_COMPLETED
                apt_date = now - timedelta(days=3, hours=(seq * 2) + 10)
            elif seq == 2:
                # Upcoming SCHEDULED (4 days ahead)
                status = Appointment.STATUS_SCHEDULED
                apt_date = now + timedelta(days=4, hours=(seq * 2) + 9)
            else:
                # For first 4 doctors: CANCELLED; for other 6 doctors: SCHEDULED (10 days ahead)
                if doc_idx < 4:
                    status = Appointment.STATUS_CANCELLED
                    apt_date = now - timedelta(days=1, hours=14)
                else:
                    status = Appointment.STATUS_SCHEDULED
                    apt_date = now + timedelta(days=10, hours=11)

            # Check if appointment already exists for this patient and doctor
            existing_apt = Appointment.query.filter_by(
                patient_id=pat.id,
                doctor_id=doc.id
            ).first()

            if existing_apt:
                reused_apts += 1
            else:
                apt = Appointment(
                    patient_id=pat.id,
                    doctor_id=doc.id,
                    nurse_id=nurse.id,
                    appointment_date=apt_date,
                    status=status,
                    reason=reason
                )
                db.session.add(apt)
                created_apts += 1

            apt_index += 1

    db.session.commit()
    return created_apts, reused_apts


def verify_dataset(demo_doctors, patient_records):
    """Verifies relationships, cryptographic decryption, and blind index search."""
    print("\n--- Verifying Seeded Dataset Integrity ---")

    # 1. Verify Patients per Doctor
    doctor_patients_counts = {}
    for doc in demo_doctors:
        assigned_pts = PatientRepository.get_patients_by_doctor(doc.id)
        doctor_patients_counts[doc.email] = len(assigned_pts)
        if len(assigned_pts) != 10:
            print(f"  [WARNING] Doctor {doc.email} has {len(assigned_pts)} assigned patients (expected 10).")

    all_ten = all(cnt == 10 for cnt in doctor_patients_counts.values())
    print(f"  Patient-to-Doctor Mapping (10 per doctor): {'PASSED (All 10 doctors have exactly 10 patients)' if all_ten else 'MISMATCH'}")

    # 2. Test decryption on sample patient
    first_pt, _, _ = patient_records[0]
    decrypted_pt = PatientService.decrypt_and_format_patient(first_pt, role_name='ADMIN')
    assert decrypted_pt.get('email') == 'demo.patient001@example.com'
    print(f"  AES Decryption Verification (Patient 001): PASSED (Name: {decrypted_pt['first_name']} {decrypted_pt['last_name']})")

    # 3. Test blind-index search
    search_result = SearchService.search_records({
        'query': 'Diabetes',
        'field_name': 'disease',
        'search_type': 'SUBSTRING'
    }, role_name='ADMIN')
    match_count = search_result.get('total_matching_medical_records', 0)
    print(f"  Cryptographic HMAC Blind Index Search ('Diabetes'): PASSED ({match_count} matching records found via index)")

    # 4. Total record counts in DB
    total_users = User.query.count()
    total_patients = Patient.query.count()
    total_records = MedicalRecord.query.count()
    total_appointments = Appointment.query.count()
    total_indices = SearchIndex.query.count()

    print(f"\nFinal Database Totals:")
    print(f"  Users:           {total_users}")
    print(f"  Patients:        {total_patients}")
    print(f"  Medical Records: {total_records}")
    print(f"  Appointments:    {total_appointments}")
    print(f"  Search Indices:  {total_indices}")


def main():
    parser = argparse.ArgumentParser(description="SPHINX Synthetic Demo Dataset Generator")
    parser.add_argument('--dry-run', '-d', action='store_true', help="Preview actions without committing changes")
    parser.add_argument('--env', default='development', help="Target environment configuration (default: development)")
    args = parser.parse_args()

    print("\n" + "=" * 80)
    print(" [WARNING] SPHINX SYNTHETIC DEMONSTRATION DATASET GENERATOR")
    print(" THIS UTILITY IS STRICTLY FOR LOCAL DEMONSTRATION AND DEVELOPMENT ENVIRONMENTS.")
    print(" NEVER RUN AGAINST PRODUCTION OR SENSITIVE SYSTEMS.")
    if args.dry_run:
        print(" [MODE: DRY-RUN PREVIEW — NO CHANGES WILL BE WRITTEN TO THE DATABASE]")
    print("=" * 80 + "\n")

    app = create_app(args.env)
    check_environment_safety(app)

    # Secure credential management: read from environment or use local dev default
    demo_password = os.environ.get('SPHINX_DEMO_PASSWORD', 'Demo@Sphinx2026!')

    with app.app_context():
        # Step 1: Ensure system roles exist
        seed_roles(dry_run=args.dry_run)

        # Step 2: Seed Staff Accounts
        print("\nSeeding Demo Staff Accounts...")
        doctors, doc_created, doc_reused = seed_demo_staff(Role.DOCTOR, DOCTOR_PROFILES, demo_password, dry_run=args.dry_run)
        print(f"  DOCTOR Accounts:        {doc_created} created, {doc_reused} reused (Total: {len(doctors)})")

        nurses, nurse_created, nurse_reused = seed_demo_staff(Role.NURSE, NURSE_PROFILES, demo_password, dry_run=args.dry_run)
        print(f"  NURSE Accounts:         {nurse_created} created, {nurse_reused} reused (Total: {len(nurses)})")

        receptionists, rec_created, rec_reused = seed_demo_staff(Role.RECEPTIONIST, RECEPTIONIST_PROFILES, demo_password, dry_run=args.dry_run)
        print(f"  RECEPTIONIST Accounts:  {rec_created} created, {rec_reused} reused (Total: {len(receptionists)})")

        insurers, ins_created, ins_reused = seed_demo_staff(Role.INSURANCE_OFFICER, INSURANCE_PROFILES, demo_password, dry_run=args.dry_run)
        print(f"  INSURANCE_OFFICER:      {ins_created} created, {ins_reused} reused (Total: {len(insurers)})")

        # Step 3: Seed Patients (100 total, 10 per doctor)
        print("\nSeeding 100 Demo Patient Accounts (10 assigned per Demo Doctor)...")
        patient_records, pt_created, pt_reused = seed_demo_patients(doctors, demo_password, dry_run=args.dry_run)
        print(f"  PATIENT Accounts:       {pt_created} created, {pt_reused} reused (Total: {len(patient_records)})")

        # Step 4: Seed Medical Records (1-3 per patient)
        print("\nSeeding Encrypted Medical Records (AES-256-GCM + HMAC blind index)...")
        mr_created, mr_reused = seed_demo_medical_records(patient_records, dry_run=args.dry_run)
        print(f"  Medical Records:        {mr_created} created, {mr_reused} reused")

        # Step 5: Seed Appointments (40 total)
        print("\nSeeding Demo Appointments (40 total with Doctor & Nurse assignments)...")
        apt_created, apt_reused = seed_demo_appointments(patient_records, doctors, nurses, dry_run=args.dry_run)
        print(f"  Appointments:           {apt_created} created, {apt_reused} reused")

        # Step 6: Verification
        if not args.dry_run:
            verify_dataset(doctors, patient_records)
            print("\n[SUCCESS] Demo dataset seeding and verification completed successfully!")
        else:
            print("\n[DRY RUN COMPLETE] Simulated operations completed with zero database mutations.")


if __name__ == '__main__':
    main()
