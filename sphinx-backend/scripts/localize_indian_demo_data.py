"""
SPHINX Indian Demo Data Localization Utility
Idempotent script to localize synthetic staff and patient demographics to Indian (Karnataka) context.
Preserves credentials, email addresses, password hashes, roles, IDs, relationships, appointments, and audit history.
"""
import os
import sys
import argparse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")

from app import create_app
from app.extensions import db
from app.models.user import User
from app.models.role import Role
from app.models.patient import Patient
from app.models.medical_record import MedicalRecord
from app.models.search_index import SearchIndex
from app.models.appointment import Appointment
from app.models.billing import BillingRecord
from app.crypto.aes_cipher import AESCipher
from app.crypto.hmac_indexer import HMACSearchIndexer
from app.repositories.search_repository import SearchRepository
from app.services.search_service import SearchService


# ---------------------------------------------------------------------------
# Curated Indian (Karnataka-focused) Demo Names and Demographics
# ---------------------------------------------------------------------------

DOCTOR_NAMES = [
    ("Rajesh", "Hegde"),      # demo.doctor01
    ("Priya", "Shenoy"),      # demo.doctor02
    ("Vikram", "Bhat"),       # demo.doctor03
    ("Ananya", "Kamath"),     # demo.doctor04
    ("Suresh", "Nayak"),      # demo.doctor05
    ("Sunita", "Rao"),        # demo.doctor06
    ("Arvind", "Kulkarni"),   # demo.doctor07
    ("Meenakshi", "Prabhu"),  # demo.doctor08
    ("Sandeep", "Pai"),       # demo.doctor09
    ("Shilpa", "Shetty"),     # demo.doctor10
]

NURSE_NAMES = [
    ("Deepa", "Acharya"),     # demo.nurse01
    ("Soumya", "Gowda"),      # demo.nurse02
    ("Kavitha", "Poojary"),   # demo.nurse03
    ("Rekha", "Shetty"),      # demo.nurse04
    ("Manjula", "Naik"),      # demo.nurse05
    ("Rashmi", "Fernandes"),  # demo.nurse06
    ("Sneha", "D'Souza"),     # demo.nurse07
    ("Bhavya", "Suvarna"),    # demo.nurse08
    ("Preethi", "Bangera"),   # demo.nurse09
    ("Jyothi", "Marate"),     # demo.nurse10
]

RECEPTIONIST_NAMES = [
    ("Pooja", "Alva"),
    ("Naveen", "Devadiga"),
    ("Swathi", "Kotian"),
    ("Chethan", "Mendon"),
    ("Archana", "Kulal"),
]

INSURANCE_OFFICER_NAMES = [
    ("Ganesh", "Acharya"),
    ("Divya", "Mogaveera"),
    ("Harish", "Kundar"),
]

PATIENT_FIRST_NAMES = [
    "Rohan", "Anjali", "Aditya", "Sneha", "Karthik", "Divya", "Nikhil", "Pooja",
    "Rahul", "Shreya", "Pranav", "Neha", "Varun", "Ritu", "Manoj", "Megha",
    "Abhishek", "Swati", "Santosh", "Keerthi", "Kiran", "Vidya", "Sachin", "Shilpa",
    "Mahesh", "Smitha", "Vinay", "Geetha", "Chetan", "Roopa", "Harish", "Rashmi",
    "Deepak", "Deepa", "Rakesh", "Shwetha", "Prashant", "Ashwini", "Vijay", "Sowmya",
    "Praveen", "Sindhu", "Arun", "Bhavana", "Sunil", "Namratha", "Anand", "Priyanka",
    "Vivek", "Tejaswini", "Sharath", "Harini", "Sudhir", "Sushma", "Ajay", "Bindu",
    "Sandesh", "Chaithra", "Nitin", "Pavithra", "Raghavendra", "Radhika", "Suhas", "Lavanya",
    "Darshan", "Nandini", "Raghu", "Pallavi", "Gautham", "Varsha", "Lokesh", "Archana",
    "Yashwanth", "Kusuma", "Bharath", "Shobha", "Uday", "Jayanthi", "Mohan", "Suma",
    "Satish", "Malini", "Dileep", "Sharada", "Nagesh", "Usha", "Jagadeesh", "Vani",
    "Shrinivas", "Champa", "Girish", "Jyothi", "Pramod", "Hema", "Guruprasad", "Padma",
    "Tejas", "Shakuntala", "Sanjay", "Nirmala"
]

PATIENT_LAST_NAMES = [
    "Hegde", "Shenoy", "Bhat", "Kamath", "Nayak", "Rao", "Kulkarni", "Prabhu",
    "Pai", "Shetty", "Poojary", "Gowda", "Acharya", "Naik", "Suvarna", "Bangera",
    "Alva", "Kotian", "Devadiga", "Kulal", "Mendon", "Mogaveera", "Kundar", "Marate",
    "Patil", "Desai", "Joshi", "Deshmukh", "Kunder", "Salian", "Amin", "Karkera",
    "Shrestha", "Udupa", "Holla", "Somayaji", "Karanth", "Ballal", "Kadamba", "Adiga",
    "Tantri", "Upadhyaya", "Madhyastha", "Hebbar", "Vasishta", "Samaga", "Bayari", "Shastry",
    "Padmashali", "Somayaji", "Hegde", "Shenoy", "Bhat", "Kamath", "Nayak", "Rao",
    "Kulkarni", "Prabhu", "Pai", "Shetty", "Poojary", "Gowda", "Acharya", "Naik",
    "Suvarna", "Bangera", "Alva", "Kotian", "Devadiga", "Kulal", "Mendon", "Mogaveera",
    "Kundar", "Marate", "Patil", "Desai", "Joshi", "Deshmukh", "Kunder", "Salian",
    "Amin", "Karkera", "Shrestha", "Udupa", "Holla", "Somayaji", "Karanth", "Ballal",
    "Kadamba", "Adiga", "Tantri", "Upadhyaya", "Madhyastha", "Hebbar", "Vasishta", "Samaga",
    "Bayari", "Shastry", "Padmashali", "Somayaji"
]

KARNATAKA_ADDRESSES = [
    "Flat 302, Palm Meadows, Whitefield, Bengaluru, Karnataka 560066",
    "#45, 2nd Main, Indiranagar, Bengaluru, Karnataka 560038",
    "#12, Kadri Hills, Kadri, Mangaluru, Karnataka 575004",
    "Flat 104, Ocean Pearl Apts, Bejai, Mangaluru, Karnataka 575004",
    "#78, Temple Road, Car Street, Udupi, Karnataka 576101",
    "#23, Vidyaratna Nagar, Manipal, Karnataka 576104",
    "#89, Saraswathipuram, 5th Cross, Mysuru, Karnataka 570009",
    "Flat 501, Gokulam 3rd Stage, Mysuru, Karnataka 570002",
    "#67, Vidyanagar, Hubballi, Karnataka 580021",
    "#15, Tilakwadi, 2nd Gate, Belagavi, Karnataka 590006",
    "#42, Court Road, Karkala, Karnataka 574104",
    "#11, Gandhinagar, Kundapura, Karnataka 576201",
    "#90, Main Bazaar, Puttur, Karnataka 574201",
    "#34, College Road, Moodbidri, Karnataka 574227",
    "#56, Kuvempu Nagar, Shivamogga, Karnataka 577201",
    "Flat 203, Jayalakshmipuram, Mysuru, Karnataka 570012",
    "#88, Malleshwaram, 8th Cross, Bengaluru, Karnataka 560003",
    "#19, Jayanagar 4th Block, Bengaluru, Karnataka 560011",
    "#31, Koramangala 5th Block, Bengaluru, Karnataka 560095",
    "#72, BTM Layout 2nd Stage, Bengaluru, Karnataka 560076",
]

INDIAN_INSURANCE_PROVIDERS = [
    ("Star Health India (Demo)", "SHI-KA-2026-"),
    ("Care Health Insurance (Demo)", "CHI-BLR-2026-"),
    ("Niva Bupa Health (Demo)", "NBH-UDU-2026-"),
    ("HDFC ERGO Health (Demo)", "HEH-MYS-2026-"),
    ("ICICI Lombard Health (Demo)", "ILH-MNG-2026-"),
    ("National Insurance Health (Demo)", "NIH-HUB-2026-"),
    ("Bajaj Allianz Health (Demo)", "BAH-BEL-2026-"),
    ("ManipalCigna Health (Demo)", "MCH-MNP-2026-"),
]


def localize_data(dry_run: bool = True):
    mode_str = "DRY-RUN (No changes will be saved)" if dry_run else "EXECUTE (Applying changes to database)"
    print(f"\n============================================================")
    print(f" SPHINX Indian Demo Data Localization")
    print(f" Mode: {mode_str}")
    print(f"============================================================\n")

    app = create_app()
    with app.app_context():
        # 1. Localize Staff Accounts
        print("[*] Auditing Staff Accounts...")
        staff_updates = []
        
        # Doctors
        doctors = User.query.join(Role).filter(Role.name == Role.DOCTOR).order_by(User.id.asc()).all()
        for doc in doctors:
            if doc.email.startswith("demo.doctor"):
                # demo.doctor01 .. demo.doctor10
                idx = int(doc.email[11:13]) - 1
                target_fn, target_ln = DOCTOR_NAMES[idx % len(DOCTOR_NAMES)]
            elif doc.email == "dr.smith@sphinxhealth.com":
                target_fn, target_ln = ("Rajesh", "Hegde")
            elif doc.email == "drviraj@sphinxhealth.com":
                target_fn, target_ln = ("Viraj", "Jain")
            elif doc.email == "ravindra@sphinxhealth.com":
                target_fn, target_ln = ("Ravindra", "Jadeja")
            elif doc.email == "dr.sinchana@sphinxhealth.com":
                target_fn, target_ln = ("Sinchana", "S")
            elif doc.email == "new_doctor@sphinxhealth.com":
                target_fn, target_ln = ("Mahi", "Shetty")
            else:
                target_fn, target_ln = doc.first_name, doc.last_name

            if doc.first_name != target_fn or doc.last_name != target_ln:
                staff_updates.append((doc, target_fn, target_ln, f"Dr. {target_fn} {target_ln}"))

        # Nurses
        nurses = User.query.join(Role).filter(Role.name == Role.NURSE).order_by(User.id.asc()).all()
        for nurse in nurses:
            if nurse.email.startswith("demo.nurse"):
                idx = int(nurse.email[10:12]) - 1
                target_fn, target_ln = NURSE_NAMES[idx % len(NURSE_NAMES)]
            elif nurse.email == "nurse.john@sphinxhealth.com":
                target_fn, target_ln = ("Deepa", "Acharya")
            else:
                target_fn, target_ln = nurse.first_name, nurse.last_name

            if nurse.first_name != target_fn or nurse.last_name != target_ln:
                staff_updates.append((nurse, target_fn, target_ln, f"{target_fn} {target_ln}"))

        # Receptionists
        receptionists = User.query.join(Role).filter(Role.name == Role.RECEPTIONIST).order_by(User.id.asc()).all()
        for recep in receptionists:
            if recep.email.startswith("demo.receptionist"):
                idx = int(recep.email[17:19]) - 1
                target_fn, target_ln = RECEPTIONIST_NAMES[idx % len(RECEPTIONIST_NAMES)]
            elif recep.email == "rec.sarah@sphinxhealth.com":
                target_fn, target_ln = ("Pooja", "Alva")
            else:
                target_fn, target_ln = recep.first_name, recep.last_name

            if recep.first_name != target_fn or recep.last_name != target_ln:
                staff_updates.append((recep, target_fn, target_ln, f"{target_fn} {target_ln}"))

        # Insurance Officers
        officers = User.query.join(Role).filter(Role.name == Role.INSURANCE_OFFICER).order_by(User.id.asc()).all()
        for off in officers:
            if off.email.startswith("demo.insurance"):
                idx = int(off.email[14:16]) - 1
                target_fn, target_ln = INSURANCE_OFFICER_NAMES[idx % len(INSURANCE_OFFICER_NAMES)]
            elif off.email == "ins.mark@sphinxhealth.com":
                target_fn, target_ln = ("Ganesh", "Acharya")
            else:
                target_fn, target_ln = off.first_name, off.last_name

            if off.first_name != target_fn or off.last_name != target_ln:
                staff_updates.append((off, target_fn, target_ln, f"{target_fn} {target_ln}"))

        print(f"    - Staff accounts to update: {len(staff_updates)}")
        for u, new_fn, new_ln, disp in staff_updates:
            print(f"      [{u.role.name:<18}] {u.email:<30}: '{u.first_name} {u.last_name}' -> '{new_fn} {new_ln}'")

        if not dry_run:
            for u, new_fn, new_ln, _ in staff_updates:
                u.first_name = new_fn
                u.last_name = new_ln

        # 2. Localize Patient Demographics and Cryptographic Search Indices
        print("\n[*] Auditing Patient Demographics & Encrypted Records...")
        patients = Patient.query.order_by(Patient.id.asc()).all()
        patient_updates = []
        
        for idx, pat in enumerate(patients):
            current_fn = AESCipher.decrypt(pat.first_name_enc) if pat.first_name_enc else ""
            current_ln = AESCipher.decrypt(pat.last_name_enc) if pat.last_name_enc else ""
            dec_email = AESCipher.decrypt(pat.email_enc) if pat.email_enc else ""
            
            # Map demo patients (demo.patient001 .. demo.patient100)
            if dec_email.startswith("demo.patient"):
                p_num = int(dec_email[12:15]) - 1
                target_fn = PATIENT_FIRST_NAMES[p_num % len(PATIENT_FIRST_NAMES)]
                target_ln = PATIENT_LAST_NAMES[p_num % len(PATIENT_LAST_NAMES)]
                target_addr = KARNATAKA_ADDRESSES[p_num % len(KARNATAKA_ADDRESSES)]
                target_phone = f"+91 91234 {str(p_num + 1).zfill(5)}"
                ins_prov, ins_prefix = INDIAN_INSURANCE_PROVIDERS[p_num % len(INDIAN_INSURANCE_PROVIDERS)]
                target_policy = f"{ins_prefix}{str(10000 + (p_num * 37) % 89999)}"
            elif dec_email == "eleanor.vance@example.com":
                target_fn, target_ln = "Anjali", "Shenoy"
                target_addr = KARNATAKA_ADDRESSES[0]
                target_phone = "+91 91234 00101"
                ins_prov, ins_prefix = INDIAN_INSURANCE_PROVIDERS[0]
                target_policy = f"{ins_prefix}99012"
            else:
                # Existing bootstrap patients with Indian names (e.g. Rav Kumar, Vinith S, Shreyas S)
                target_fn = current_fn.capitalize()
                target_ln = current_ln.capitalize()
                target_addr = KARNATAKA_ADDRESSES[idx % len(KARNATAKA_ADDRESSES)]
                target_phone = f"+91 91234 {str(100 + idx).zfill(5)}"
                ins_prov, ins_prefix = INDIAN_INSURANCE_PROVIDERS[idx % len(INDIAN_INSURANCE_PROVIDERS)]
                target_policy = f"{ins_prefix}{str(10000 + (idx * 41) % 89999)}"

            # Check if patient fields need updating
            current_addr = AESCipher.decrypt(pat.address_enc) if pat.address_enc else ""
            current_phone = AESCipher.decrypt(pat.phone_enc) if pat.phone_enc else ""
            current_ins = AESCipher.decrypt(pat.insurance_provider_enc) if pat.insurance_provider_enc else ""

            if (current_fn != target_fn or current_ln != target_ln or 
                "Karnataka" not in current_addr or not current_phone.startswith("+91") or
                "(Demo)" not in current_ins):
                patient_updates.append({
                    'patient': pat,
                    'old_name': f"{current_fn} {current_ln}",
                    'new_first': target_fn,
                    'new_last': target_ln,
                    'new_address': target_addr,
                    'new_phone': target_phone,
                    'new_insurance_provider': ins_prov,
                    'new_policy_number': target_policy
                })

        print(f"    - Patient records to update: {len(patient_updates)}")
        sample_preview = patient_updates[:5]
        for p_up in sample_preview:
            p = p_up['patient']
            print(f"      [Patient #{p.id} ({p.public_id[:8]})]: '{p_up['old_name']}' -> '{p_up['new_first']} {p_up['new_last']}' | {p_up['new_phone']} | {p_up['new_insurance_provider']}")
        if len(patient_updates) > 5:
            print(f"      ... and {len(patient_updates) - 5} more patients")

        # Execution Phase
        if not dry_run:
            print("\n[*] Executing localization updates with HMAC index regeneration...")
            total_tokens_added = 0
            
            for p_up in patient_updates:
                p = p_up['patient']
                # 1. Update encrypted fields using AES-256-GCM
                p.first_name_enc = AESCipher.encrypt(p_up['new_first'])
                p.last_name_enc = AESCipher.encrypt(p_up['new_last'])
                p.address_enc = AESCipher.encrypt(p_up['new_address'])
                p.phone_enc = AESCipher.encrypt(p_up['new_phone'])
                p.insurance_provider_enc = AESCipher.encrypt(p_up['new_insurance_provider'])
                p.policy_number_enc = AESCipher.encrypt(p_up['new_policy_number'])

                # 2. Cryptographic Search Index Regeneration:
                # IMPORTANT: Only delete demographic tokens (record_id is None). Do NOT touch clinical record tokens!
                SearchIndex.query.filter_by(patient_id=p.id, record_id=None).delete()

                # Generate new blind index tokens for demographic searches
                index_entries = []
                # First name
                for token, t_type in HMACSearchIndexer.generate_all_index_entries('first_name', p_up['new_first']):
                    index_entries.append(('first_name', token, t_type, p.id, None))
                # Full name
                full_name = f"{p_up['new_first']} {p_up['new_last']}"
                for token, t_type in HMACSearchIndexer.generate_all_index_entries('name', full_name):
                    index_entries.append(('name', token, t_type, p.id, None))
                # Last name
                for token, t_type in HMACSearchIndexer.generate_all_index_entries('last_name', p_up['new_last']):
                    index_entries.append(('last_name', token, t_type, p.id, None))
                # Blood group (preserve existing blood group)
                bg = AESCipher.decrypt(p.blood_group_enc) if p.blood_group_enc else ""
                if bg:
                    for token, t_type in HMACSearchIndexer.generate_all_index_entries('blood_group', bg):
                        index_entries.append(('blood_group', token, t_type, p.id, None))

                SearchRepository.add_tokens(index_entries)
                total_tokens_added += len(index_entries)

            db.session.commit()
            print(f"[+] Successfully committed {len(staff_updates)} staff updates, {len(patient_updates)} patient demographic updates, and regenerated {total_tokens_added} HMAC blind-index tokens.")

        # 4. Integrity and Cryptographic Verification
        print("\n================ INTEGRITY VERIFICATION ================")
        print(f"Staff Localized:          {len(staff_updates)}")
        print(f"Patients Localized:       {len(patient_updates)}")

        if not dry_run:
            print("\n[*] Running Post-Execution Integrity Checks:")
            
            # Check 1: Decrypt sample patient
            sample_p = Patient.query.first()
            dec_first = AESCipher.decrypt(sample_p.first_name_enc)
            dec_last = AESCipher.decrypt(sample_p.last_name_enc)
            dec_addr = AESCipher.decrypt(sample_p.address_enc)
            dec_phone = AESCipher.decrypt(sample_p.phone_enc)
            print(f"  [1] Sample Patient Decryption Check (ID #{sample_p.id}):")
            print(f"      Name:    {dec_first} {dec_last}")
            print(f"      Address: {dec_addr}")
            print(f"      Phone:   {dec_phone}")

            # Check 2: Verify HMAC substring search for 'Diabetes'
            admin_user = User.query.join(Role).filter(Role.name == Role.ADMIN).first()
            criteria = {
                'query': 'Diabetes',
                'field_name': 'disease',
                'search_type': 'SUBSTRING',
                'purpose': 'TREATMENT'
            }
            results = SearchService.search_records(
                criteria=criteria,
                role_name=Role.ADMIN,
                user_id=admin_user.id
            )
            matching_recs = results.get('medical_records', [])
            print(f"  [2] Cryptographic Substring Search ('Diabetes'):")
            print(f"      Found {len(matching_recs)} matching records via HMAC blind index.")
            assert len(matching_recs) > 0, "Substring search for 'Diabetes' returned 0 results!"

            # Check 3: Verify HMAC Patient Name Search
            name_criteria = {
                'query': 'Rohan',
                'field_name': 'name',
                'search_type': 'SUBSTRING',
                'purpose': 'TREATMENT'
            }
            name_results = SearchService.search_records(
                criteria=name_criteria,
                role_name=Role.ADMIN,
                user_id=admin_user.id
            )
            matching_patients = name_results.get('patients', [])
            print(f"  [3] Cryptographic Patient Name Search ('Rohan'):")
            print(f"      Found {len(matching_patients)} matching patient records via HMAC blind index.")
            assert len(matching_patients) > 0, "Patient name search for 'Rohan' returned 0 results!"

            # Check 4: Check appointments and relationships intact
            total_apts = Appointment.query.count()
            total_bills = BillingRecord.query.count()
            total_users = User.query.count()
            print(f"  [4] Relationship Preservation Check:")
            print(f"      Total Users:        {total_users} (preserved)")
            print(f"      Total Appointments: {total_apts} (preserved)")
            print(f"      Total Bills:        {total_bills} (preserved)")
            assert total_apts == 46, f"Expected 46 appointments, found {total_apts}!"
            assert total_bills == 5, f"Expected 5 billing records, found {total_bills}!"
            assert total_users == 141, f"Expected 141 users, found {total_users}!"

            print("\n[+] ALL INTEGRITY AND CRYPTOGRAPHIC CHECKS PASSED PERFECTLY!")
        print("========================================================\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SPHINX Indian Demo Data Localization")
    parser.add_argument("--execute", action="store_true", help="Execute database updates (default is dry-run)")
    args = parser.parse_args()

    localize_data(dry_run=not args.execute)
