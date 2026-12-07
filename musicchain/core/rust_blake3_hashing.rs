//! BLAKE3 Hashing with SIMD and Domain Separation.
//!
//! This implements high-performance BLAKE3 hashing with:
//! - SIMD acceleration (AVX2, AVX512, NEON)
//! - Domain separation for different data types
//! - Vectorized hashing for batch operations
//! - Consensus-level algorithm agreement
//!
//! # Domain Separation
//! - STATE_V1| - State data hashing
//! - TX_V1| - Transition data hashing
//! - SIG_V1| - Signature data hashing
//! - EDGE_V1| - Edge data hashing
//!
//! # Performance Goals
//! - Single hash: < 100ns (SIMD enabled)
//! - Batch hashing: < 10ns per hash (vectorized)
//! - Memory usage: < 1MB for hash pools

use std::collections::HashMap;
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};
use serde::{Deserialize, Serialize};
use anyhow::{Result, anyhow};

// Re-export hashing modules
pub mod simd_acceleration;
pub mod domain_separation;
pub mod vectorized_hashing;
pub mod hash_pools;

use simd_acceleration::SIMDAcceleration;
use domain_separation::DomainSeparation;
use vectorized_hashing::VectorizedHashing;
use hash_pools::HashPools;

// Hashing configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HashingConfig {
    pub algorithm: HashAlgorithm,
    pub enable_simd: bool,
    pub simd_instruction_set: SIMDInstructionSet,
    pub enable_vectorization: bool,
    pub vector_size: usize,
    pub enable_hash_pools: bool,
    pub pool_size: usize,
    pub domain_separator: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum HashAlgorithm {
    Blake3,
    SHA256,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum SIMDInstructionSet {
    Auto,      // Auto-detect at runtime
    AVX2,      // Intel/AMD AVX2
    AVX512,    // Intel AVX512
    NEON,       // ARM NEON
    Scalar,     // No SIMD
}

// Hash result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HashResult {
    pub hash: String,
    pub algorithm: String,
    pub domain_separator: String,
    pub input_size: usize,
    pub hash_time_ns: u64,
    pub simd_used: bool,
}

// Batch hash result
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BatchHashResult {
    pub hashes: Vec<String>,
    pub algorithm: String,
    pub domain_separator: String,
    pub total_input_size: usize,
    pub total_time_ns: u64,
    pub avg_time_per_hash_ns: f64,
    pub simd_used: bool,
}

// Main BLAKE3 hashing engine
pub struct Blake3HashingEngine {
    config: HashingConfig,
    simd_acceleration: Arc<SIMDAcceleration>,
    domain_separation: Arc<DomainSeparation>,
    vectorized_hashing: Arc<VectorizedHashing>,
    hash_pools: Arc<HashPools>,
    total_hashes: u64,
}

impl Blake3HashingEngine {
    /// Create new BLAKE3 hashing engine
    pub fn new(config: HashingConfig) -> Result<Self> {
        // Initialize SIMD acceleration
        let simd_acceleration = Arc::new(SIMDAcceleration::new(&config)?);
        
        // Initialize domain separation
        let domain_separation = Arc::new(DomainSeparation::new(&config)?);
        
        // Initialize vectorized hashing
        let vectorized_hashing = Arc::new(VectorizedHashing::new(&config)?);
        
        // Initialize hash pools
        let hash_pools = Arc::new(HashPools::new(&config)?);

        Ok(Self {
            config,
            simd_acceleration,
            domain_separation,
            vectorized_hashing,
            hash_pools,
            total_hashes: 0,
        })
    }

    /// Hash data with domain separation
    pub fn hash_with_domain(&self, data: &[u8], domain_type: &str) -> Result<HashResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Apply domain separation
        let domain_separator = self.domain_separation.get_separator(domain_type)?;
        let domain_prefixed_data = self.domain_separation.apply_domain(data, &domain_separator)?;

        // Hash with SIMD acceleration if enabled
        let hash = if self.config.enable_simd {
            self.simd_acceleration.hash_blake3(&domain_prefixed_data)?
        } else {
            self.hash_scalar_blake3(&domain_prefixed_data)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        self.total_hashes += 1;

        let result = HashResult {
            hash,
            algorithm: format!("{:?}", self.config.algorithm),
            domain_separator: domain_separator.clone(),
            input_size: data.len(),
            hash_time_ns: end_time - start_time,
            simd_used: self.config.enable_simd,
        };

        log_debug("Hash completed", &[
            ("domain_type", domain_type),
            ("input_size", &data.len().to_string()),
            ("hash", &result.hash),
            ("hash_time_ns", &result.hash_time_ns.to_string()),
            ("simd_used", &result.simd_used.to_string()),
        ]);

        Ok(result)
    }

    /// Hash multiple data items with vectorization
    pub fn hash_batch(&self, data_list: &[&[u8]], domain_type: &str) -> Result<BatchHashResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Apply domain separation to all items
        let domain_separator = self.domain_separation.get_separator(domain_type)?;
        let domain_prefixed_data: Vec<Vec<u8>> = data_list
            .iter()
            .map(|data| self.domain_separation.apply_domain(data, &domain_separator))
            .collect::<Result<_>>()?;

        // Hash with vectorization if enabled
        let hashes = if self.config.enable_vectorization {
            self.vectorized_hashing.hash_batch_blake3(&domain_prefixed_data)?
        } else {
            self.hash_batch_scalar(&domain_prefixed_data)?
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let total_input_size: usize = data_list.iter().map(|d| d.len()).sum();
        let avg_time_per_hash = if data_list.len() > 0 {
            (end_time - start_time) as f64 / data_list.len() as f64
        } else {
            0.0
        };

        self.total_hashes += data_list.len() as u64;

        let result = BatchHashResult {
            hashes,
            algorithm: format!("{:?}", self.config.algorithm),
            domain_separator: domain_separator.clone(),
            total_input_size,
            total_time_ns: end_time - start_time,
            avg_time_per_hash_ns: avg_time_per_hash,
            simd_used: self.config.enable_simd && self.config.enable_vectorization,
        };

        log_debug("Batch hash completed", &[
            ("domain_type", domain_type),
            ("batch_size", &data_list.len().to_string()),
            ("total_input_size", &total_input_size.to_string()),
            ("avg_time_per_hash_ns", &result.avg_time_per_hash_ns.to_string()),
            ("simd_used", &result.simd_used.to_string()),
        ]);

        Ok(result)
    }

    /// Verify hash matches expected
    pub fn verify_hash(&self, data: &[u8], expected_hash: &str, domain_type: &str) -> Result<bool> {
        let hash_result = self.hash_with_domain(data, domain_type)?;
        Ok(hash_result.hash == expected_hash)
    }

    /// Get SIMD capabilities
    pub fn get_simd_capabilities(&self) -> Result<SIMDCapabilities> {
        Ok(SIMDCapabilities {
            instruction_set: self.simd_acceleration.get_instruction_set()?,
            avx2_supported: self.simd_acceleration.is_avx2_supported()?,
            avx512_supported: self.simd_acceleration.is_avx512_supported()?,
            neon_supported: self.simd_acceleration.is_neon_supported()?,
            vector_width: self.simd_acceleration.get_vector_width()?,
            cache_line_size: self.simd_acceleration.get_cache_line_size()?,
            optimal_batch_size: self.config.vector_size,
        })
    }

    /// Get hashing statistics
    pub fn get_statistics(&self) -> Result<HashingStatistics> {
        let pool_stats = self.hash_pools.get_statistics()?;
        
        Ok(HashingStatistics {
            total_hashes: self.total_hashes,
            algorithm: format!("{:?}", self.config.algorithm),
            enable_simd: self.config.enable_simd,
            simd_instruction_set: format!("{:?}", self.config.simd_instruction_set),
            enable_vectorization: self.config.enable_vectorization,
            vector_size: self.config.vector_size,
            enable_hash_pools: self.config.enable_hash_pools,
            pool_size: self.config.pool_size,
            domain_separator: self.config.domain_separator.clone(),
            simd_capabilities: self.get_simd_capabilities()?,
            pool_statistics: pool_stats,
            uptime_seconds: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_secs(),
        })
    }

    /// Reset hashing engine
    pub fn reset(&mut self) -> Result<()> {
        self.total_hashes = 0;
        self.hash_pools.reset()?;
        log_info("Hashing engine reset", &[]);
        Ok(())
    }

    /// Scalar BLAKE3 hashing (fallback)
    fn hash_scalar_blake3(&self, data: &[u8]) -> Result<String> {
        use blake3;
        let mut hasher = blake3::Hasher::new();
        hasher.update(data);
        Ok(hex::encode(hasher.finalize().as_bytes()))
    }

    /// Scalar batch hashing (fallback)
    fn hash_batch_scalar(&self, data_list: &[Vec<u8>]) -> Result<Vec<String>> {
        let mut hashes = Vec::with_capacity(data_list.len());
        
        for data in data_list {
            let hash = self.hash_scalar_blake3(data)?;
            hashes.push(hash);
        }
        
        Ok(hashes)
    }

    /// Benchmark hashing performance
    pub fn benchmark(&self, test_data: &[u8], iterations: usize) -> Result<BenchmarkResult> {
        let start_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        // Benchmark scalar hashing
        let scalar_start = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        
        for _ in 0..iterations {
            let _ = self.hash_scalar_blake3(test_data)?;
        }
        
        let scalar_end = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        
        let scalar_time = scalar_end - scalar_start;

        // Benchmark SIMD hashing if available
        let simd_time = if self.config.enable_simd {
            let simd_start = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            
            for _ in 0..iterations {
                let _ = self.simd_acceleration.hash_blake3(test_data)?;
            }
            
            let simd_end = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            
            Some(simd_end - simd_start)
        } else {
            None
        };

        let end_time = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();

        let speedup = simd_time.map(|simd| scalar_time as f64 / simd as f64);

        Ok(BenchmarkResult {
            data_size: test_data.len(),
            iterations,
            scalar_time_ns: scalar_time,
            simd_time_ns: simd_time,
            avg_scalar_time_ns: scalar_time / iterations as u64,
            avg_simd_time_ns: simd_time.map(|t| t / iterations as u64),
            speedup,
            throughput_mbps_scalar: (test_data.len() * iterations * 8) as f64 / (scalar_time as f64 / 1_000_000_000.0),
            throughput_mbps_simd: simd_time.map(|t| (test_data.len() * iterations * 8) as f64 / (t as f64 / 1_000_000_000.0)),
            total_benchmark_time_ns: end_time - start_time,
        })
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SIMDCapabilities {
    pub instruction_set: String,
    pub avx2_supported: bool,
    pub avx512_supported: bool,
    pub neon_supported: bool,
    pub vector_width: usize,
    pub cache_line_size: usize,
    pub optimal_batch_size: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HashingStatistics {
    pub total_hashes: u64,
    pub algorithm: String,
    pub enable_simd: bool,
    pub simd_instruction_set: String,
    pub enable_vectorization: bool,
    pub vector_size: usize,
    pub enable_hash_pools: bool,
    pub pool_size: usize,
    pub domain_separator: String,
    pub simd_capabilities: SIMDCapabilities,
    pub pool_statistics: PoolStatistics,
    pub uptime_seconds: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PoolStatistics {
    pub active_pools: usize,
    pub total_allocated: usize,
    pub total_reused: usize,
    pub memory_usage_bytes: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BenchmarkResult {
    pub data_size: usize,
    pub iterations: usize,
    pub scalar_time_ns: u64,
    pub simd_time_ns: Option<u64>,
    pub avg_scalar_time_ns: u64,
    pub avg_simd_time_ns: Option<u64>,
    pub speedup: Option<f64>,
    pub throughput_mbps_scalar: f64,
    pub throughput_mbps_simd: Option<f64>,
    pub total_benchmark_time_ns: u64,
}

// Logging functions
fn log_debug(message: &str, fields: &[&str]) {
    #[cfg(debug_assertions)]
    {
        let formatted_fields: Vec<String> = fields
            .iter()
            .map(|(k, v)| format!("{}={}", k, v))
            .collect();
        
        let log_message = format!("{}: {}", message, formatted_fields.join(", "));
        println!("{}", log_message);
    }
}

fn log_info(message: &str, fields: &[&str]) {
    let formatted_fields: Vec<String> = fields
        .iter()
        .map(|(k, v)| format!("{}={}", k, v))
        .collect();
    
    let log_message = format!("{}: {}", message, formatted_fields.join(", "));
    println!("{}", log_message);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_domain_separated_hashing() {
        let config = HashingConfig {
            algorithm: HashAlgorithm::Blake3,
            enable_simd: true,
            simd_instruction_set: SIMDInstructionSet::Auto,
            enable_vectorization: true,
            vector_size: 256,
            enable_hash_pools: true,
            pool_size: 1000,
            domain_separator: "TEST_V1|".to_string(),
        };

        let engine = Blake3HashingEngine::new(config).unwrap();

        let data = b"test data for hashing";
        let result = engine.hash_with_domain(data, "STATE").unwrap();

        assert!(!result.hash.is_empty());
        assert_eq!(result.algorithm, "Blake3");
        assert_eq!(result.domain_separator, "STATE_V1|");
        assert!(result.simd_used);
    }

    #[test]
    fn test_batch_hashing() {
        let config = HashingConfig {
            algorithm: HashAlgorithm::Blake3,
            enable_simd: true,
            simd_instruction_set: SIMDInstructionSet::Auto,
            enable_vectorization: true,
            vector_size: 256,
            enable_hash_pools: false,
            pool_size: 100,
            domain_separator: "TX_V1|".to_string(),
        };

        let engine = Blake3HashingEngine::new(config).unwrap();

        let data_list = vec![
            b"test data 1",
            b"test data 2",
            b"test data 3",
        ];

        let result = engine.hash_batch(&data_list, "TX").unwrap();

        assert_eq!(result.hashes.len(), 3);
        assert_eq!(result.algorithm, "Blake3");
        assert_eq!(result.domain_separator, "TX_V1|");
        assert!(result.simd_used);
    }

    #[test]
    fn test_hash_verification() {
        let config = HashingConfig::default();
        let engine = Blake3HashingEngine::new(config).unwrap();

        let data = b"test data for verification";
        let hash_result = engine.hash_with_domain(data, "SIG").unwrap();
        
        let is_valid = engine.verify_hash(data, &hash_result.hash, "SIG").unwrap();
        assert!(is_valid);

        let is_invalid = engine.verify_hash(b"different data", &hash_result.hash, "SIG").unwrap();
        assert!(!is_invalid);
    }

    #[test]
    fn test_benchmark() {
        let config = HashingConfig {
            algorithm: HashAlgorithm::Blake3,
            enable_simd: true,
            simd_instruction_set: SIMDInstructionSet::Auto,
            enable_vectorization: true,
            vector_size: 256,
            enable_hash_pools: false,
            pool_size: 100,
            domain_separator: "BENCH_V1|".to_string(),
        };

        let engine = Blake3HashingEngine::new(config).unwrap();

        let test_data = b"benchmark test data";
        let result = engine.benchmark(test_data, 1000).unwrap();

        assert_eq!(result.iterations, 1000);
        assert!(result.speedup.unwrap() > 1.0); // SIMD should be faster
        assert!(result.throughput_mbps_scalar > 0.0);
    }
}
