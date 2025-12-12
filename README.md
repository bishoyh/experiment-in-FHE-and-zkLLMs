# Privacy-Preserving Genomic Data Sharing

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Research](https://img.shields.io/badge/status-research-orange.svg)](https://github.com)
[![TenSEAL](https://img.shields.io/badge/FHE-TenSEAL-green.svg)](https://github.com/OpenMined/TenSEAL)

> A research framework demonstrating privacy-preserving genomic data analysis using Fully Homomorphic Encryption (FHE) and Zero-Knowledge Proofs (zkLLM), with secure storage on Synapse. This project was an exploration of using AI tools at the Sage 2025 AI Hackathon 

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Installation](#-installation)
- [Quick Start](#-quick-start)
- [Documentation](#-documentation)
- [Examples](#-examples)
- [Security Model](#-security-model)
- [Performance](#-performance)
- [Limitations](#-limitations)
- [Contributing](#-contributing)
- [Citation](#-citation)
- [License](#-license)

## 🔒 Overview

This project demonstrates how sensitive genomic data can be analyzed while maintaining complete privacy through:

1. **Fully Homomorphic Encryption (FHE)** - Compute on encrypted genomic data without decryption
2. **Zero-Knowledge Proofs (zkLLM)** - Prove computation correctness without revealing data
3. **Synapse Integration** - Secure storage and access control for encrypted data

### Key Benefits

- **Data Privacy**: Genomic data never exposed in plaintext during computation
- **Verifiable Computation**: Zero-knowledge proofs ensure result correctness
- **Collaborative Research**: Enable multi-institution studies without data movement
- **Regulatory Compliance**: Architecture supports HIPAA/GDPR requirements

## ✨ Features

### FHE-Encrypted Genomic Data
- Support for VCF, FASTA, gene expression matrices, SNP arrays
- CKKS scheme for approximate arithmetic on encrypted data
- Homomorphic operations: addition, multiplication, dot products
- Synthetic data generation for testing

### zkLLM Proof System
- Zero-knowledge inference proofs for ML models
- Computation proofs for encrypted operations
- Credential attestations without data exposure
- Simplified zkSNARK-style implementation

### Synapse Integration
- Encrypted file upload/download with metadata
- Access control and permission management
- Project organization and versioning
- Mock mode for offline development

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     Privacy-Preserving Pipeline                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────┐  │
│  │   Genomic    │───▶│     FHE      │───▶│   Synapse Storage        │  │
│  │    Data      │    │  Encryption  │    │   (Encrypted Data)       │  │
│  │  VCF/FASTA   │    │    CKKS      │    │                          │  │
│  └──────────────┘    └──────────────┘    └──────────────────────────┘  │
│                                                   │                     │
│                                                   ▼                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────────┐  │
│  │   zkProof    │◀───│    zkLLM     │◀───│   FHE Computation        │  │
│  │ Verification │    │   Prover     │    │   (on encrypted data)    │  │
│  └──────────────┘    └──────────────┘    └──────────────────────────┘  │
│         │                                                              │
│         ▼                                                              │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │         Verified Result (data remains encrypted)                  │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Data Flow

```
Genomic Data (VCF/FASTA)
    ↓ [parser.py: Parse and encode]
NumPy Arrays
    ↓ [encryption.py: FHE encryption]
Encrypted Ciphertext
    ↓ [client.py: Upload to Synapse]
Secure Storage
    ↓ [pipeline.py: Analyze with FHE ops]
Encrypted Results + zkProof
    ↓ [verifier.py: Verify proof]
Verified Results
    ↓ [encryption.py: Decrypt with private key]
Plaintext Results
```

## 📦 Installation

### Prerequisites

- **Python 3.12 or 3.13** (TenSEAL compatibility)
- pip package manager
- Virtual environment (recommended)

### Setup

```bash
# Clone the repository
git clone https://github.com/yourusername/privacy-preserving-genomics.git
cd privacy-preserving-genomics

# Create virtual environment
python3.13 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Test installation
python test_functionality.py
```

### Dependencies

Core libraries:
- `tenseal` - Homomorphic encryption (CKKS scheme)
- `synapseclient` - Synapse REST API client
- `numpy` - Numerical operations
- `cryptography` - Cryptographic primitives

See `requirements.txt` for complete list.

## 🚀 Quick Start

### Basic Demo (No Synapse Required)

```python
from pipeline import DemoRunner

# Run complete demo with synthetic data
results = DemoRunner.run_full_demo(
    num_samples=100,
    num_features=500
)

print(f"Proof valid: {results['verification_result'].is_valid}")
print(f"Decrypted mean: {results['decrypted_result']}")
```

### Full Pipeline with Synapse

```python
from pipeline import PrivacyPreservingGenomicPipeline, PipelineConfig
from client import SynapseGenomicClient

# Initialize Synapse client
synapse_client = SynapseGenomicClient(
    auth_token="your-synapse-token",
    project_id="syn12345678"
)

# Create pipeline
pipeline = PrivacyPreservingGenomicPipeline(
    synapse_client=synapse_client,
    fhe_config=PipelineConfig(fhe_poly_modulus_degree=8192)
)

# Encrypt and upload genomic data
entity_id = pipeline.encrypt_and_upload(
    data=genomic_array,
    data_type="snp_array",
    filename="patient_cohort_encrypted.dat"
)

# Analyze with zkLLM proof generation
result = pipeline.analyze_with_zkllm(
    entity_id=entity_id,
    analysis_func=lambda enc_data: enc_data  # Your analysis function
)

print(f"Analysis complete. Proof valid: {result['verification_result'].is_valid}")
```

### Command Line Demo

```bash
# Run basic demo
python demo.py

# Run with Synapse (requires environment variables)
export SYNAPSE_AUTH_TOKEN="your-token"
export SYNAPSE_PROJECT_ID="syn12345678"
python demo.py
```

## 📚 Documentation

### Core Modules

- **[encryption.py](encryption.py)** - FHE context, encryption/decryption, homomorphic operations
- **[prover.py](prover.py)** - zkLLM proof generation (inference, computation, attestation)
- **[verifier.py](verifier.py)** - Zero-knowledge proof verification
- **[parser.py](parser.py)** - Genomic data parsers (VCF, FASTA, expression matrices)
- **[client.py](client.py)** - Synapse client wrapper with genomic-specific features
- **[pipeline.py](pipeline.py)** - End-to-end orchestration and demo runners

### Configuration

Key FHE parameters (adjustable in `PipelineConfig`):

```python
fhe_poly_modulus_degree = 8192  # Security level (8192 = 128-bit)
fhe_scale = 2**40              # CKKS precision
zk_security_parameter = 128     # ZK proof security bits
```

### Additional Resources
- **[PRESENTATION.md](PRESENTATION.md)** - Slide deck explaining concepts
- **[presentation.html](presentation.html)** - Interactive reveal.js presentation

## 🧪 Examples

### Encrypt Genomic Data

```python
from encryption import FHEContext
from parser import create_synthetic_genomic_data

# Generate synthetic SNP data
dataset = create_synthetic_genomic_data(
    data_type="snp_array",
    num_samples=100,
    num_features=500
)

# Initialize FHE context
fhe = FHEContext(poly_modulus_degree=8192)
keys = fhe.setup()

# Encrypt data
encrypted = fhe.encrypt(dataset.data, data_type="snp_array")

# Perform homomorphic computation
from encryption import FHEOperations
result = FHEOperations.homomorphic_sum(encrypted)

# Decrypt result
decrypted = fhe.decrypt(result)
```

### Generate and Verify zkProof

```python
from prover import ZKLLMProver
from verifier import ZKLLMVerifier

# Create prover
prover = ZKLLMProver(security_parameter=128)

# Generate inference proof
proof = prover.generate_inference_proof(
    encrypted_input=enc_input,
    encrypted_output=enc_output,
    model_id="genomic_risk_model_v1"
)

# Verify proof
verifier = ZKLLMVerifier(strict_mode=True)
result = verifier.verify(proof)

print(f"Proof valid: {result.is_valid}")
print(f"Verification time: {result.verification_time:.3f}s")
```

### Parse Genomic Files

```python
from parser import VCFParser, FASTAParser

# Parse VCF file
vcf_parser = VCFParser()
vcf_data = vcf_parser.parse("variants.vcf")
print(f"Parsed {vcf_data.data.shape[0]} variants")

# Parse FASTA sequences
fasta_parser = FASTAParser(encoding="onehot")
fasta_data = fasta_parser.parse("sequences.fasta")
print(f"Encoded {fasta_data.data.shape[0]} sequences")
```

## 🔐 Security Model

### Threat Model

- **Data Owner**: Has raw genomic data, wants analysis without exposure
- **Compute Provider**: Performs analysis on encrypted data, cannot decrypt
- **Storage Provider** (Synapse): Stores encrypted data, cannot decrypt
- **Adversary**: May compromise storage or compute, but cannot decrypt without keys

### Privacy Guarantees

1. **Data Confidentiality**: Genomic data encrypted with FHE (semantic security)
2. **Computational Privacy**: All operations performed on ciphertext
3. **Verifiable Results**: zkProofs ensure computation correctness
4. **Access Control**: Synapse permissions limit encrypted data access

### Key Management

**Current (Demo)**:
- In-memory key storage
- Single-user scenarios

**Production Requirements**:
- Hardware Security Module (HSM)
- Key rotation policies
- Multi-party key management
- Secure key backup/recovery

## ⚡ Performance

### Computational Costs

**FHE Operations** (poly_modulus_degree=8192):
- Encryption: ~50-100ms per array (1000 elements)
- Homomorphic addition: ~10-50ms
- Homomorphic multiplication: ~100-200ms
- Decryption: ~50-100ms

**zkProof Generation**:
- Simple proof: ~50-100ms
- Complex computation proof: ~200-500ms
- Verification: ~10-50ms (much faster than generation)

**Bottlenecks**:
- Large genomic datasets (millions of SNPs) require batching
- FHE operations are 100-1000x slower than plaintext
- Acceptable for high-value, low-frequency analyses

### Optimization Strategies

- Use batching for large datasets
- Adjust poly_modulus_degree for security/performance tradeoff
- Consider hybrid approaches (FHE for sensitive ops, plaintext for others)
- GPU acceleration (future work)


Based on research from:
- [zkLLM: Zero Knowledge Proofs for Large Language Models](https://arxiv.org/abs/2404.16109) (Sun et al., 2024)

## 📚 References

### Academic Papers
- Sun et al. (2024). zkLLM: Zero Knowledge Proofs for Large Language Models. arXiv:2404.16109
- Cheon et al. (2017). Homomorphic Encryption for Arithmetic of Approximate Numbers. ASIACRYPT 2017

### Libraries & Tools
- [TenSEAL](https://github.com/OpenMined/TenSEAL) - Homomorphic encryption library
- [Synapse](https://help.synapse.org/) - Collaborative data platform
- [zkSNARKs](https://z.cash/technology/zksnarks/) - Zero-knowledge proof concepts

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

**DISCLAIMER**: This is a research demonstration. Not intended for production use with real patient data without proper security review and compliance validation.
