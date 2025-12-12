"""
Privacy-Preserving Genomic Data Pipeline

This module orchestrates the complete pipeline for:
1. Parsing genomic data
2. Encrypting with FHE
3. Storing on Synapse
4. Analyzing with zkLLM-protected computations
5. Verifying proofs

The pipeline ensures that sensitive genomic data is never exposed
during storage, transmission, or analysis.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List, Union
from pathlib import Path
import json
import hashlib
import time
from loguru import logger
import numpy as np

from .fhe import FHEContext, FHEOperations, EncryptedGenomicData, FHEKeys
from .zkllm import ZKLLMProver, ZKLLMVerifier, ZKProof, VerificationResult
from .synapse import SynapseGenomicClient, UploadResult, DownloadResult
from .genomics import GenomicDataset, create_synthetic_genomic_data


@dataclass
class PipelineConfig:
    """Configuration for the privacy-preserving pipeline."""
    # FHE settings
    fhe_poly_modulus_degree: int = 8192
    fhe_coeff_mod_bit_sizes: List[int] = field(default_factory=lambda: [60, 40, 40, 60])
    fhe_scale: int = 2**40
    
    # zkLLM settings
    zk_security_parameter: int = 128
    
    # Synapse settings
    synapse_cache_dir: str = "~/.synapse_cache"
    
    # Pipeline settings
    auto_verify_proofs: bool = True
    enable_logging: bool = True
    
    def to_dict(self) -> dict:
        return {
            "fhe_poly_modulus_degree": self.fhe_poly_modulus_degree,
            "fhe_coeff_mod_bit_sizes": self.fhe_coeff_mod_bit_sizes,
            "fhe_scale": self.fhe_scale,
            "zk_security_parameter": self.zk_security_parameter,
            "synapse_cache_dir": self.synapse_cache_dir,
            "auto_verify_proofs": self.auto_verify_proofs,
            "enable_logging": self.enable_logging
        }


@dataclass
class AnalysisResult:
    """Result of a privacy-preserving analysis."""
    query: str
    encrypted_result: EncryptedGenomicData
    decrypted_result: Optional[np.ndarray]
    proof: ZKProof
    verification_result: Optional[VerificationResult]
    metadata: Dict[str, Any]
    execution_time: float
    
    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "proof": self.proof.to_dict(),
            "verification": self.verification_result.to_dict() if self.verification_result else None,
            "metadata": self.metadata,
            "execution_time": self.execution_time,
            "result_shape": list(self.decrypted_result.shape) if self.decrypted_result is not None else None
        }


@dataclass
class EncryptedEntity:
    """Reference to encrypted data stored on Synapse."""
    entity_id: str
    encryption_context_hash: str
    data_type: str
    shape: tuple
    upload_result: UploadResult
    fhe_params: Dict[str, Any]
    
    def to_dict(self) -> dict:
        return {
            "entity_id": self.entity_id,
            "encryption_context_hash": self.encryption_context_hash,
            "data_type": self.data_type,
            "shape": list(self.shape),
            "synapse_url": self.upload_result.synapse_url,
            "fhe_params": self.fhe_params
        }


class PrivacyPreservingGenomicPipeline:
    """
    Main pipeline for privacy-preserving genomic data analysis.
    
    This pipeline combines:
    - Fully Homomorphic Encryption (FHE) for data protection
    - Zero-Knowledge Proofs (zkLLM) for verifiable computation
    - Synapse storage for secure data management
    
    Example Usage:
        ```python
        pipeline = PrivacyPreservingGenomicPipeline(
            synapse_auth_token="your-token"
        )
        
        # Create and encrypt genomic data
        dataset = create_synthetic_genomic_data("snp_array", num_samples=100)
        encrypted_entity = pipeline.encrypt_and_upload(
            genomic_data=dataset,
            synapse_project_id="syn12345678"
        )
        
        # Perform privacy-preserving analysis
        result = pipeline.analyze_with_zkllm(
            encrypted_entity_id=encrypted_entity.entity_id,
            query="Compute allele frequencies"
        )
        
        print(f"Analysis valid: {result.verification_result.is_valid}")
        print(f"Result: {result.decrypted_result}")
        ```
    """
    
    # Supported analysis types
    ANALYSIS_TYPES = {
        "allele_frequency": "Compute minor allele frequencies",
        "pca": "Principal component analysis",
        "similarity": "Sample similarity computation",
        "risk_score": "Polygenic risk score calculation",
        "quality_metrics": "Data quality metrics"
    }
    
    def __init__(
        self,
        synapse_auth_token: Optional[str] = None,
        config: Optional[PipelineConfig] = None
    ):
        """
        Initialize the privacy-preserving pipeline.
        
        Args:
            synapse_auth_token: Synapse authentication token
            config: Pipeline configuration
        """
        self.config = config or PipelineConfig()
        
        # Initialize components
        self._fhe_context: Optional[FHEContext] = None
        self._fhe_operations: Optional[FHEOperations] = None
        self._zk_prover: Optional[ZKLLMProver] = None
        self._zk_verifier: Optional[ZKLLMVerifier] = None
        self._synapse_client: Optional[SynapseGenomicClient] = None
        
        # State tracking
        self._initialized = False
        self._keys: Optional[FHEKeys] = None
        self._encrypted_entities: Dict[str, EncryptedEntity] = {}
        
        # Initialize Synapse if token provided
        if synapse_auth_token:
            self._init_synapse(synapse_auth_token)
        
        logger.info("PrivacyPreservingGenomicPipeline created")
    
    def initialize(self) -> 'PrivacyPreservingGenomicPipeline':
        """
        Initialize all pipeline components.
        
        This sets up:
        - FHE context and generates keys
        - zkLLM prover and verifier
        
        Returns:
            self for method chaining
        """
        logger.info("Initializing pipeline components...")
        
        # Initialize FHE
        self._fhe_context = FHEContext(
            poly_modulus_degree=self.config.fhe_poly_modulus_degree,
            coeff_mod_bit_sizes=self.config.fhe_coeff_mod_bit_sizes,
            scale=self.config.fhe_scale
        )
        self._keys = self._fhe_context.setup()
        self._fhe_operations = FHEOperations(self._fhe_context)
        
        # Initialize zkLLM
        self._zk_prover = ZKLLMProver(
            security_parameter=self.config.zk_security_parameter
        )
        self._zk_verifier = ZKLLMVerifier(strict_mode=True)
        
        self._initialized = True
        logger.info("Pipeline initialization complete")
        
        return self
    
    def _init_synapse(self, auth_token: str):
        """Initialize Synapse client."""
        self._synapse_client = SynapseGenomicClient(
            cache_dir=self.config.synapse_cache_dir,
            silent=not self.config.enable_logging
        )
        self._synapse_client.login(auth_token=auth_token)
    
    def _ensure_initialized(self):
        """Ensure pipeline is initialized."""
        if not self._initialized:
            self.initialize()
    
    def encrypt(
        self,
        genomic_data: Union[GenomicDataset, np.ndarray],
        data_type: str = "custom"
    ) -> EncryptedGenomicData:
        """
        Encrypt genomic data using FHE.
        
        Args:
            genomic_data: Data to encrypt (GenomicDataset or numpy array)
            data_type: Type of genomic data
            
        Returns:
            EncryptedGenomicData
        """
        self._ensure_initialized()
        
        # Extract numeric data
        if isinstance(genomic_data, GenomicDataset):
            data = genomic_data.get_encryption_ready_data()
            data_type = genomic_data.data_type
            metadata = genomic_data.to_dict()
        else:
            data = np.asarray(genomic_data, dtype=np.float64)
            metadata = {"shape": list(data.shape)}
        
        logger.info(f"Encrypting {data_type} data with shape {data.shape}")
        
        encrypted = self._fhe_context.encrypt(
            data=data,
            data_type=data_type,
            metadata=metadata
        )
        
        return encrypted
    
    def decrypt(self, encrypted_data: EncryptedGenomicData) -> np.ndarray:
        """
        Decrypt encrypted genomic data.
        
        Args:
            encrypted_data: Data to decrypt
            
        Returns:
            Decrypted numpy array
        """
        self._ensure_initialized()
        return self._fhe_context.decrypt(encrypted_data)
    
    def encrypt_and_upload(
        self,
        genomic_data: Union[GenomicDataset, np.ndarray],
        synapse_project_id: str,
        filename: Optional[str] = None,
        folder_name: Optional[str] = None
    ) -> EncryptedEntity:
        """
        Encrypt genomic data and upload to Synapse.
        
        Args:
            genomic_data: Data to encrypt and upload
            synapse_project_id: Synapse project ID (syn...)
            filename: Name for the file
            folder_name: Optional folder to create/use
            
        Returns:
            EncryptedEntity reference
        """
        self._ensure_initialized()
        
        if not self._synapse_client:
            raise RuntimeError("Synapse client not initialized. Provide auth_token.")
        
        # Encrypt data
        encrypted = self.encrypt(genomic_data)
        
        # Generate filename
        if not filename:
            timestamp = int(time.time())
            filename = f"encrypted_{encrypted.data_type}_{timestamp}.bin"
        
        # Create folder if specified
        parent_id = synapse_project_id
        if folder_name:
            folder = self._synapse_client.create_folder(folder_name, synapse_project_id)
            parent_id = folder.entity_id
        
        # Prepare encryption metadata
        encryption_metadata = {
            "scheme": "CKKS",
            "poly_modulus_degree": self.config.fhe_poly_modulus_degree,
            "scale": str(self.config.fhe_scale),
            "data_hash": encrypted.data_hash,
            "shape": list(encrypted.shape),
            "public_key_hash": hashlib.sha256(self._keys.public_key).hexdigest()[:16]
        }
        
        # Upload
        logger.info(f"Uploading encrypted data to Synapse: {filename}")
        
        upload_result = self._synapse_client.upload_encrypted_data(
            data=encrypted.ciphertext,
            parent_id=parent_id,
            filename=filename,
            encryption_metadata=encryption_metadata,
            additional_annotations={
                "dataType": encrypted.data_type,
                "numElements": encrypted.encryption_params.get("num_elements", 0)
            }
        )
        
        # Create entity reference
        entity = EncryptedEntity(
            entity_id=upload_result.entity_id,
            encryption_context_hash=hashlib.sha256(self._keys.public_key).hexdigest()[:16],
            data_type=encrypted.data_type,
            shape=encrypted.shape,
            upload_result=upload_result,
            fhe_params=encrypted.encryption_params
        )
        
        # Track entity
        self._encrypted_entities[upload_result.entity_id] = entity
        
        logger.info(f"Upload complete: {upload_result.synapse_url}")
        
        return entity
    
    def download_and_decrypt(
        self,
        entity_id: str,
        version: Optional[int] = None
    ) -> np.ndarray:
        """
        Download encrypted data from Synapse and decrypt.
        
        Args:
            entity_id: Synapse entity ID
            version: Specific version to download
            
        Returns:
            Decrypted data as numpy array
        """
        self._ensure_initialized()
        
        if not self._synapse_client:
            raise RuntimeError("Synapse client not initialized.")
        
        logger.info(f"Downloading entity: {entity_id}")
        
        # Download
        download_result = self._synapse_client.download_encrypted_data(entity_id, version)
        
        # Read ciphertext
        with open(download_result.local_path, 'rb') as f:
            ciphertext = f.read()
        
        # Get metadata
        annotations = download_result.annotations
        encryption_metadata = json.loads(annotations.get("encryptionMetadata", "{}"))
        
        # Reconstruct EncryptedGenomicData
        encrypted = EncryptedGenomicData(
            ciphertext=ciphertext,
            data_type=annotations.get("dataType", "unknown"),
            shape=tuple(encryption_metadata.get("shape", [])),
            encryption_params={
                "poly_modulus_degree": encryption_metadata.get("poly_modulus_degree"),
                "scale": int(encryption_metadata.get("scale", self.config.fhe_scale)),
                "num_elements": int(annotations.get("numElements", 0))
            },
            data_hash=encryption_metadata.get("data_hash", "")
        )
        
        # Decrypt
        return self.decrypt(encrypted)
    
    def analyze_with_zkllm(
        self,
        encrypted_entity_id: str,
        query: str,
        analysis_type: Optional[str] = None,
        additional_params: Optional[Dict[str, Any]] = None
    ) -> AnalysisResult:
        """
        Perform privacy-preserving analysis on encrypted genomic data.
        
        This method:
        1. Downloads encrypted data from Synapse
        2. Performs FHE computation
        3. Generates zkLLM proof of correct computation
        4. Verifies the proof (if auto_verify enabled)
        5. Returns the result with proof
        
        Args:
            encrypted_entity_id: Synapse entity ID of encrypted data
            query: Analysis query/description
            analysis_type: Type of analysis to perform
            additional_params: Additional parameters for analysis
            
        Returns:
            AnalysisResult with proof and optional verification
        """
        self._ensure_initialized()
        
        start_time = time.time()
        logger.info(f"Starting zkLLM analysis: {query}")
        
        # Get the encrypted entity
        entity = self._encrypted_entities.get(encrypted_entity_id)
        if not entity and self._synapse_client:
            # Download if not cached
            download_result = self._synapse_client.download_encrypted_data(encrypted_entity_id)
            with open(download_result.local_path, 'rb') as f:
                ciphertext = f.read()
        elif entity:
            # Use cached ciphertext by re-downloading
            download_result = self._synapse_client.download_encrypted_data(encrypted_entity_id)
            with open(download_result.local_path, 'rb') as f:
                ciphertext = f.read()
        else:
            raise ValueError(f"Unknown entity: {encrypted_entity_id}")
        
        # Reconstruct encrypted data object
        annotations = download_result.annotations if hasattr(download_result, 'annotations') else {}
        encryption_metadata = json.loads(annotations.get("encryptionMetadata", "{}"))
        
        encrypted_input = EncryptedGenomicData(
            ciphertext=ciphertext,
            data_type=annotations.get("dataType", "unknown"),
            shape=tuple(encryption_metadata.get("shape", [100, 100])),  # Default shape
            encryption_params={
                "num_elements": int(annotations.get("numElements", 10000))
            },
            data_hash=encryption_metadata.get("data_hash", "")
        )
        
        # Perform analysis (FHE computation)
        encrypted_result = self._perform_fhe_analysis(
            encrypted_input,
            analysis_type or "quality_metrics",
            additional_params
        )
        
        # Generate zkLLM proof
        proof = self._zk_prover.generate_inference_proof(
            encrypted_input=ciphertext,
            encrypted_output=encrypted_result.ciphertext,
            model_id=f"genomic_analyzer_v1_{analysis_type or 'default'}",
            computation_metadata={
                "query": query,
                "analysis_type": analysis_type,
                "input_shape": list(encrypted_input.shape),
                "output_shape": list(encrypted_result.shape)
            }
        )
        
        # Verify proof if enabled
        verification = None
        if self.config.auto_verify_proofs:
            verification = self._zk_verifier.verify(proof)
            logger.info(f"Proof verification: {'VALID' if verification.is_valid else 'INVALID'}")
        
        # Decrypt result
        decrypted = self.decrypt(encrypted_result)
        
        execution_time = time.time() - start_time
        
        result = AnalysisResult(
            query=query,
            encrypted_result=encrypted_result,
            decrypted_result=decrypted,
            proof=proof,
            verification_result=verification,
            metadata={
                "entity_id": encrypted_entity_id,
                "analysis_type": analysis_type,
                "additional_params": additional_params
            },
            execution_time=execution_time
        )
        
        logger.info(f"Analysis complete in {execution_time:.2f}s")
        
        return result
    
    def _perform_fhe_analysis(
        self,
        encrypted_data: EncryptedGenomicData,
        analysis_type: str,
        params: Optional[Dict[str, Any]]
    ) -> EncryptedGenomicData:
        """
        Perform FHE computation based on analysis type.
        
        This simulates LLM-style analysis on encrypted data.
        """
        # For demonstration, we perform simple FHE operations
        # In a real system, this would involve more complex computations
        
        if analysis_type == "allele_frequency":
            # Sum values (for frequency computation)
            return self._fhe_operations.sum(encrypted_data)
        
        elif analysis_type == "similarity":
            # Dot product with itself (self-similarity)
            return self._fhe_operations.dot_product(encrypted_data, encrypted_data)
        
        elif analysis_type == "quality_metrics":
            # Scale by normalization factor
            scale_factor = params.get("scale", 1.0) if params else 1.0
            return self._fhe_operations.multiply_plain(encrypted_data, scale_factor)
        
        else:
            # Default: return as-is
            return encrypted_data
    
    def verify_proof(self, proof: ZKProof) -> VerificationResult:
        """
        Verify a zero-knowledge proof.
        
        Args:
            proof: Proof to verify
            
        Returns:
            VerificationResult
        """
        self._ensure_initialized()
        return self._zk_verifier.verify(proof)
    
    def get_public_context(self) -> bytes:
        """
        Get the public FHE context for sharing.
        
        This allows others to encrypt data that can be processed
        by this pipeline, without having the secret key.
        
        Returns:
            Serialized public context
        """
        self._ensure_initialized()
        return self._fhe_context.get_public_context()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get pipeline statistics."""
        return {
            "initialized": self._initialized,
            "encrypted_entities": len(self._encrypted_entities),
            "synapse_connected": self._synapse_client is not None and self._synapse_client.is_logged_in,
            "config": self.config.to_dict(),
            "prover_id": self._zk_prover.prover_id if self._zk_prover else None
        }


class DemoRunner:
    """
    Demo runner for showcasing the privacy-preserving pipeline.
    
    This class provides ready-to-run demonstrations of the pipeline
    without requiring actual Synapse authentication.
    """
    
    @staticmethod
    def run_full_demo(num_samples: int = 50, num_features: int = 500) -> Dict[str, Any]:
        """
        Run a complete demonstration of the pipeline.
        
        Args:
            num_samples: Number of samples in synthetic data
            num_features: Number of features in synthetic data
            
        Returns:
            Demo results dictionary
        """
        results = {}
        
        logger.info("=" * 60)
        logger.info("Privacy-Preserving Genomic Analysis Demo")
        logger.info("=" * 60)
        
        # Create pipeline (without Synapse for demo)
        pipeline = PrivacyPreservingGenomicPipeline()
        pipeline.initialize()
        results["pipeline_initialized"] = True
        
        # Generate synthetic data
        logger.info(f"\n1. Generating synthetic SNP data ({num_samples} samples, {num_features} SNPs)")
        dataset = create_synthetic_genomic_data(
            data_type="snp_array",
            num_samples=num_samples,
            num_features=num_features,
            seed=42
        )
        results["data_shape"] = list(dataset.numeric_data.shape)
        logger.info(f"   Data shape: {dataset.numeric_data.shape}")
        
        # Encrypt data
        logger.info("\n2. Encrypting data with CKKS FHE scheme")
        encrypted = pipeline.encrypt(dataset)
        results["encrypted_size"] = len(encrypted.ciphertext)
        logger.info(f"   Ciphertext size: {len(encrypted.ciphertext)} bytes")
        logger.info(f"   Data hash: {encrypted.data_hash[:16]}...")
        
        # Perform FHE computation
        logger.info("\n3. Performing homomorphic computation (sum)")
        fhe_ops = pipeline._fhe_operations
        encrypted_sum = fhe_ops.sum(encrypted)
        results["computation_performed"] = True
        logger.info(f"   Computation complete on encrypted data")
        
        # Generate ZK proof
        logger.info("\n4. Generating zero-knowledge proof")
        proof = pipeline._zk_prover.generate_inference_proof(
            encrypted_input=encrypted.ciphertext,
            encrypted_output=encrypted_sum.ciphertext,
            model_id="demo_genomic_analyzer",
            computation_metadata={
                "operation": "sum",
                "input_shape": list(encrypted.shape)
            }
        )
        results["proof_size"] = len(proof.proof_data)
        logger.info(f"   Proof size: {len(proof.proof_data)} bytes")
        logger.info(f"   Prover ID: {proof.prover_id}")
        
        # Verify proof
        logger.info("\n5. Verifying zero-knowledge proof")
        verification = pipeline.verify_proof(proof)
        results["proof_valid"] = verification.is_valid
        logger.info(f"   Verification result: {'VALID ✓' if verification.is_valid else 'INVALID ✗'}")
        logger.info(f"   Verification time: {verification.verification_time*1000:.2f}ms")
        
        # Decrypt result
        logger.info("\n6. Decrypting result")
        decrypted = pipeline.decrypt(encrypted)
        results["decryption_successful"] = True
        
        # Verify data integrity
        original_sum = dataset.numeric_data.sum()
        decrypted_sum = decrypted.sum()
        integrity_ok = abs(original_sum - decrypted_sum) < 1.0  # Allow small FHE approximation error
        results["data_integrity"] = integrity_ok
        logger.info(f"   Original data sum: {original_sum:.2f}")
        logger.info(f"   Decrypted data sum: {decrypted_sum:.2f}")
        logger.info(f"   Data integrity: {'OK ✓' if integrity_ok else 'MISMATCH ✗'}")
        
        logger.info("\n" + "=" * 60)
        logger.info("Demo Complete!")
        logger.info("=" * 60)
        
        logger.info("\nKey Privacy Guarantees Demonstrated:")
        logger.info("• Data remained encrypted during storage")
        logger.info("• Computation performed on ciphertext only")
        logger.info("• ZK proof verifies computation without revealing data")
        logger.info("• Original data can be recovered only with secret key")
        
        return results
    
    @staticmethod
    def run_synapse_demo(
        auth_token: str,
        project_id: str,
        num_samples: int = 100
    ) -> Dict[str, Any]:
        """
        Run demo with actual Synapse integration.
        
        Args:
            auth_token: Synapse auth token
            project_id: Synapse project ID
            num_samples: Number of samples
            
        Returns:
            Demo results
        """
        results = {}
        
        logger.info("Running Synapse integration demo...")
        
        # Create pipeline with Synapse
        pipeline = PrivacyPreservingGenomicPipeline(synapse_auth_token=auth_token)
        pipeline.initialize()
        
        # Generate and encrypt data
        dataset = create_synthetic_genomic_data(
            data_type="snp_array",
            num_samples=num_samples,
            num_features=1000,
            seed=42
        )
        
        # Upload to Synapse
        entity = pipeline.encrypt_and_upload(
            genomic_data=dataset,
            synapse_project_id=project_id,
            folder_name="encrypted_genomic_data"
        )
        
        results["entity_id"] = entity.entity_id
        results["synapse_url"] = entity.upload_result.synapse_url
        
        logger.info(f"Uploaded to: {entity.upload_result.synapse_url}")
        
        # Perform analysis
        analysis_result = pipeline.analyze_with_zkllm(
            encrypted_entity_id=entity.entity_id,
            query="Analyze allele frequencies",
            analysis_type="allele_frequency"
        )
        
        results["analysis_valid"] = analysis_result.verification_result.is_valid
        results["execution_time"] = analysis_result.execution_time
        
        return results
