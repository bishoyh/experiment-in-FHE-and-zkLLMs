"""
Fully Homomorphic Encryption (FHE) Module for Genomic Data

This module implements FHE encryption/decryption using the CKKS scheme
for approximate arithmetic on encrypted genomic data.

The CKKS scheme is particularly suitable for genomic data because:
1. Supports floating-point arithmetic (gene expression levels, frequencies)
2. Efficient for vector operations (SNP arrays, sequences)
3. Post-quantum secure (based on Ring Learning With Errors)
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple, Union
import numpy as np
import hashlib
import json
import base64
from loguru import logger

try:
    import tenseal as ts
    TENSEAL_AVAILABLE = True
except ImportError:
    TENSEAL_AVAILABLE = False
    logger.warning("TenSEAL not available. Using simulated FHE for demonstration.")


@dataclass
class FHEKeys:
    """Container for FHE key material."""
    public_key: bytes
    secret_key: bytes
    relin_keys: bytes
    galois_keys: Optional[bytes] = None
    context_params: dict = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Serialize keys to dictionary (excluding secret key for safety)."""
        return {
            "public_key_hash": hashlib.sha256(self.public_key).hexdigest()[:16],
            "context_params": self.context_params,
            "has_galois_keys": self.galois_keys is not None
        }


@dataclass 
class EncryptedGenomicData:
    """Container for encrypted genomic data with metadata."""
    ciphertext: bytes
    data_type: str  # 'snp_array', 'expression', 'sequence', 'custom'
    shape: Tuple[int, ...]
    encryption_params: dict
    data_hash: str  # Hash of original data for integrity verification
    metadata: dict = field(default_factory=dict)
    
    def to_json(self) -> str:
        """Serialize to JSON-safe format."""
        return json.dumps({
            "ciphertext": base64.b64encode(self.ciphertext).decode('utf-8'),
            "data_type": self.data_type,
            "shape": self.shape,
            "encryption_params": self.encryption_params,
            "data_hash": self.data_hash,
            "metadata": self.metadata
        })
    
    @classmethod
    def from_json(cls, json_str: str) -> 'EncryptedGenomicData':
        """Deserialize from JSON."""
        data = json.loads(json_str)
        return cls(
            ciphertext=base64.b64decode(data["ciphertext"]),
            data_type=data["data_type"],
            shape=tuple(data["shape"]),
            encryption_params=data["encryption_params"],
            data_hash=data["data_hash"],
            metadata=data.get("metadata", {})
        )


class FHEContext:
    """
    FHE Context Manager using CKKS scheme.
    
    Manages encryption parameters, key generation, and provides
    encryption/decryption operations for genomic data.
    """
    
    # Default CKKS parameters for genomic data
    DEFAULT_POLY_MODULUS_DEGREE = 8192  # Security level ~128 bits
    DEFAULT_COEFF_MOD_BIT_SIZES = [60, 40, 40, 60]  # Coefficient modulus chain
    DEFAULT_SCALE = 2**40  # Precision scale
    
    def __init__(
        self,
        poly_modulus_degree: int = DEFAULT_POLY_MODULUS_DEGREE,
        coeff_mod_bit_sizes: Optional[List[int]] = None,
        scale: Optional[int] = None,
        generate_galois_keys: bool = True
    ):
        """
        Initialize FHE context with CKKS parameters.
        
        Args:
            poly_modulus_degree: Polynomial modulus degree (power of 2)
            coeff_mod_bit_sizes: Bit sizes for coefficient modulus chain
            scale: Encoding scale for CKKS
            generate_galois_keys: Whether to generate Galois keys for rotations
        """
        self.poly_modulus_degree = poly_modulus_degree
        self.coeff_mod_bit_sizes = coeff_mod_bit_sizes or self.DEFAULT_COEFF_MOD_BIT_SIZES
        self.scale = scale or self.DEFAULT_SCALE
        self.generate_galois_keys = generate_galois_keys
        
        self._context = None
        self._keys: Optional[FHEKeys] = None
        self._initialized = False
        
        logger.info(f"FHE Context initialized with poly_modulus_degree={poly_modulus_degree}")
    
    def setup(self) -> FHEKeys:
        """
        Generate encryption keys and setup the context.
        
        Returns:
            FHEKeys containing all key material
        """
        if TENSEAL_AVAILABLE:
            return self._setup_tenseal()
        else:
            return self._setup_simulated()
    
    def _setup_tenseal(self) -> FHEKeys:
        """Setup using TenSEAL library."""
        # Create TenSEAL context with CKKS scheme
        self._context = ts.context(
            ts.SCHEME_TYPE.CKKS,
            poly_modulus_degree=self.poly_modulus_degree,
            coeff_mod_bit_sizes=self.coeff_mod_bit_sizes
        )
        
        # Generate keys
        self._context.generate_galois_keys() if self.generate_galois_keys else None
        self._context.global_scale = self.scale
        
        # Serialize context (contains public key info)
        public_context = self._context.serialize(
            save_public_key=True,
            save_secret_key=False,
            save_galois_keys=self.generate_galois_keys,
            save_relin_keys=True
        )
        
        # Serialize secret key separately
        secret_context = self._context.serialize(
            save_public_key=False,
            save_secret_key=True,
            save_galois_keys=False,
            save_relin_keys=False
        )
        
        self._keys = FHEKeys(
            public_key=public_context,
            secret_key=secret_context,
            relin_keys=public_context,  # Included in context
            galois_keys=public_context if self.generate_galois_keys else None,
            context_params={
                "poly_modulus_degree": self.poly_modulus_degree,
                "coeff_mod_bit_sizes": self.coeff_mod_bit_sizes,
                "scale": self.scale
            }
        )
        
        self._initialized = True
        logger.info("TenSEAL FHE context setup complete")
        return self._keys
    
    def _setup_simulated(self) -> FHEKeys:
        """Setup simulated FHE for demonstration when TenSEAL unavailable."""
        import os
        
        # Generate random keys for simulation
        public_key = os.urandom(32)
        secret_key = os.urandom(32)
        relin_keys = os.urandom(32)
        galois_keys = os.urandom(32) if self.generate_galois_keys else None
        
        self._keys = FHEKeys(
            public_key=public_key,
            secret_key=secret_key,
            relin_keys=relin_keys,
            galois_keys=galois_keys,
            context_params={
                "poly_modulus_degree": self.poly_modulus_degree,
                "coeff_mod_bit_sizes": self.coeff_mod_bit_sizes,
                "scale": self.scale,
                "simulated": True
            }
        )
        
        self._initialized = True
        logger.warning("Using SIMULATED FHE (not cryptographically secure)")
        return self._keys
    
    def encrypt(
        self,
        data: np.ndarray,
        data_type: str = "custom",
        metadata: Optional[dict] = None
    ) -> EncryptedGenomicData:
        """
        Encrypt genomic data using CKKS scheme.
        
        Args:
            data: NumPy array of genomic data (float64)
            data_type: Type of genomic data ('snp_array', 'expression', 'sequence', 'custom')
            metadata: Additional metadata to store with encrypted data
            
        Returns:
            EncryptedGenomicData containing ciphertext and metadata
        """
        if not self._initialized:
            raise RuntimeError("FHE context not initialized. Call setup() first.")
        
        # Ensure data is float64
        data = np.asarray(data, dtype=np.float64)
        original_shape = data.shape
        flat_data = data.flatten().tolist()
        
        # Compute hash of original data
        data_hash = hashlib.sha256(data.tobytes()).hexdigest()
        
        if TENSEAL_AVAILABLE and self._context is not None:
            ciphertext = self._encrypt_tenseal(flat_data)
        else:
            ciphertext = self._encrypt_simulated(flat_data)
        
        return EncryptedGenomicData(
            ciphertext=ciphertext,
            data_type=data_type,
            shape=original_shape,
            encryption_params={
                "poly_modulus_degree": self.poly_modulus_degree,
                "scale": self.scale,
                "num_elements": len(flat_data)
            },
            data_hash=data_hash,
            metadata=metadata or {}
        )
    
    def _encrypt_tenseal(self, data: List[float]) -> bytes:
        """Encrypt using TenSEAL."""
        encrypted_vector = ts.ckks_vector(self._context, data)
        return encrypted_vector.serialize()
    
    def _encrypt_simulated(self, data: List[float]) -> bytes:
        """Simulated encryption (XOR with key-derived pad)."""
        # This is NOT real encryption - just for demonstration
        import struct
        
        # Create deterministic pad from secret key
        key_hash = hashlib.sha256(self._keys.secret_key).digest()
        
        # Pack floats and XOR with extended key
        packed = b''.join(struct.pack('d', x) for x in data)
        extended_key = (key_hash * ((len(packed) // len(key_hash)) + 1))[:len(packed)]
        
        encrypted = bytes(a ^ b for a, b in zip(packed, extended_key))
        return encrypted
    
    def decrypt(self, encrypted_data: EncryptedGenomicData) -> np.ndarray:
        """
        Decrypt encrypted genomic data.
        
        Args:
            encrypted_data: EncryptedGenomicData to decrypt
            
        Returns:
            Decrypted data as NumPy array with original shape
        """
        if not self._initialized:
            raise RuntimeError("FHE context not initialized. Call setup() first.")
        
        if TENSEAL_AVAILABLE and self._context is not None:
            flat_data = self._decrypt_tenseal(encrypted_data.ciphertext)
        else:
            flat_data = self._decrypt_simulated(
                encrypted_data.ciphertext,
                encrypted_data.encryption_params["num_elements"]
            )
        
        # Reshape to original shape
        result = np.array(flat_data[:np.prod(encrypted_data.shape)])
        return result.reshape(encrypted_data.shape)
    
    def _decrypt_tenseal(self, ciphertext: bytes) -> List[float]:
        """Decrypt using TenSEAL."""
        encrypted_vector = ts.ckks_vector_from(self._context, ciphertext)
        return encrypted_vector.decrypt()
    
    def _decrypt_simulated(self, ciphertext: bytes, num_elements: int) -> List[float]:
        """Simulated decryption."""
        import struct
        
        key_hash = hashlib.sha256(self._keys.secret_key).digest()
        extended_key = (key_hash * ((len(ciphertext) // len(key_hash)) + 1))[:len(ciphertext)]
        
        decrypted = bytes(a ^ b for a, b in zip(ciphertext, extended_key))
        
        # Unpack floats
        floats = []
        for i in range(0, len(decrypted), 8):
            if i + 8 <= len(decrypted):
                floats.append(struct.unpack('d', decrypted[i:i+8])[0])
        
        return floats[:num_elements]
    
    def get_public_context(self) -> bytes:
        """Get serialized public context for sharing."""
        if TENSEAL_AVAILABLE and self._context is not None:
            return self._context.serialize(
                save_public_key=True,
                save_secret_key=False,
                save_galois_keys=self.generate_galois_keys,
                save_relin_keys=True
            )
        else:
            return self._keys.public_key
    
    @property
    def keys(self) -> Optional[FHEKeys]:
        """Get the key material."""
        return self._keys


class FHEOperations:
    """
    Homomorphic operations on encrypted genomic data.
    
    These operations are performed on ciphertexts without decryption,
    suitable for privacy-preserving genomic analysis.
    """
    
    def __init__(self, context: FHEContext):
        """
        Initialize with an FHE context.
        
        Args:
            context: Initialized FHEContext
        """
        self.context = context
        
        if not context._initialized:
            raise RuntimeError("FHE context must be initialized before operations")
    
    def add(
        self,
        encrypted_a: EncryptedGenomicData,
        encrypted_b: EncryptedGenomicData
    ) -> EncryptedGenomicData:
        """
        Add two encrypted genomic data arrays element-wise.
        
        Args:
            encrypted_a: First encrypted array
            encrypted_b: Second encrypted array
            
        Returns:
            Encrypted result of addition
        """
        if encrypted_a.shape != encrypted_b.shape:
            raise ValueError(f"Shape mismatch: {encrypted_a.shape} vs {encrypted_b.shape}")
        
        if TENSEAL_AVAILABLE and self.context._context is not None:
            result_ciphertext = self._add_tenseal(
                encrypted_a.ciphertext,
                encrypted_b.ciphertext
            )
        else:
            result_ciphertext = self._add_simulated(
                encrypted_a.ciphertext,
                encrypted_b.ciphertext
            )
        
        return EncryptedGenomicData(
            ciphertext=result_ciphertext,
            data_type=encrypted_a.data_type,
            shape=encrypted_a.shape,
            encryption_params=encrypted_a.encryption_params,
            data_hash="computed",  # Hash no longer valid after operation
            metadata={"operation": "add"}
        )
    
    def _add_tenseal(self, ct_a: bytes, ct_b: bytes) -> bytes:
        """Homomorphic addition using TenSEAL."""
        vec_a = ts.ckks_vector_from(self.context._context, ct_a)
        vec_b = ts.ckks_vector_from(self.context._context, ct_b)
        result = vec_a + vec_b
        return result.serialize()
    
    def _add_simulated(self, ct_a: bytes, ct_b: bytes) -> bytes:
        """Simulated homomorphic addition."""
        # For simulation, we just concatenate the ciphertexts with a marker
        return b'ADD:' + ct_a + b':' + ct_b
    
    def multiply_plain(
        self,
        encrypted_data: EncryptedGenomicData,
        scalar: float
    ) -> EncryptedGenomicData:
        """
        Multiply encrypted data by a plaintext scalar.
        
        Args:
            encrypted_data: Encrypted array
            scalar: Plaintext scalar value
            
        Returns:
            Encrypted result of multiplication
        """
        if TENSEAL_AVAILABLE and self.context._context is not None:
            result_ciphertext = self._multiply_plain_tenseal(
                encrypted_data.ciphertext,
                scalar
            )
        else:
            result_ciphertext = self._multiply_plain_simulated(
                encrypted_data.ciphertext,
                scalar
            )
        
        return EncryptedGenomicData(
            ciphertext=result_ciphertext,
            data_type=encrypted_data.data_type,
            shape=encrypted_data.shape,
            encryption_params=encrypted_data.encryption_params,
            data_hash="computed",
            metadata={"operation": "multiply_plain", "scalar": scalar}
        )
    
    def _multiply_plain_tenseal(self, ciphertext: bytes, scalar: float) -> bytes:
        """Homomorphic plaintext multiplication using TenSEAL."""
        vec = ts.ckks_vector_from(self.context._context, ciphertext)
        result = vec * scalar
        return result.serialize()
    
    def _multiply_plain_simulated(self, ciphertext: bytes, scalar: float) -> bytes:
        """Simulated plaintext multiplication."""
        import struct
        scalar_bytes = struct.pack('d', scalar)
        return b'MUL:' + scalar_bytes + b':' + ciphertext
    
    def dot_product(
        self,
        encrypted_a: EncryptedGenomicData,
        encrypted_b: EncryptedGenomicData
    ) -> EncryptedGenomicData:
        """
        Compute dot product of two encrypted vectors.
        
        Useful for computing similarity scores between encrypted sequences.
        
        Args:
            encrypted_a: First encrypted vector
            encrypted_b: Second encrypted vector
            
        Returns:
            Encrypted scalar result (as 1-element array)
        """
        if TENSEAL_AVAILABLE and self.context._context is not None:
            result_ciphertext = self._dot_product_tenseal(
                encrypted_a.ciphertext,
                encrypted_b.ciphertext
            )
        else:
            result_ciphertext = self._dot_product_simulated(
                encrypted_a.ciphertext,
                encrypted_b.ciphertext
            )
        
        return EncryptedGenomicData(
            ciphertext=result_ciphertext,
            data_type="scalar",
            shape=(1,),
            encryption_params=encrypted_a.encryption_params,
            data_hash="computed",
            metadata={"operation": "dot_product"}
        )
    
    def _dot_product_tenseal(self, ct_a: bytes, ct_b: bytes) -> bytes:
        """Homomorphic dot product using TenSEAL."""
        vec_a = ts.ckks_vector_from(self.context._context, ct_a)
        vec_b = ts.ckks_vector_from(self.context._context, ct_b)
        result = vec_a.dot(vec_b)
        return result.serialize()
    
    def _dot_product_simulated(self, ct_a: bytes, ct_b: bytes) -> bytes:
        """Simulated dot product."""
        return b'DOT:' + ct_a + b':' + ct_b
    
    def sum(self, encrypted_data: EncryptedGenomicData) -> EncryptedGenomicData:
        """
        Sum all elements of an encrypted vector.
        
        Args:
            encrypted_data: Encrypted array
            
        Returns:
            Encrypted scalar sum
        """
        if TENSEAL_AVAILABLE and self.context._context is not None:
            result_ciphertext = self._sum_tenseal(encrypted_data.ciphertext)
        else:
            result_ciphertext = self._sum_simulated(encrypted_data.ciphertext)
        
        return EncryptedGenomicData(
            ciphertext=result_ciphertext,
            data_type="scalar",
            shape=(1,),
            encryption_params=encrypted_data.encryption_params,
            data_hash="computed",
            metadata={"operation": "sum"}
        )
    
    def _sum_tenseal(self, ciphertext: bytes) -> bytes:
        """Homomorphic sum using TenSEAL."""
        vec = ts.ckks_vector_from(self.context._context, ciphertext)
        result = vec.sum()
        return result.serialize()
    
    def _sum_simulated(self, ciphertext: bytes) -> bytes:
        """Simulated sum."""
        return b'SUM:' + ciphertext
