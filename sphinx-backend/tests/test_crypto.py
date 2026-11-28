from app.crypto.aes_cipher import AESCipher
from app.crypto.hmac_indexer import HMACSearchIndexer
from app.crypto.bloom_filter import BloomFilter
import pytest
import base64


def test_aes_encryption_decryption(app):
    with app.app_context():
        plaintext = "Patient suffers from Type 2 Diabetes Mellitus"

        ciphertext1 = AESCipher.encrypt(plaintext)
        ciphertext2 = AESCipher.encrypt(plaintext)

        # Semantic security test: identical plaintext must yield different ciphertexts due to random nonces
        assert ciphertext1 != ciphertext2

        # Roundtrip decryption
        decrypted1 = AESCipher.decrypt(ciphertext1)
        decrypted2 = AESCipher.decrypt(ciphertext2)

        assert decrypted1 == plaintext
        assert decrypted2 == plaintext


def test_aes_tamper_detection(app):
    """
    AES-256-GCM authentication tag verification:
    Tampering with a single bit in the ciphertext or tag must cause decryption to fail.
    """
    with app.app_context():
        plaintext = "Critical confidential clinical data"
        ciphertext = AESCipher.encrypt(plaintext)

        # Decode base64 payload: nonce (12 bytes) || ciphertext || tag (16 bytes)
        raw = bytearray(base64.b64decode(ciphertext))
        # Tamper with the last byte (part of authentication tag)
        raw[-1] ^= 0xFF
        tampered_ciphertext = base64.b64encode(raw).decode('utf-8')

        with pytest.raises(ValueError, match="Decryption failed"):
            AESCipher.decrypt(tampered_ciphertext)


def test_bloom_filter_membership_and_pruning():
    """
    Verifies BloomFilter:
      - 0% false negatives (all inserted items return True)
      - Non-inserted items return False with high probability
      - Serialization / Deserialization round-trip
      - Case-insensitive / whitespace-normalized hashing
    """
    bf = BloomFilter(size_bits=1024, num_hashes=5)

    keywords = ["diabetes", "hypertension", "asthma", "penicillin", "dr_smith"]
    bf.add_all(keywords)

    # All inserted items must be reported as present (zero false negatives)
    for kw in keywords:
        assert bf.contains(kw) is True
        assert kw in bf

    # Case insensitivity test
    assert bf.contains("  DIABETES  ") is True
    assert bf.contains("Asthma") is True

    # Non-inserted items should generally return False
    absent_keywords = ["oncology", "chemotherapy", "cardiac_arrest", "ibuprofen", "fracture"]
    false_positives = [kw for kw in absent_keywords if bf.contains(kw)]
    # With 1024 bits and 5 items, false positive rate is < 0.1%
    assert len(false_positives) == 0

    # Serialization roundtrip test
    b64_str = bf.to_base64()
    assert isinstance(b64_str, str)
    recovered_bf = BloomFilter.from_base64(b64_str, size_bits=1024, num_hashes=5)

    for kw in keywords:
        assert recovered_bf.contains(kw) is True
    assert recovered_bf.contains("oncology") is False


def test_hmac_search_indexing(app):
    with app.app_context():
        disease = "Diabetes Mellitus"

        # Exact token generation
        exact_token = HMACSearchIndexer.generate_exact_token('disease', disease)
        assert exact_token is not None
        assert len(exact_token) == 64  # SHA-256 hex string

        # Deterministic HMAC exact match
        exact_token_again = HMACSearchIndexer.generate_exact_token('disease', disease)
        assert exact_token == exact_token_again

        # Case and whitespace normalization test
        exact_token_normalized = HMACSearchIndexer.generate_exact_token('disease', "  diabetes   mellitus  ")
        assert exact_token == exact_token_normalized

        # Substring n-gram tokens test
        ngrams = HMACSearchIndexer.generate_ngram_tokens('disease', "Diab")
        assert len(ngrams) > 0
