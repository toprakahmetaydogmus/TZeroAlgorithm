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
}
