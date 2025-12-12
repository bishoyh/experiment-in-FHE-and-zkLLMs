#!/usr/bin/env python3
"""
Privacy-Preserving Genomic Data Sharing Demo

This script demonstrates the complete workflow for:
1. Creating/loading genomic data
2. Encrypting with Fully Homomorphic Encryption (FHE)
3. Storing on Synapse
4. Performing analysis with zkLLM proofs
5. Verifying computational integrity

Run with: python -m examples.demo
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from loguru import logger
import numpy as np

from src.pipeline import PrivacyPreservingGenomicPipeline, DemoRunner, PipelineConfig
from src.genomics import create_synthetic_genomic_data, GenomicDataset
from src.fhe import FHEContext, FHEOperations
from src.zkllm import ZKLLMProver, ZKLLMVerifier


def demo_fhe_only():
    """Demonstrate FHE encryption/decryption without Synapse."""
    logger.info("\n" + "="*60)
    logger.info("FHE-Only Demo")
    logger.info("="*60)
    
    # Create FHE context
    fhe = FHEContext(poly_modulus_degree=8192)
    keys = fhe.setup()
    
    logger.info(f"FHE context created (key hash: {keys.context_params})")
    
    # Create sample genomic data (SNP array)
    data = np.array([
        [0, 1, 2, 1, 0, 2, 1, 0],  # Sample 1
        [1, 1, 2, 0, 1, 2, 0, 1],  # Sample 2
        [2, 0, 1, 1, 2, 0, 1, 2],  # Sample 3
    ], dtype=np.float64)
    
    logger.info(f"Original data:\n{data}")
    
    # Encrypt
    encrypted = fhe.encrypt(data, data_type="snp_array")
    logger.info(f"Encrypted: {len(encrypted.ciphertext)} bytes")
    
    # Perform homomorphic operations
    ops = FHEOperations(fhe)
    
    # Scale by 0.5
    scaled = ops.multiply_plain(encrypted, 0.5)
    logger.info("Performed homomorphic scaling by 0.5")
    
    # Decrypt and verify
    decrypted = fhe.decrypt(scaled)
    expected = data * 0.5
    
    logger.info(f"Decrypted result:\n{decrypted}")
    logger.info(f"Expected:\n{expected}")
    
    # Check accuracy
    error = np.abs(decrypted - expected).max()
    logger.info(f"Max error: {error:.6f}")
    
    return error < 0.01


def demo_zkllm_only():
    """Demonstrate zkLLM proof generation and verification."""
    logger.info("\n" + "="*60)
    logger.info("zkLLM-Only Demo")
    logger.info("="*60)
    
    # Create prover and verifier
    prover = ZKLLMProver(security_parameter=128)
    verifier = ZKLLMVerifier(strict_mode=True)
    
    logger.info(f"Prover ID: {prover.prover_id}")
    
    # Simulate encrypted input/output
    encrypted_input = b"encrypted_genomic_data_" + os.urandom(32)
    encrypted_output = b"encrypted_analysis_result_" + os.urandom(32)
    
    # Generate proof
    proof = prover.generate_inference_proof(
        encrypted_input=encrypted_input,
        encrypted_output=encrypted_output,
        model_id="genomic_analyzer_v1",
        computation_metadata={
            "analysis": "disease_risk_prediction",
            "num_variants": 1000
        }
    )
    
    logger.info(f"Proof generated:")
    logger.info(f"  - Type: {proof.proof_type.value}")
    logger.info(f"  - Size: {len(proof.proof_data)} bytes")
    logger.info(f"  - Commitments: {len(proof.commitments)}")
    
    # Verify proof
    result = verifier.verify(proof)
    
    logger.info(f"\nVerification result:")
    logger.info(f"  - Valid: {result.is_valid}")
    logger.info(f"  - Time: {result.verification_time*1000:.2f}ms")
    logger.info(f"  - Details: {result.details}")
    
    return result.is_valid


def demo_genomic_parsing():
    """Demonstrate genomic data parsing and encoding."""
    logger.info("\n" + "="*60)
    logger.info("Genomic Data Parsing Demo")
    logger.info("="*60)
    
    # Create synthetic SNP array data
    snp_data = create_synthetic_genomic_data(
        data_type="snp_array",
        num_samples=10,
        num_features=100,
        seed=42
    )
    
    logger.info(f"SNP Array Data:")
    logger.info(f"  - Shape: {snp_data.numeric_data.shape}")
    logger.info(f"  - Samples: {snp_data.sample_ids[:3]}...")
    logger.info(f"  - SNPs: {snp_data.feature_names[:3]}...")
    logger.info(f"  - Sample data: {snp_data.numeric_data[0, :5]}")
    
    # Create synthetic expression data
    expr_data = create_synthetic_genomic_data(
        data_type="expression",
        num_samples=5,
        num_features=50,
        seed=42
    )
    
    logger.info(f"\nExpression Data:")
    logger.info(f"  - Shape: {expr_data.numeric_data.shape}")
    logger.info(f"  - Range: [{expr_data.numeric_data.min():.2f}, {expr_data.numeric_data.max():.2f}]")
    
    return True


def demo_full_pipeline():
    """Run the complete pipeline demo."""
    logger.info("\n" + "="*60)
    logger.info("Full Pipeline Demo (without Synapse)")
    logger.info("="*60)
    
    # Run the demo
    results = DemoRunner.run_full_demo(
        num_samples=100,
        num_features=500
    )
    
    logger.info(f"\nDemo Results Summary:")
    for key, value in results.items():
        logger.info(f"  {key}: {value}")
    
    return all([
        results.get("pipeline_initialized"),
        results.get("computation_performed"),
        results.get("proof_valid"),
        results.get("decryption_successful"),
        results.get("data_integrity")
    ])


def demo_synapse_workflow():
    """
    Demonstrate the Synapse workflow (requires authentication).
    
    To run this demo:
    1. Get a Synapse account at https://www.synapse.org
    2. Create a personal access token
    3. Set environment variables:
       export SYNAPSE_AUTH_TOKEN="your-token"
       export SYNAPSE_PROJECT_ID="syn12345678"
    """
    auth_token = os.environ.get("SYNAPSE_AUTH_TOKEN")
    project_id = os.environ.get("SYNAPSE_PROJECT_ID")
    
    if not auth_token or not project_id:
        logger.warning("Synapse credentials not set. Skipping Synapse demo.")
        logger.info("To run Synapse demo, set:")
        logger.info("  export SYNAPSE_AUTH_TOKEN='your-token'")
        logger.info("  export SYNAPSE_PROJECT_ID='syn...'")
        return None
    
    logger.info("\n" + "="*60)
    logger.info("Synapse Integration Demo")
    logger.info("="*60)
    
    # Create pipeline with Synapse
    pipeline = PrivacyPreservingGenomicPipeline(synapse_auth_token=auth_token)
    pipeline.initialize()
    
    # Generate data
    dataset = create_synthetic_genomic_data(
        data_type="snp_array",
        num_samples=50,
        num_features=200
    )
    
    # Upload encrypted data
    logger.info("Uploading encrypted data to Synapse...")
    entity = pipeline.encrypt_and_upload(
        genomic_data=dataset,
        synapse_project_id=project_id,
        filename="demo_encrypted_snps.bin"
    )
    
    logger.info(f"Uploaded to: {entity.upload_result.synapse_url}")
    
    # Perform analysis
    logger.info("Performing privacy-preserving analysis...")
    result = pipeline.analyze_with_zkllm(
        encrypted_entity_id=entity.entity_id,
        query="Analyze allele frequencies across samples",
        analysis_type="allele_frequency"
    )
    
    logger.info(f"Analysis complete:")
    logger.info(f"  - Proof valid: {result.verification_result.is_valid}")
    logger.info(f"  - Execution time: {result.execution_time:.2f}s")
    
    return result.verification_result.is_valid


def main():
    """Run all demos."""
    logger.info("="*60)
    logger.info("Privacy-Preserving Genomic Data Sharing")
    logger.info("Using zkLLM and Fully Homomorphic Encryption")
    logger.info("="*60)
    
    results = {}
    
    # Run individual demos
    results["fhe"] = demo_fhe_only()
    results["zkllm"] = demo_zkllm_only()
    results["parsing"] = demo_genomic_parsing()
    results["pipeline"] = demo_full_pipeline()
    
    # Optional Synapse demo
    synapse_result = demo_synapse_workflow()
    if synapse_result is not None:
        results["synapse"] = synapse_result
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("Demo Summary")
    logger.info("="*60)
    
    all_passed = True
    for demo_name, passed in results.items():
        status = "✓ PASSED" if passed else "✗ FAILED"
        logger.info(f"  {demo_name}: {status}")
        if not passed:
            all_passed = False
    
    logger.info("="*60)
    
    if all_passed:
        logger.info("All demos completed successfully!")
    else:
        logger.warning("Some demos failed. Check logs above.")
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
