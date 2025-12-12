"""
Genomic Data Parser Module

This module provides parsers for various genomic data formats,
preparing them for FHE encryption.

Supported Formats:
- VCF (Variant Call Format) - SNP/variant data
- FASTA - DNA/RNA sequences
- CSV/TSV - Gene expression matrices
- BED - Genomic intervals
- Custom array formats
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Iterator
from pathlib import Path
import numpy as np
import re
from loguru import logger

try:
    from Bio import SeqIO
    from Bio.Seq import Seq
    BIOPYTHON_AVAILABLE = True
except ImportError:
    BIOPYTHON_AVAILABLE = False
    logger.warning("BioPython not available. Some parsing features limited.")


@dataclass
class GenomicVariant:
    """Representation of a genetic variant (SNP, indel, etc.)."""
    chromosome: str
    position: int
    ref_allele: str
    alt_allele: str
    quality: float
    genotype: Optional[str] = None  # e.g., "0/1", "1/1"
    info: Dict[str, Any] = field(default_factory=dict)
    
    def to_numeric(self) -> np.ndarray:
        """Convert variant to numeric representation for encryption."""
        # Encode as: [chromosome_num, position, ref_hash, alt_hash, quality, genotype_code]
        chrom_num = self._chromosome_to_num(self.chromosome)
        ref_hash = self._allele_hash(self.ref_allele)
        alt_hash = self._allele_hash(self.alt_allele)
        genotype_code = self._genotype_to_code(self.genotype)
        
        return np.array([chrom_num, self.position, ref_hash, alt_hash, self.quality, genotype_code], dtype=np.float64)
    
    @staticmethod
    def _chromosome_to_num(chrom: str) -> float:
        """Convert chromosome string to number."""
        chrom = chrom.upper().replace("CHR", "")
        if chrom == "X":
            return 23.0
        elif chrom == "Y":
            return 24.0
        elif chrom == "M" or chrom == "MT":
            return 25.0
        else:
            try:
                return float(chrom)
            except ValueError:
                return 0.0
    
    @staticmethod
    def _allele_hash(allele: str) -> float:
        """Hash allele to numeric value."""
        # Simple encoding: A=1, C=2, G=3, T=4
        encoding = {'A': 1, 'C': 2, 'G': 3, 'T': 4}
        result = 0
        for i, base in enumerate(allele.upper()[:10]):  # Limit to 10 bases
            result += encoding.get(base, 0) * (10 ** (9 - i))
        return float(result)
    
    @staticmethod
    def _genotype_to_code(genotype: Optional[str]) -> float:
        """Convert genotype to numeric code."""
        if genotype is None:
            return -1.0
        
        # Common genotypes: 0/0=0, 0/1=1, 1/0=1, 1/1=2, ./. = -1
        if genotype in ["0/0", "0|0"]:
            return 0.0
        elif genotype in ["0/1", "1/0", "0|1", "1|0"]:
            return 1.0
        elif genotype in ["1/1", "1|1"]:
            return 2.0
        else:
            return -1.0


@dataclass
class GeneExpression:
    """Representation of gene expression data."""
    gene_id: str
    gene_name: Optional[str]
    expression_values: np.ndarray  # Expression values across samples
    sample_ids: List[str]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_numeric(self) -> np.ndarray:
        """Get numeric expression values."""
        return self.expression_values.astype(np.float64)


@dataclass
class DNASequence:
    """Representation of a DNA sequence."""
    sequence_id: str
    sequence: str
    description: Optional[str] = None
    quality_scores: Optional[np.ndarray] = None
    
    def to_numeric(self, encoding: str = "one_hot") -> np.ndarray:
        """
        Convert sequence to numeric representation.
        
        Args:
            encoding: 'one_hot' or 'ordinal'
            
        Returns:
            Numeric array representation
        """
        if encoding == "one_hot":
            return self._one_hot_encode()
        elif encoding == "ordinal":
            return self._ordinal_encode()
        else:
            raise ValueError(f"Unknown encoding: {encoding}")
    
    def _one_hot_encode(self) -> np.ndarray:
        """One-hot encode the sequence. A=[1,0,0,0], C=[0,1,0,0], G=[0,0,1,0], T=[0,0,0,1]"""
        encoding = {
            'A': [1, 0, 0, 0],
            'C': [0, 1, 0, 0],
            'G': [0, 0, 1, 0],
            'T': [0, 0, 0, 1],
            'N': [0.25, 0.25, 0.25, 0.25]  # Unknown
        }
        
        result = []
        for base in self.sequence.upper():
            result.append(encoding.get(base, [0.25, 0.25, 0.25, 0.25]))
        
        return np.array(result, dtype=np.float64)
    
    def _ordinal_encode(self) -> np.ndarray:
        """Ordinal encode the sequence. A=0, C=1, G=2, T=3"""
        encoding = {'A': 0, 'C': 1, 'G': 2, 'T': 3, 'N': -1}
        return np.array([encoding.get(b, -1) for b in self.sequence.upper()], dtype=np.float64)


@dataclass
class GenomicDataset:
    """Container for a genomic dataset ready for encryption."""
    data_type: str  # 'variants', 'expression', 'sequence', 'custom'
    numeric_data: np.ndarray
    feature_names: List[str]
    sample_ids: List[str]
    metadata: Dict[str, Any]
    
    def get_encryption_ready_data(self) -> np.ndarray:
        """Get data in format suitable for FHE encryption."""
        return self.numeric_data.astype(np.float64)
    
    def get_shape(self) -> Tuple[int, ...]:
        """Get data shape."""
        return self.numeric_data.shape
    
    def to_dict(self) -> dict:
        """Serialize to dictionary (excluding data)."""
        return {
            "data_type": self.data_type,
            "shape": list(self.numeric_data.shape),
            "feature_names": self.feature_names,
            "sample_ids": self.sample_ids,
            "metadata": self.metadata
        }


class VCFParser:
    """Parser for VCF (Variant Call Format) files."""
    
    def __init__(self, file_path: str):
        """
        Initialize VCF parser.
        
        Args:
            file_path: Path to VCF file
        """
        self.file_path = Path(file_path)
        self._header_lines: List[str] = []
        self._sample_ids: List[str] = []
        
    def parse(self, max_variants: Optional[int] = None) -> GenomicDataset:
        """
        Parse VCF file into GenomicDataset.
        
        Args:
            max_variants: Maximum number of variants to parse
            
        Returns:
            GenomicDataset with variant data
        """
        variants = []
        
        with open(self.file_path, 'r') as f:
            for line in f:
                if line.startswith("##"):
                    self._header_lines.append(line.strip())
                elif line.startswith("#CHROM"):
                    # Parse column headers
                    parts = line.strip().split('\t')
                    if len(parts) > 9:
                        self._sample_ids = parts[9:]
                else:
                    # Parse variant
                    variant = self._parse_variant_line(line)
                    if variant:
                        variants.append(variant)
                        
                        if max_variants and len(variants) >= max_variants:
                            break
        
        # Convert to numeric matrix
        if variants:
            numeric_data = np.array([v.to_numeric() for v in variants])
        else:
            numeric_data = np.array([])
        
        return GenomicDataset(
            data_type="variants",
            numeric_data=numeric_data,
            feature_names=["chromosome", "position", "ref_hash", "alt_hash", "quality", "genotype"],
            sample_ids=self._sample_ids,
            metadata={
                "file": str(self.file_path),
                "num_variants": len(variants),
                "header_lines": len(self._header_lines)
            }
        )
    
    def _parse_variant_line(self, line: str) -> Optional[GenomicVariant]:
        """Parse a single VCF variant line."""
        parts = line.strip().split('\t')
        
        if len(parts) < 8:
            return None
        
        try:
            chrom = parts[0]
            pos = int(parts[1])
            ref = parts[3]
            alt = parts[4]
            qual = float(parts[5]) if parts[5] != '.' else 0.0
            
            # Parse genotype if present
            genotype = None
            if len(parts) > 9:
                # Format field and sample field
                format_field = parts[8].split(':')
                sample_field = parts[9].split(':')
                
                if 'GT' in format_field:
                    gt_idx = format_field.index('GT')
                    if gt_idx < len(sample_field):
                        genotype = sample_field[gt_idx]
            
            return GenomicVariant(
                chromosome=chrom,
                position=pos,
                ref_allele=ref,
                alt_allele=alt,
                quality=qual,
                genotype=genotype
            )
        except (ValueError, IndexError) as e:
            logger.warning(f"Failed to parse variant line: {e}")
            return None


class FASTAParser:
    """Parser for FASTA sequence files."""
    
    def __init__(self, file_path: str):
        """
        Initialize FASTA parser.
        
        Args:
            file_path: Path to FASTA file
        """
        self.file_path = Path(file_path)
    
    def parse(
        self,
        max_sequences: Optional[int] = None,
        max_length: Optional[int] = 10000,
        encoding: str = "ordinal"
    ) -> GenomicDataset:
        """
        Parse FASTA file into GenomicDataset.
        
        Args:
            max_sequences: Maximum number of sequences to parse
            max_length: Maximum sequence length (will truncate)
            encoding: 'one_hot' or 'ordinal'
            
        Returns:
            GenomicDataset with sequence data
        """
        sequences: List[DNASequence] = []
        
        if BIOPYTHON_AVAILABLE:
            sequences = self._parse_with_biopython(max_sequences, max_length)
        else:
            sequences = self._parse_simple(max_sequences, max_length)
        
        # Convert to numeric
        if sequences:
            numeric_arrays = [s.to_numeric(encoding) for s in sequences]
            
            # Pad to same length
            max_len = max(len(arr) for arr in numeric_arrays)
            padded = []
            for arr in numeric_arrays:
                if encoding == "one_hot":
                    padded_arr = np.zeros((max_len, 4))
                    padded_arr[:len(arr)] = arr
                else:
                    padded_arr = np.full(max_len, -1, dtype=np.float64)
                    padded_arr[:len(arr)] = arr
                padded.append(padded_arr)
            
            numeric_data = np.array(padded)
        else:
            numeric_data = np.array([])
        
        return GenomicDataset(
            data_type="sequence",
            numeric_data=numeric_data,
            feature_names=[f"pos_{i}" for i in range(numeric_data.shape[1] if len(numeric_data.shape) > 1 else 0)],
            sample_ids=[s.sequence_id for s in sequences],
            metadata={
                "file": str(self.file_path),
                "num_sequences": len(sequences),
                "encoding": encoding,
                "max_length": max_length
            }
        )
    
    def _parse_with_biopython(
        self,
        max_sequences: Optional[int],
        max_length: Optional[int]
    ) -> List[DNASequence]:
        """Parse using BioPython."""
        sequences = []
        
        for record in SeqIO.parse(str(self.file_path), "fasta"):
            seq_str = str(record.seq)
            if max_length:
                seq_str = seq_str[:max_length]
            
            sequences.append(DNASequence(
                sequence_id=record.id,
                sequence=seq_str,
                description=record.description
            ))
            
            if max_sequences and len(sequences) >= max_sequences:
                break
        
        return sequences
    
    def _parse_simple(
        self,
        max_sequences: Optional[int],
        max_length: Optional[int]
    ) -> List[DNASequence]:
        """Simple FASTA parser without BioPython."""
        sequences = []
        current_id = None
        current_seq = []
        
        with open(self.file_path, 'r') as f:
            for line in f:
                line = line.strip()
                
                if line.startswith('>'):
                    # Save previous sequence
                    if current_id and current_seq:
                        seq_str = ''.join(current_seq)
                        if max_length:
                            seq_str = seq_str[:max_length]
                        sequences.append(DNASequence(
                            sequence_id=current_id,
                            sequence=seq_str
                        ))
                        
                        if max_sequences and len(sequences) >= max_sequences:
                            break
                    
                    # Start new sequence
                    current_id = line[1:].split()[0]
                    current_seq = []
                else:
                    current_seq.append(line)
        
        # Don't forget last sequence
        if current_id and current_seq and (not max_sequences or len(sequences) < max_sequences):
            seq_str = ''.join(current_seq)
            if max_length:
                seq_str = seq_str[:max_length]
            sequences.append(DNASequence(
                sequence_id=current_id,
                sequence=seq_str
            ))
        
        return sequences


class ExpressionParser:
    """Parser for gene expression matrices (CSV/TSV)."""
    
    def __init__(self, file_path: str, delimiter: str = '\t'):
        """
        Initialize expression matrix parser.
        
        Args:
            file_path: Path to expression file
            delimiter: Column delimiter
        """
        self.file_path = Path(file_path)
        self.delimiter = delimiter
    
    def parse(
        self,
        gene_id_column: int = 0,
        sample_start_column: int = 1,
        skip_rows: int = 0,
        log_transform: bool = False
    ) -> GenomicDataset:
        """
        Parse expression matrix file.
        
        Args:
            gene_id_column: Column index for gene IDs
            sample_start_column: First column with expression values
            skip_rows: Number of header rows to skip
            log_transform: Whether to log2 transform values
            
        Returns:
            GenomicDataset with expression data
        """
        gene_ids = []
        expression_values = []
        sample_ids = []
        
        with open(self.file_path, 'r') as f:
            for i, line in enumerate(f):
                if i < skip_rows:
                    continue
                
                parts = line.strip().split(self.delimiter)
                
                if i == skip_rows:
                    # Header row with sample IDs
                    sample_ids = parts[sample_start_column:]
                else:
                    # Data row
                    gene_id = parts[gene_id_column]
                    values = []
                    
                    for val_str in parts[sample_start_column:]:
                        try:
                            val = float(val_str)
                            if log_transform and val > 0:
                                val = np.log2(val + 1)
                            values.append(val)
                        except ValueError:
                            values.append(0.0)
                    
                    gene_ids.append(gene_id)
                    expression_values.append(values)
        
        numeric_data = np.array(expression_values, dtype=np.float64)
        
        return GenomicDataset(
            data_type="expression",
            numeric_data=numeric_data,
            feature_names=sample_ids,
            sample_ids=gene_ids,
            metadata={
                "file": str(self.file_path),
                "num_genes": len(gene_ids),
                "num_samples": len(sample_ids),
                "log_transformed": log_transform
            }
        )


class SNPArrayParser:
    """Parser for SNP array data (common genotyping platforms)."""
    
    # Standard SNP encodings
    SNP_ENCODING = {
        'AA': 0.0, 'BB': 2.0, 'AB': 1.0, 'BA': 1.0,
        '00': 0.0, '11': 2.0, '01': 1.0, '10': 1.0,
        '--': -1.0, 'NC': -1.0, 'NN': -1.0
    }
    
    def __init__(self, file_path: str):
        """
        Initialize SNP array parser.
        
        Args:
            file_path: Path to SNP array file
        """
        self.file_path = Path(file_path)
    
    def parse(
        self,
        sample_id_column: int = 0,
        snp_start_column: int = 1,
        skip_rows: int = 1
    ) -> GenomicDataset:
        """
        Parse SNP array file.
        
        Args:
            sample_id_column: Column with sample IDs
            snp_start_column: First column with SNP data
            skip_rows: Header rows to skip
            
        Returns:
            GenomicDataset with SNP data
        """
        sample_ids = []
        snp_names = []
        genotypes = []
        
        with open(self.file_path, 'r') as f:
            for i, line in enumerate(f):
                parts = line.strip().split('\t')
                
                if i < skip_rows:
                    if i == 0:
                        snp_names = parts[snp_start_column:]
                    continue
                
                sample_id = parts[sample_id_column]
                sample_genotypes = []
                
                for geno in parts[snp_start_column:]:
                    coded = self.SNP_ENCODING.get(geno.upper(), -1.0)
                    sample_genotypes.append(coded)
                
                sample_ids.append(sample_id)
                genotypes.append(sample_genotypes)
        
        numeric_data = np.array(genotypes, dtype=np.float64)
        
        return GenomicDataset(
            data_type="snp_array",
            numeric_data=numeric_data,
            feature_names=snp_names,
            sample_ids=sample_ids,
            metadata={
                "file": str(self.file_path),
                "num_samples": len(sample_ids),
                "num_snps": len(snp_names)
            }
        )


def create_synthetic_genomic_data(
    data_type: str = "snp_array",
    num_samples: int = 100,
    num_features: int = 1000,
    seed: Optional[int] = None
) -> GenomicDataset:
    """
    Create synthetic genomic data for testing.
    
    Args:
        data_type: Type of data to generate
        num_samples: Number of samples
        num_features: Number of features (SNPs, genes, etc.)
        seed: Random seed for reproducibility
        
    Returns:
        GenomicDataset with synthetic data
    """
    if seed is not None:
        np.random.seed(seed)
    
    if data_type == "snp_array":
        # Generate SNP data (0, 1, 2 encoding with some missing)
        data = np.random.choice([0.0, 1.0, 2.0], size=(num_samples, num_features), p=[0.45, 0.40, 0.15])
        # Add some missing values
        missing_mask = np.random.random((num_samples, num_features)) < 0.02
        data[missing_mask] = -1.0
        feature_names = [f"rs{i:08d}" for i in range(num_features)]
        
    elif data_type == "expression":
        # Generate gene expression data (log-normal distribution)
        data = np.random.lognormal(mean=4, sigma=2, size=(num_samples, num_features))
        feature_names = [f"GENE{i:05d}" for i in range(num_features)]
        
    elif data_type == "sequence":
        # Generate sequence data (ordinal encoding)
        data = np.random.randint(0, 4, size=(num_samples, num_features)).astype(np.float64)
        feature_names = [f"pos_{i}" for i in range(num_features)]
        
    else:
        # Custom: random float data
        data = np.random.randn(num_samples, num_features)
        feature_names = [f"feature_{i}" for i in range(num_features)]
    
    sample_ids = [f"SAMPLE{i:04d}" for i in range(num_samples)]
    
    return GenomicDataset(
        data_type=data_type,
        numeric_data=data,
        feature_names=feature_names,
        sample_ids=sample_ids,
        metadata={
            "synthetic": True,
            "seed": seed,
            "num_samples": num_samples,
            "num_features": num_features
        }
    )
