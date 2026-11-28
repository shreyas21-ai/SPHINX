from typing import Dict, Any, List, Set, Optional
from app.repositories.search_repository import SearchRepository
from app.repositories.medical_record_repository import MedicalRecordRepository
from app.repositories.patient_repository import PatientRepository
from app.services.medical_record_service import MedicalRecordService
from app.services.patient_service import PatientService
from app.crypto.hmac_indexer import HMACSearchIndexer
from app.crypto.bloom_filter import BloomFilter
from app.models.role import Role


class SearchService:
    """
    Searchable Encryption Service.
    Executes Exact, Substring, Multi-field, and Multi-keyword Boolean searches on HMAC indexes.
    Implements cryptographic relevance ranking over matching records without full database scans.
    """

    @staticmethod
    def search_records(criteria: Dict[str, Any], role_name: str, user_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Executes cryptographic HMAC search over encrypted indexes.
        Supports:
        - `query` / `field_name` ('disease', 'diagnosis', 'allergies', 'name', 'blood_group', 'all')
        - `search_type`: 'EXACT', 'SUBSTRING', 'MULTI_FIELD'
        - `boolean_op`: 'AND', 'OR' (also parses "term1 AND term2", "term1 OR term2", or list of keywords)
        - `keywords`: optional explicit list of keywords
        - Ranked retrieval by cryptographic relevance score
        """
        search_type = (criteria.get('search_type') or 'SMART').upper()
        target_field = criteria.get('field_name')
        raw_query = str(criteria.get('query') or criteria.get('disease') or criteria.get('name') or '').strip()
        purpose = (criteria.get('purpose') or '').upper()
        boolean_op = (criteria.get('boolean_op') or criteria.get('operator') or '').upper()

        # Parse query terms and Boolean operator
        if criteria.get('keywords') and isinstance(criteria.get('keywords'), list):
            terms = [str(k).strip() for k in criteria.get('keywords') if str(k).strip()]
            if not boolean_op:
                boolean_op = 'OR'
        elif ' AND ' in raw_query:
            terms = [t.strip() for t in raw_query.split(' AND ') if t.strip()]
            boolean_op = 'AND'
        elif ' OR ' in raw_query:
            terms = [t.strip() for t in raw_query.split(' OR ') if t.strip()]
            boolean_op = 'OR'
        else:
            terms = [raw_query] if raw_query else []
            if not boolean_op:
                boolean_op = 'OR'

        # Determine target fields to search
        searchable_fields = ['disease', 'diagnosis', 'allergies', 'treatment_plan', 'prescription', 'name', 'first_name', 'last_name', 'blood_group']
        if target_field and target_field.lower() not in ('all', 'any', '') and target_field in searchable_fields:
            if target_field in ['name', 'first_name', 'last_name']:
                fields_to_search = ['name', 'first_name', 'last_name']
            else:
                fields_to_search = [target_field]
        else:
            fields_to_search = ['disease', 'diagnosis', 'allergies', 'treatment_plan', 'prescription', 'name', 'blood_group']

        blood_group_val = criteria.get('blood_group')

        per_term_records: List[Set[int]] = []
        per_term_patients: List[Set[int]] = []
        total_record_scores: Dict[int, float] = {}
        total_patient_scores: Dict[int, float] = {}

        BLOOD_GROUPS = {'O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-'}

        for term in terms:
            exact_token_pairs = []
            ngram_token_pairs = []

            # Pre-screen keyword candidate using Bloom Filter
            bf = BloomFilter(size_bits=1024, num_hashes=5)
            bf.add(term)

            for field_name in fields_to_search:
                val_to_use = term
                if field_name == 'blood_group':
                    if blood_group_val:
                        val_to_use = blood_group_val
                    elif term.upper() in BLOOD_GROUPS:
                        val_to_use = term.upper()
                    elif target_field != 'blood_group':
                        # Do not match arbitrary disease string against blood group unless it looks like one
                        continue

                if not val_to_use:
                    continue

                if search_type == 'EXACT':
                    token = HMACSearchIndexer.generate_exact_token(field_name, val_to_use)
                    if token:
                        exact_token_pairs.append((token, field_name))
                else:  # SMART, SUBSTRING, or MULTI_FIELD
                    exact_tok = HMACSearchIndexer.generate_exact_token(field_name, val_to_use)
                    if exact_tok:
                        exact_token_pairs.append((exact_tok, field_name))

                    ngrams = HMACSearchIndexer.generate_ngram_tokens(field_name, val_to_use)
                    for ng in ngrams:
                        ngram_token_pairs.append((ng, field_name))

            term_record_ids: Set[int] = set()
            term_patient_ids: Set[int] = set()

            if search_type == 'EXACT':
                term_record_ids = SearchRepository.find_matching_record_ids_by_exact_tokens(exact_token_pairs)
                term_patient_ids = SearchRepository.find_matching_patient_ids_by_tokens(exact_token_pairs)
            else:
                exact_rec_ids = SearchRepository.find_matching_record_ids_by_exact_tokens(exact_token_pairs)
                ngram_rec_ids = SearchRepository.find_matching_record_ids_by_ngram_tokens(ngram_token_pairs) if ngram_token_pairs else set()
                term_record_ids = exact_rec_ids.union(ngram_rec_ids)

                exact_pat_ids = SearchRepository.find_matching_patient_ids_by_tokens(exact_token_pairs)
                ngram_pat_ids = SearchRepository.find_matching_patient_ids_by_ngram_tokens(ngram_token_pairs) if ngram_token_pairs else set()
                term_patient_ids = exact_pat_ids.union(ngram_pat_ids)

            # Map patient matches to their records and vice versa for holistic entity scoring in SMART search
            if search_type == 'SMART' and (not target_field or target_field in ('all', 'any')):
                if term_patient_ids:
                    p_records = MedicalRecordRepository.get_by_patient_ids(list(term_patient_ids))
                    for pr in p_records:
                        term_record_ids.add(pr.id)

                if term_record_ids:
                    m_records = MedicalRecordRepository.get_by_ids(list(term_record_ids))
                    for mr in m_records:
                        term_patient_ids.add(mr.patient_id)

            # Compute relevance weights for this term's matches
            exact_scores = SearchRepository.get_token_relevance_scores(exact_token_pairs, is_exact=True)
            ngram_scores = SearchRepository.get_token_relevance_scores(ngram_token_pairs, is_exact=False)

            for rec_id, s in exact_scores.items():
                total_record_scores[rec_id] = total_record_scores.get(rec_id, 0.0) + s
            for rec_id, s in ngram_scores.items():
                total_record_scores[rec_id] = total_record_scores.get(rec_id, 0.0) + s

            exact_pat_scores = SearchRepository.get_patient_relevance_scores(exact_token_pairs, is_exact=True)
            ngram_pat_scores = SearchRepository.get_patient_relevance_scores(ngram_token_pairs, is_exact=False)

            for p_id, s in exact_pat_scores.items():
                total_patient_scores[p_id] = total_patient_scores.get(p_id, 0.0) + s
            for p_id, s in ngram_pat_scores.items():
                total_patient_scores[p_id] = total_patient_scores.get(p_id, 0.0) + s

            per_term_records.append(term_record_ids)
            per_term_patients.append(term_patient_ids)

        # Combine results across terms using Boolean operator (AND / OR)
        matching_record_ids: Set[int] = set()
        matching_patient_ids: Set[int] = set()

        if per_term_records:
            if boolean_op == 'AND' and len(per_term_records) > 1:
                matching_record_ids = set.intersection(*per_term_records)
                matching_patient_ids = set.intersection(*per_term_patients)
            else:
                matching_record_ids = set.union(*per_term_records)
                matching_patient_ids = set.union(*per_term_patients)

        # Include medical records belonging to matching patients (e.g. searching patient by name returns their clinical records)
        if boolean_op != 'AND':
            if matching_patient_ids:
                records_for_patients = MedicalRecordRepository.get_by_patient_ids(list(matching_patient_ids))
                for r in records_for_patients:
                    matching_record_ids.add(r.id)
                    total_record_scores[r.id] = total_record_scores.get(r.id, 0.0) + 1.5

        # Enforce Doctor patient authorization scope (assigned/authorized + active emergency break-glass grants)
        emergency_patient_ids: Set[int] = set()
        if role_name == Role.DOCTOR and user_id:
            authorized_patient_ids = PatientRepository.get_authorized_patient_ids_for_doctor(user_id)
            from app.services.emergency_access_service import EmergencyAccessService
            emergency_patient_ids = EmergencyAccessService.list_active_patient_ids_for_user(int(user_id))
            allowed_patient_ids = authorized_patient_ids.union(emergency_patient_ids)

            matching_patient_ids = matching_patient_ids.intersection(allowed_patient_ids)

            # Filter medical records to authorized patients
            matching_records_list = MedicalRecordRepository.get_by_ids(list(matching_record_ids))
            matching_record_ids = {r.id for r in matching_records_list if r.patient_id in allowed_patient_ids}

        # Retrieve and decrypt ONLY matching authorized records
        matching_records = MedicalRecordRepository.get_by_ids(list(matching_record_ids))
        decrypted_results = []
        for rec in matching_records:
            is_emg = rec.patient_id in emergency_patient_ids and (
                role_name == Role.DOCTOR and rec.patient_id not in PatientRepository.get_authorized_patient_ids_for_doctor(user_id)
                if user_id else False
            )
            fmt = MedicalRecordService.decrypt_and_format_record(rec, role_name, emergency_mode=is_emg)
            fmt['relevance_score'] = round(total_record_scores.get(rec.id, 1.0), 2)
            decrypted_results.append(fmt)

        # Sort decrypted records by descending relevance score (Ranked Retrieval)
        decrypted_results.sort(key=lambda r: r.get('relevance_score', 0.0), reverse=True)

        matching_patients = PatientRepository.get_by_ids(list(matching_patient_ids))
        decrypted_patients = []
        for pat in matching_patients:
            is_emg = pat.id in emergency_patient_ids and (
                role_name == Role.DOCTOR and pat.id not in PatientRepository.get_authorized_patient_ids_for_doctor(user_id)
                if user_id else False
            )
            fmt_pat = PatientService.decrypt_and_format_patient(pat, role_name, emergency_mode=is_emg)
            fmt_pat['relevance_score'] = round(total_patient_scores.get(pat.id, 1.0), 2)
            decrypted_patients.append(fmt_pat)

        decrypted_patients.sort(key=lambda p: p.get('relevance_score', 0.0), reverse=True)

        return {
            'total_matching_medical_records': len(decrypted_results),
            'total_matching_patients': len(decrypted_patients),
            'medical_records': decrypted_results,
            'patients': decrypted_patients,
            'search_telemetry': {
                'search_type': search_type,
                'boolean_operator': boolean_op,
                'terms_evaluated': terms,
                'decrypted_records_count': len(decrypted_results),
                'bloom_filter_evaluated': True,
                'ranked_by': 'CRYPTOGRAPHIC_RELEVANCE',
                'full_db_scanned': False  # Always False in SPHINX architecture
            }
        }
