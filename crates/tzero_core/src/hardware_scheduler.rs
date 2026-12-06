// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)

//! VRAM, NVMe Queue Depth & PCIe Bandwidth Aware Hardware Load Scheduler.
//! Monitors local GPU VRAM saturation and disk queue depth in real time. Under pressure,
//! downshifts AST compression to compact skeleton/signature tiers and routes heavy synthesis
//! jobs to cloud models while keeping lightweight verification on the local agent.

use serde::{Deserialize, Serialize};
use crate::semantic_gravity::ElasticCompressionTier;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum ComputeRoute {
    Local,
    Hybrid,
    Cloud,
}

impl ComputeRoute {
    pub fn as_str(&self) -> &'static str {
        match self {
            ComputeRoute::Local => "local",
            ComputeRoute::Hybrid => "hybrid",
            ComputeRoute::Cloud => "cloud",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum TaskWeight {
    LightVerify,
    StandardSkeleton,
    HeavyAstSynthesis,
}

impl TaskWeight {
    pub fn parse(s: &str) -> Self {
        match s.trim().to_lowercase().as_str() {
            "light" | "light_verify" | "verify" | "firewall" => TaskWeight::LightVerify,
            "heavy" | "heavy_ast" | "heavy_refactor" | "deep_ast" | "heavy_synthesis" => {
                TaskWeight::HeavyAstSynthesis
            }
            _ => TaskWeight::StandardSkeleton,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HardwareTelemetry {
    pub gpu_name: String,
    pub vram_total_mb: usize,
    pub vram_used_mb: usize,
    pub vram_used_pct: f64,
    pub nvme_queue_depth: usize,
    pub ram_used_pct: f64,
    pub active_local_jobs: usize,
    pub pcie_bandwidth_gbps: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GpuDeviceTelemetry {
    pub name: String,
    pub vram_total_mb: usize,
    pub vram_used_mb: usize,
    pub vram_free_mb: usize,
    pub gpu_util_pct: Option<f64>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct NvidiaSmiSummary {
    pub gpu_name: String,
    pub gpu_count: usize,
    pub vram_total_mb: usize,
    pub vram_used_mb: usize,
    pub vram_free_mb: usize,
    pub vram_used_pct: f64,
    pub avg_gpu_util_pct: f64,
    pub gpus: Vec<GpuDeviceTelemetry>,
}

fn parse_nvidia_smi_metric_mb(raw: &str) -> Option<usize> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return None;
    }
    let low = trimmed.to_lowercase();
    if low.contains("n/a") || low.contains("not supported") {
        return None;
    }
    let (num_str, scale) = if let Some(s) = low.strip_suffix("mib") {
        (s.trim(), 1.0)
    } else if let Some(s) = low.strip_suffix("gib") {
        (s.trim(), 1024.0)
    } else if let Some(s) = low.strip_suffix("mb") {
        (s.trim(), 1.0)
    } else if let Some(s) = low.strip_suffix("gb") {
        (s.trim(), 1024.0)
    } else {
        (low.as_str(), 1.0)
    };
    let val: f64 = num_str.parse().ok()?;
    if !val.is_finite() || val < 0.0 {
        return None;
    }
    Some((val * scale).round() as usize)
}

fn parse_nvidia_smi_pct(raw: &str) -> Option<f64> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return None;
    }
    let low = trimmed.to_lowercase();
    if low.contains("n/a") || low.contains("not supported") {
        return None;
    }
    let num_str = low.strip_suffix('%').unwrap_or(&low).trim();
    let val: f64 = num_str.parse().ok()?;
    if !val.is_finite() || val < 0.0 {
        return None;
    }
    Some(val)
}

#[derive(Debug, Clone, Copy)]
struct CsvColumnMap {
    name_idx: usize,
    total_idx: usize,
    used_idx: Option<usize>,
    free_idx: Option<usize>,
    util_idx: Option<usize>,
}

impl Default for CsvColumnMap {
    fn default() -> Self {
        Self {
            name_idx: 0,
            total_idx: 1,
            used_idx: Some(2),
            free_idx: None,
            util_idx: Some(3),
        }
    }
}

fn detect_csv_header(parts: &[&str]) -> Option<CsvColumnMap> {
    let lower_cols: Vec<String> = parts.iter().map(|p| p.trim().to_lowercase()).collect();
    let has_header_kw = lower_cols.iter().any(|c| {
        c.contains("memory.total")
            || c.contains("memory.used")
            || c.contains("memory.free")
            || c.contains("utilization.gpu")
            || c == "name"
            || c.starts_with("name ")
    });
    if !has_header_kw {
        return None;
    }
    let mut map = CsvColumnMap {
        name_idx: 0,
        total_idx: 1,
        used_idx: None,
        free_idx: None,
        util_idx: None,
    };
    for (idx, col) in lower_cols.iter().enumerate() {
        if col == "name" || col.starts_with("name ") {
            map.name_idx = idx;
        } else if col.contains("memory.total") {
            map.total_idx = idx;
        } else if col.contains("memory.used") {
            map.used_idx = Some(idx);
        } else if col.contains("memory.free") {
            map.free_idx = Some(idx);
        } else if col.contains("utilization.gpu") {
            map.util_idx = Some(idx);
        }
    }
    Some(map)
}

/// Parses single-GPU or multi-GPU `nvidia-smi --format=csv` telemetry output and aggregates VRAM.
pub fn parse_nvidia_smi_summary(csv_output: &str) -> Option<NvidiaSmiSummary> {
    let mut col_map = CsvColumnMap::default();
    let mut saw_first_line = false;
    let mut gpus: Vec<GpuDeviceTelemetry> = Vec::new();

    for raw_line in csv_output.lines() {
        let line = raw_line.trim();
        if line.is_empty() {
            continue;
        }
        let parts: Vec<&str> = line.split(',').map(|p| p.trim()).collect();
        if !saw_first_line {
            saw_first_line = true;
            if let Some(detected) = detect_csv_header(&parts) {
                col_map = detected;
                continue;
            }
        }
        if parts.len() <= col_map.total_idx {
            continue;
        }
        let name = parts
            .get(col_map.name_idx)
            .map(|s| s.trim())
            .filter(|s| !s.is_empty())
            .unwrap_or("NVIDIA GPU")
            .to_string();
        let total_mb = match parse_nvidia_smi_metric_mb(parts[col_map.total_idx]) {
            Some(v) => v,
            None => continue,
        };

        let parsed_used = col_map
            .used_idx
            .and_then(|idx| parts.get(idx))
            .and_then(|s| parse_nvidia_smi_metric_mb(s));
        let parsed_free = col_map
            .free_idx
            .and_then(|idx| parts.get(idx))
            .and_then(|s| parse_nvidia_smi_metric_mb(s));

        let (used_mb, free_mb) = match (parsed_used, parsed_free) {
            (Some(u), Some(f)) => (u.min(total_mb), f.min(total_mb)),
            (Some(u), None) => {
                let clamped_u = u.min(total_mb);
                (clamped_u, total_mb.saturating_sub(clamped_u))
            }
            (None, Some(f)) => {
                let clamped_f = f.min(total_mb);
                (total_mb.saturating_sub(clamped_f), clamped_f)
            }
            (None, None) => continue,
        };

        let gpu_util_pct = col_map
            .util_idx
            .and_then(|idx| parts.get(idx))
            .and_then(|s| parse_nvidia_smi_pct(s));

        gpus.push(GpuDeviceTelemetry {
            name,
            vram_total_mb: total_mb,
            vram_used_mb: used_mb,
            vram_free_mb: free_mb,
            gpu_util_pct,
        });
    }

    if gpus.is_empty() {
        return None;
    }

    let gpu_count = gpus.len();
    let vram_total_mb: usize = gpus.iter().map(|g| g.vram_total_mb).sum();
    let vram_used_mb: usize = gpus.iter().map(|g| g.vram_used_mb).sum();
    let vram_free_mb: usize = gpus.iter().map(|g| g.vram_free_mb).sum();
    let vram_used_pct = if vram_total_mb > 0 {
        ((vram_used_mb as f64 / vram_total_mb as f64) * 1000.0).round() / 10.0
    } else {
        0.0
    };

    let util_samples: Vec<f64> = gpus.iter().filter_map(|g| g.gpu_util_pct).collect();
    let avg_gpu_util_pct = if util_samples.is_empty() {
        0.0
    } else {
        let sum: f64 = util_samples.iter().sum();
        ((sum / util_samples.len() as f64) * 10.0).round() / 10.0
    };

    let gpu_name = if gpu_count == 1 {
        gpus[0].name.clone()
    } else if gpus.iter().all(|g| g.name == gpus[0].name) {
        format!("{}x {}", gpu_count, gpus[0].name)
    } else {
        let mut unique_names: Vec<&str> = Vec::new();
        for g in &gpus {
            if !unique_names.contains(&g.name.as_str()) {
                unique_names.push(g.name.as_str());
            }
        }
        format!("{}x GPUs ({})", gpu_count, unique_names.join(" + "))
    };

    Some(NvidiaSmiSummary {
        gpu_name,
        gpu_count,
        vram_total_mb,
        vram_used_mb,
        vram_free_mb,
        vram_used_pct,
        avg_gpu_util_pct,
        gpus,
    })
}

/// Parses `nvidia-smi` CSV telemetry into an aggregated `HardwareTelemetry` snapshot.
pub fn parse_nvidia_smi_csv(csv_output: &str) -> Option<HardwareTelemetry> {
    HardwareTelemetry::from_nvidia_smi_csv(csv_output)
}

impl HardwareTelemetry {
    /// Builds an aggregated `HardwareTelemetry` from single- or multi-GPU `nvidia-smi` CSV output.
    pub fn from_nvidia_smi_csv(csv_output: &str) -> Option<Self> {
        let summary = parse_nvidia_smi_summary(csv_output)?;
        Some(Self {
            gpu_name: summary.gpu_name,
            vram_total_mb: summary.vram_total_mb,
            vram_used_mb: summary.vram_used_mb,
            vram_used_pct: summary.vram_used_pct,
            nvme_queue_depth: 1,
            ram_used_pct: 0.0,
            active_local_jobs: 0,
            pcie_bandwidth_gbps: 15.75,
        })
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DispatchPlan {
    pub route: String,
    pub recommended_tier: String,
    pub max_token_budget: usize,
    pub throttle_delay_ms: u64,
    pub vram_pressure: String,
    pub io_pressure: String,
    pub health_score: u8,
    pub recommended_workers: usize,
    pub reason: String,
}

pub fn evaluate_hardware_dispatch(
    telemetry: &HardwareTelemetry,
    task_weight: TaskWeight,
    requested_tokens: usize,
) -> DispatchPlan {
    let vram_pct = if telemetry.vram_used_pct > 0.0 {
        telemetry.vram_used_pct
    } else if telemetry.vram_total_mb > 0 {
        (telemetry.vram_used_mb as f64 / telemetry.vram_total_mb as f64) * 100.0
    } else {
        0.0
    };

    let high_vram = vram_pct >= 85.0 || telemetry.ram_used_pct >= 90.0;
    let medium_vram = !high_vram && (vram_pct >= 70.0 || telemetry.active_local_jobs >= 3);
    let high_io = telemetry.nvme_queue_depth >= 16;

    let vram_pressure = if high_vram {
        "critical"
    } else if medium_vram {
        "elevated"
    } else {
        "nominal"
    };
    let io_pressure = if high_io { "saturated" } else { "nominal" };
    let vram_penalty = (vram_pct * 0.55).round() as u8;
    let io_penalty = (telemetry.nvme_queue_depth.min(25) * 2) as u8;
    let health_score = 100u8.saturating_sub(vram_penalty.saturating_add(io_penalty).min(95));
    let recommended_workers = if high_vram || high_io {
        1
    } else if medium_vram {
        2
    } else {
        4
    };

    if high_vram || (high_io && task_weight == TaskWeight::HeavyAstSynthesis) {
        let (route, tier, cap, msg) = match task_weight {
            TaskWeight::LightVerify => (
                ComputeRoute::Local,
                ElasticCompressionTier::SignatureOnly,
                requested_tokens.min(4_096),
                "VRAM/IO near ceiling: keeping lightweight firewall verification local in SignatureOnly tier.",
            ),
            TaskWeight::StandardSkeleton => (
                ComputeRoute::Hybrid,
                ElasticCompressionTier::SignatureOnly,
                requested_tokens.min(8_192),
                "VRAM/IO pressure detected: downshifting context to SignatureOnly and enabling Hybrid overflow.",
            ),
            TaskWeight::HeavyAstSynthesis => (
                ComputeRoute::Cloud,
                ElasticCompressionTier::SmartSkeleton,
                requested_tokens.min(32_000),
                "Local VRAM/NVMe saturated: offloading heavy synthesis to Cloud agent while pruning AST cleanly.",
            ),
        };
        return DispatchPlan {
            route: route.as_str().to_string(),
            recommended_tier: tier.as_str().to_string(),
            max_token_budget: cap,
            throttle_delay_ms: if high_io { 75 } else { 25 },
            vram_pressure: vram_pressure.to_string(),
            io_pressure: io_pressure.to_string(),
            health_score,
            recommended_workers,
            reason: msg.to_string(),
        };
    }

    if medium_vram {
        return DispatchPlan {
            route: ComputeRoute::Local.as_str().to_string(),
            recommended_tier: ElasticCompressionTier::SmartSkeleton.as_str().to_string(),
            max_token_budget: requested_tokens.min(16_384),
            throttle_delay_ms: 10,
            vram_pressure: vram_pressure.to_string(),
            io_pressure: io_pressure.to_string(),
            health_score,
            recommended_workers,
            reason: "Elevated GPU/job load: compacting local payload to SmartSkeleton to preserve latency.".to_string(),
        };
    }

    DispatchPlan {
        route: ComputeRoute::Local.as_str().to_string(),
        recommended_tier: ElasticCompressionTier::FullBody.as_str().to_string(),
        max_token_budget: requested_tokens.max(1_024),
        throttle_delay_ms: 0,
        vram_pressure: "nominal".to_string(),
        io_pressure: io_pressure.to_string(),
        health_score,
        recommended_workers,
        reason: "Hardware headroom abundant: executing locally at full precision.".to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_vram_pressure_offloads_heavy_and_keeps_verify_local() {
        let hot = HardwareTelemetry {
            gpu_name: "RTX 3060 12GB".to_string(),
            vram_total_mb: 12288,
            vram_used_mb: 11200,
            vram_used_pct: 91.1,
            nvme_queue_depth: 20,
            ram_used_pct: 68.0,
            active_local_jobs: 4,
            pcie_bandwidth_gbps: 15.75,
        };

        let heavy = evaluate_hardware_dispatch(&hot, TaskWeight::HeavyAstSynthesis, 64_000);
        assert_eq!(heavy.route, "cloud");
        assert_eq!(heavy.vram_pressure, "critical");
        assert!(heavy.health_score < 40);
        assert_eq!(heavy.recommended_workers, 1);

        let verify = evaluate_hardware_dispatch(&hot, TaskWeight::LightVerify, 8_192);
        assert_eq!(verify.route, "local");
        assert_eq!(verify.recommended_tier, "signature_only");
    }

    #[test]
    fn test_cool_gpu_schedules_local_full_body() {
        let cool = HardwareTelemetry {
            gpu_name: "RTX 4060 8GB".to_string(),
            vram_total_mb: 8192,
            vram_used_mb: 1800,
            vram_used_pct: 22.0,
            nvme_queue_depth: 2,
            ram_used_pct: 40.0,
            active_local_jobs: 1,
            pcie_bandwidth_gbps: 15.75,
        };
        let plan = evaluate_hardware_dispatch(&cool, TaskWeight::HeavyAstSynthesis, 32_000);
        assert_eq!(plan.route, "local");
        assert_eq!(plan.recommended_tier, "full_body");
    }

    #[test]
    fn test_nvidia_smi_csv_single_gpu_compatibility() {
        let single_csv = "NVIDIA GeForce RTX 4090, 24564, 4912, 18\n";
        let summary = parse_nvidia_smi_summary(single_csv).expect("single GPU should parse");
        assert_eq!(summary.gpu_count, 1);
        assert_eq!(summary.gpu_name, "NVIDIA GeForce RTX 4090");
        assert_eq!(summary.vram_total_mb, 24564);
        assert_eq!(summary.vram_used_mb, 4912);
        assert_eq!(summary.vram_free_mb, 19652);
        assert!((summary.vram_used_pct - 20.0).abs() < 0.1);
        assert!((summary.avg_gpu_util_pct - 18.0).abs() < 0.1);

        let tel = HardwareTelemetry::from_nvidia_smi_csv(single_csv).expect("telemetry should parse");
        assert_eq!(tel.gpu_name, "NVIDIA GeForce RTX 4090");
        assert_eq!(tel.vram_total_mb, 24564);
        assert_eq!(tel.vram_used_mb, 4912);
    }

    #[test]
    fn test_nvidia_smi_csv_multi_gpu_aggregation() {
        let multi_csv = "\
NVIDIA A100-SXM4-80GB, 81920, 40960, 50
NVIDIA A100-SXM4-80GB, 81920, 20480, 30
";
        let summary = parse_nvidia_smi_summary(multi_csv).expect("multi GPU should parse");
        assert_eq!(summary.gpu_count, 2);
        assert_eq!(summary.gpu_name, "2x NVIDIA A100-SXM4-80GB");
        assert_eq!(summary.vram_total_mb, 163840);
        assert_eq!(summary.vram_used_mb, 61440);
        assert_eq!(summary.vram_free_mb, 102400);
        assert!((summary.vram_used_pct - 37.5).abs() < 0.1);
        assert!((summary.avg_gpu_util_pct - 40.0).abs() < 0.1);

        let headered_heterogeneous = "\
name, memory.total [MiB], memory.free [MiB], memory.used [MiB], utilization.gpu [%]
NVIDIA RTX 4090, 24564 MiB, 20000 MiB, 4564 MiB, 10 %
NVIDIA L4, 23034 MiB, 20000 MiB, 3034 MiB, [N/A]
";
        let het = parse_nvidia_smi_summary(headered_heterogeneous).expect("headered CSV should parse");
        assert_eq!(het.gpu_count, 2);
        assert_eq!(het.vram_total_mb, 47598);
        assert_eq!(het.vram_free_mb, 40000);
        assert_eq!(het.vram_used_mb, 7598);
        assert!(het.gpu_name.contains("NVIDIA RTX 4090"));
        assert!(het.gpu_name.contains("NVIDIA L4"));
        assert!((het.avg_gpu_util_pct - 10.0).abs() < 0.1);

        assert!(parse_nvidia_smi_csv("NVIDIA-SMI has failed").is_none());
    }
}
