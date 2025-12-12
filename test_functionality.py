#!/usr/bin/env python3
"""
Simple functionality test for the zkLLM genomic privacy project.
Tests core components without requiring full package structure.
"""

import sys
import numpy as np
from loguru import logger

def test_tenseal_import():
    """Test that TenSEAL is available for FHE operations."""
    logger.info("Testing TenSEAL import...")
    try:
        import tenseal as ts
        logger.info(f"✓ TenSEAL version: {ts.__version__}")
        return True
    except ImportError as e:
        logger.error(f"✗ TenSEAL import failed: {e}")
        return False

def test_fhe_basic():
    """Test basic FHE encryption/decryption."""
    logger.info("\nTesting basic FHE operations...")
    try:
        import tenseal as ts

        # Create a TenSEAL context with CKKS scheme
        context = ts.context(
            ts.SCHEME_TYPE.CKKS,
            poly_modulus_degree=8192,
            coeff_mod_bit_sizes=[60, 40, 40, 60]
        )
        context.global_scale = 2**40
        context.generate_galois_keys()

        # Test data (simulated genomic SNP values)
        data = [0.0, 1.0, 2.0, 1.0, 0.0, 2.0, 1.0, 0.0]
        logger.info(f"Original data: {data}")

        # Encrypt
        encrypted = ts.ckks_vector(context, data)
        logger.info("✓ Data encrypted successfully")

        # Perform homomorphic operation (multiply by 0.5)
        encrypted_scaled = encrypted * 0.5
        logger.info("✓ Homomorphic multiplication performed")

        # Decrypt
        decrypted = encrypted_scaled.decrypt()
        expected = [x * 0.5 for x in data]

        logger.info(f"Decrypted result: {[round(x, 4) for x in decrypted]}")
        logger.info(f"Expected result: {expected}")

        # Check accuracy
        error = max(abs(d - e) for d, e in zip(decrypted, expected))
        logger.info(f"Max error: {error:.6f}")

        if error < 0.01:
            logger.info("✓ FHE test PASSED")
            return True
        else:
            logger.error("✗ FHE test FAILED - accuracy too low")
            return False

    except Exception as e:
        logger.error(f"✗ FHE test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_cryptography():
    """Test cryptographic primitives."""
    logger.info("\nTesting cryptographic primitives...")
    try:
        from Crypto.Hash import SHA256
        from Crypto.Cipher import AES
        from Crypto.Random import get_random_bytes

        # Test hashing
        data = b"genomic_data_sample"
        hash_obj = SHA256.new(data)
        digest = hash_obj.hexdigest()
        logger.info(f"SHA256 hash: {digest[:32]}...")
        logger.info("✓ Hashing works")

        # Test AES encryption
        key = get_random_bytes(16)
        cipher = AES.new(key, AES.MODE_EAX)
        ciphertext, tag = cipher.encrypt_and_digest(data)
        logger.info(f"AES encrypted: {len(ciphertext)} bytes")
        logger.info("✓ AES encryption works")

        return True
    except Exception as e:
        logger.error(f"✗ Cryptography test failed: {e}")
        return False

def test_numpy_operations():
    """Test numpy operations for genomic data."""
    logger.info("\nTesting NumPy operations...")
    try:
        # Simulated SNP array (samples x variants)
        snp_data = np.array([
            [0, 1, 2, 1, 0, 2, 1, 0],
            [1, 1, 2, 0, 1, 2, 0, 1],
            [2, 0, 1, 1, 2, 0, 1, 2],
        ], dtype=np.float64)

        logger.info(f"SNP array shape: {snp_data.shape}")
        logger.info(f"Sample data:\n{snp_data}")

        # Calculate allele frequencies
        allele_freq = snp_data.mean(axis=0) / 2.0
        logger.info(f"Allele frequencies: {allele_freq}")

        # Calculate correlation matrix
        correlation = np.corrcoef(snp_data)
        logger.info(f"Correlation matrix shape: {correlation.shape}")

        logger.info("✓ NumPy operations work")
        return True
    except Exception as e:
        logger.error(f"✗ NumPy test failed: {e}")
        return False

def test_synapse_client():
    """Test that synapseclient can be imported."""
    logger.info("\nTesting Synapse client import...")
    try:
        import synapseclient
        logger.info(f"✓ synapseclient version: {synapseclient.__version__}")
        logger.info("Note: Actual Synapse operations require authentication")
        return True
    except Exception as e:
        logger.error(f"✗ Synapse client test failed: {e}")
        return False

def test_all_dependencies():
    """Test all required dependencies."""
    logger.info("\nTesting all dependencies...")
    try:
        import numpy
        import pandas
        import requests
        import aiohttp
        import yaml
        import Bio

        logger.info(f"✓ numpy: {numpy.__version__}")
        logger.info(f"✓ pandas: {pandas.__version__}")
        logger.info(f"✓ requests: {requests.__version__}")
        logger.info(f"✓ aiohttp: {aiohttp.__version__}")
        logger.info(f"✓ biopython: {Bio.__version__}")

        return True
    except Exception as e:
        logger.error(f"✗ Dependency test failed: {e}")
        return False

def main():
    """Run all tests."""
    logger.info("="*60)
    logger.info("Testing zkLLM Genomic Privacy Project Functionality")
    logger.info("="*60)

    results = {}

    # Run tests
    results["dependencies"] = test_all_dependencies()
    results["tenseal_import"] = test_tenseal_import()
    results["fhe_basic"] = test_fhe_basic()
    results["cryptography"] = test_cryptography()
    results["numpy_operations"] = test_numpy_operations()
    results["synapse_client"] = test_synapse_client()

    # Summary
    logger.info("\n" + "="*60)
    logger.info("Test Summary")
    logger.info("="*60)

    all_passed = True
    for test_name, passed in results.items():
        status = "✓ PASSED" if passed else "✗ FAILED"
        logger.info(f"  {test_name}: {status}")
        if not passed:
            all_passed = False

    logger.info("="*60)

    if all_passed:
        logger.info("All tests completed successfully!")
        logger.info("\nThe core dependencies and FHE functionality are working.")
        logger.info("Note: Full pipeline tests require proper package structure.")
    else:
        logger.warning("Some tests failed. Check logs above.")

    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
