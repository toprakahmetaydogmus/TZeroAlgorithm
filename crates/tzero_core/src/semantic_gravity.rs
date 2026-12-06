// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)

//! Semantic Gravity Hot-Spot Bundling & Elastic Token Budget Auction Engine.
//!
//! 1. **Elastic AST Compression:** Profiles the target model context window
//!    (e.g., local Qwen 8K/32K vs Claude 200K vs Gemini 1M) and auctions tokens
//!    across competing AST nodes weighted by Semantic Gravity and PageRank centrality.
//! 2. **Semantic Gravity & Super-Package Coalescing:** Tracks cross-agent symbol/file
//!    queries within a 10-minute sliding window. Once `>= 5` distinct agents query a
//!    node inside the window, it is promoted to a `hot_spot` gravity center and
//!    coalesced with connected sub-nodes into an in-memory Super-Package.

use std::collections::{HashMap, HashSet};
use serde::{Deserialize, Serialize};

use crate::ast_pruner::{detect_language, prune_code};
use crate::tokenizer::count_tokens;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum ElasticCompressionTier {
    FullBody,
    SmartSkeleton,
    SignatureOnly,
}

impl ElasticCompressionTier {
    pub fn as_str(&self) -> &'static str {
        match self {
            ElasticCompressionTier::FullBody => "full_body",
            ElasticCompressionTier::SmartSkeleton => "smart_skeleton",
            ElasticCompressionTier::SignatureOnly => "signature_only",
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ModelWindowProfile {
    pub model_name: String,
    pub context_window_tokens: usize,
    pub effective_input_budget: usize,
    pub preferred_tier: ElasticCompressionTier,
}

impl ModelWindowProfile {
    pub fn from_model(model_name: &str, override_budget: Option<usize>) -> Self {
        let low = model_name.trim().to_lowercase();
        let is_nvidia_nim = low.contains("nemotron") || low.contains("nvidia") || low.contains("nim");
        let window = if low.contains("1m") || low.contains("gemini") {
            1_000_000
        } else if low.contains("256k") || (is_nvidia_nim && low.contains("ultra")) {
            256_000
        } else if low.contains("200k") || low.contains("claude") || low.contains("opus") || low.contains("sonnet") {
            200_000
        } else if is_nvidia_nim || low.contains("128k") || low.contains("gpt-4") || low.contains("o1") || low.contains("o3") {
            128_000
        } else if low.contains("64k") || low.contains("deepseek") {
            64_000
        } else if low.contains("32k") {
            32_000
        } else if low.contains("8k") || low.contains("local") || low.contains("qwen") || low.contains("llama") {
            8_192
        } else {
            32_000
        };

        let budget = override_budget.unwrap_or((window * 70) / 100).max(512);
        let preferred_tier = if budget >= 100_000 {
            ElasticCompressionTier::FullBody
        } else if budget >= 20_000 {
            ElasticCompressionTier::SmartSkeleton
        } else {
            ElasticCompressionTier::SignatureOnly
        };

        Self {
            model_name: model_name.trim().to_string(),
            context_window_tokens: window,
            effective_input_budget: budget,
            preferred_tier,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GravityQueryEvent {
    pub node_id: String,
    pub agent_id: String,
    pub timestamp_secs: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SuperPackage {
    pub center_node: String,
    pub distinct_agents: usize,
    pub query_count: usize,
    pub is_hot_spot: bool,
    pub included_nodes: Vec<String>,
    pub merged_bytes: usize,
}

#[derive(Debug, Clone, Default)]
pub struct SemanticGravityTracker {
    pub window_secs: u64,
    pub hotspot_threshold: usize,
    events: HashMap<String, Vec<GravityQueryEvent>>,
    adjacency: HashMap<String, Vec<String>>,
    hot_packages: HashMap<String, SuperPackage>,
}

impl SemanticGravityTracker {
    pub fn new(window_secs: u64, hotspot_threshold: usize) -> Self {
        Self {
            window_secs: window_secs.max(1),
            hotspot_threshold: hotspot_threshold.max(1),
            events: HashMap::new(),
            adjacency: HashMap::new(),
            hot_packages: HashMap::new(),
        }
    }

    pub fn set_neighbors(&mut self, node_id: &str, neighbors: Vec<String>) {
        self.adjacency.insert(node_id.to_string(), neighbors);
    }

    pub fn record_query(
        &mut self,
        node_id: &str,
        agent_id: &str,
        timestamp_secs: u64,
        node_sizes: &HashMap<String, usize>,
    ) -> SuperPackage {
        let cutoff = timestamp_secs.saturating_sub(self.window_secs);
        let entry = self.events.entry(node_id.to_string()).or_default();
        entry.retain(|ev| ev.timestamp_secs >= cutoff);
        entry.push(GravityQueryEvent {
            node_id: node_id.to_string(),
            agent_id: agent_id.to_string(),
            timestamp_secs,
        });

        let distinct: HashSet<&str> = entry.iter().map(|e| e.agent_id.as_str()).collect();
        let distinct_agents = distinct.len();
        let query_count = entry.len();
        let is_hot = distinct_agents >= self.hotspot_threshold || query_count >= (self.hotspot_threshold * 2);

        let mut included = vec![node_id.to_string()];
        if is_hot {
            if let Some(nbrs) = self.adjacency.get(node_id) {
                for n in nbrs {
                    if !included.contains(n) {
                        included.push(n.clone());
                    }
                }
            }
        }
        let merged_bytes: usize = included
            .iter()
            .map(|id| node_sizes.get(id).copied().unwrap_or(512))
            .sum();

        let pkg = SuperPackage {
            center_node: node_id.to_string(),
            distinct_agents,
            query_count,
            is_hot_spot: is_hot,
            included_nodes: included,
            merged_bytes,
        };
        if is_hot {
            self.hot_packages.insert(node_id.to_string(), pkg.clone());
        }
        pkg
    }

    pub fn gravity_boost(&self, node_id: &str) -> f64 {
        if let Some(pkg) = self.hot_packages.get(node_id) {
            return 2.0 + (pkg.distinct_agents as f64 * 0.25);
        }
        let q = self.events.get(node_id).map(|v| v.len()).unwrap_or(0);
        1.0 + (q as f64 * 0.1)
    }

    pub fn hot_spots(&self) -> Vec<SuperPackage> {
        let mut items: Vec<SuperPackage> = self.hot_packages.values().cloned().collect();
        items.sort_by(|a, b| b.distinct_agents.cmp(&a.distinct_agents).then(a.center_node.cmp(&b.center_node)));
        items
    }
}

/// Deterministic two-hash Bloom filter for sub-microsecond AST symbol negative checks.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SymbolBloomFilter {
    pub num_bits: usize,
    pub item_count: usize,
    bits: Vec<u64>,
}

impl SymbolBloomFilter {
    pub fn from_symbols(symbols: &[String]) -> Self {
        let cap = (symbols.len().max(16) * 12).max(256);
        let words = cap.div_ceil(64);
        let num_bits = words * 64;
        let mut bf = Self {
            num_bits,
            item_count: 0,
            bits: vec![0u64; words],
        };
        for s in symbols {
            bf.insert(s);
        }
        bf
    }

    #[inline]
    fn hash_pair(bytes: &[u8]) -> (usize, usize) {
        let h1 = crate::fnv1a_hash64_bytes(bytes);
        let mut h2 = h1.wrapping_mul(0x9e3779b97f4a7c15);
        h2 ^= h2 >> 30;
        h2 = h2.wrapping_mul(0xbf58476d1ce4e5b9);
        (h1 as usize, h2 as usize)
    }

    pub fn insert(&mut self, sym: &str) {
        let (h1, h2) = Self::hash_pair(sym.as_bytes());
        for k in 0..3usize {
            let idx = (h1.wrapping_add(k.wrapping_mul(h2))) % self.num_bits;
            self.bits[idx / 64] |= 1u64 << (idx % 64);
        }
        self.item_count += 1;
    }

    pub fn might_contain(&self, sym: &str) -> bool {
        if self.num_bits == 0 {
            return false;
        }
        let (h1, h2) = Self::hash_pair(sym.as_bytes());
        for k in 0..3usize {
            let idx = (h1.wrapping_add(k.wrapping_mul(h2))) % self.num_bits;
            if (self.bits[idx / 64] & (1u64 << (idx % 64))) == 0 {
                return false;
            }
        }
        true
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuctionNodeInput {
    pub node_id: String,
    pub path: String,
    pub source: String,
    pub centrality: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AuctionAllocation {
    pub node_id: String,
    pub path: String,
    pub tier_used: String,
    pub gravity_score: f64,
    pub raw_tokens: usize,
    pub allocated_tokens: usize,
    pub compressed_source: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TokenAuctionReport {
    pub model_name: String,
    pub context_window_tokens: usize,
    pub budget_tokens: usize,
    pub used_tokens: usize,
    pub raw_total_tokens: usize,
    pub savings_pct: f64,
    pub allocations: Vec<AuctionAllocation>,
    pub hot_spots: Vec<SuperPackage>,
}

/// Extracts declaration/signature-only lines from source code for ultra-compact local model windows.
pub fn extract_signature_only(source: &str) -> String {
    let mut out = Vec::new();
    for line in source.lines() {
        let tr = line.trim();
        if tr.starts_with("def ")
            || tr.starts_with("async def ")
            || tr.starts_with("class ")
            || tr.starts_with("pub fn ")
            || tr.starts_with("fn ")
            || tr.starts_with("pub struct ")
            || tr.starts_with("struct ")
            || tr.starts_with("export function ")
            || tr.starts_with("export interface ")
            || tr.starts_with("export class ")
            || tr.starts_with("func ")
            || tr.starts_with("from ")
            || tr.starts_with("import ")
        {
            out.push(line.to_string());
        }
    }
    if out.is_empty() {
        source.lines().take(5).collect::<Vec<_>>().join("\n")
    } else {
        out.join("\n")
    }
}

/// Runs Token Budget Auction across nodes according to model profile, semantic gravity, and budget cap.
pub fn run_token_budget_auction(
    model_name: &str,
    nodes: &[AuctionNodeInput],
    tracker: &SemanticGravityTracker,
    hard_budget_override: Option<usize>,
) -> TokenAuctionReport {
    let profile = ModelWindowProfile::from_model(model_name, hard_budget_override);
    let mut ranked: Vec<(&AuctionNodeInput, f64)> = nodes
        .iter()
        .map(|n| {
            let boost = tracker.gravity_boost(&n.node_id);
            let score = (n.centrality.max(0.1)) * boost;
            (n, score)
        })
        .collect();
    ranked.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));

    let mut remaining = profile.effective_input_budget;
    let mut used_tokens = 0usize;
    let mut raw_total = 0usize;
    let mut allocations = Vec::with_capacity(ranked.len());

    for (node, score) in ranked {
        let raw_toks = count_tokens(&node.source, model_name).max(1);
        raw_total += raw_toks;
        let lang = detect_language(&node.path);

        let full_allowed = profile.preferred_tier == ElasticCompressionTier::FullBody && raw_toks <= remaining;
        let (tier, rendered) = if full_allowed {
            (ElasticCompressionTier::FullBody, node.source.clone())
        } else {
            let skel = prune_code(&node.source, lang);
            let skel_toks = count_tokens(&skel, model_name).max(1);
            if profile.preferred_tier != ElasticCompressionTier::SignatureOnly && skel_toks <= remaining {
                (ElasticCompressionTier::SmartSkeleton, skel)
            } else {
                (ElasticCompressionTier::SignatureOnly, extract_signature_only(&node.source))
            }
        };

        let mut alloc_toks = count_tokens(&rendered, model_name).max(1);
        let final_text = if alloc_toks > remaining && remaining >= 16 {
            let sig = extract_signature_only(&node.source);
            alloc_toks = count_tokens(&sig, model_name).min(remaining);
            sig
        } else {
            rendered
        };

        let charged = alloc_toks.min(remaining);
        remaining = remaining.saturating_sub(charged);
        used_tokens += charged;

        allocations.push(AuctionAllocation {
            node_id: node.node_id.clone(),
            path: node.path.clone(),
            tier_used: tier.as_str().to_string(),
            gravity_score: (score * 100.0).round() / 100.0,
            raw_tokens: raw_toks,
            allocated_tokens: charged,
            compressed_source: final_text,
        });
    }

    let savings_pct = if raw_total > 0 {
        ((raw_total.saturating_sub(used_tokens)) as f64 / raw_total as f64) * 100.0
    } else {
        0.0
    };

    TokenAuctionReport {
        model_name: profile.model_name,
        context_window_tokens: profile.context_window_tokens,
        budget_tokens: profile.effective_input_budget,
        used_tokens,
        raw_total_tokens: raw_total,
        savings_pct: (savings_pct * 10.0).round() / 10.0,
        allocations,
        hot_spots: tracker.hot_spots(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_elastic_compression_scales_with_model_window() {
        let mut source = String::from("def compute_heavy(x: int) -> int:\n");
        for i in 0..40 {
            source.push_str(&format!("    step_{i} = x + {i}\n"));
        }
        source.push_str("    return x\n");

        let nodes = vec![AuctionNodeInput {
            node_id: "compute_heavy".to_string(),
            path: "math.py".to_string(),
            source,
            centrality: 0.9,
        }];
        let tracker = SemanticGravityTracker::new(600, 5);

        let claude_rep = run_token_budget_auction("claude-200k", &nodes, &tracker, None);
        let qwen_rep = run_token_budget_auction("qwen-8k", &nodes, &tracker, None);

        assert_eq!(claude_rep.allocations[0].tier_used, "full_body");
        assert_eq!(qwen_rep.allocations[0].tier_used, "signature_only");
        assert!(qwen_rep.allocations[0].allocated_tokens < claude_rep.allocations[0].allocated_tokens);
    }

    #[test]
    fn test_semantic_gravity_promotes_hotspot_after_five_agents() {
        let mut tracker = SemanticGravityTracker::new(600, 5);
        tracker.set_neighbors("verify_jwt_session", vec!["decode_claims".to_string(), "load_jwks".to_string()]);
        let sizes = HashMap::from([
            ("verify_jwt_session".to_string(), 1200),
            ("decode_claims".to_string(), 800),
            ("load_jwks".to_string(), 600),
        ]);

        for i in 0..4 {
            let pkg = tracker.record_query("verify_jwt_session", &format!("agent-{i}"), 1000 + i as u64, &sizes);
            assert!(!pkg.is_hot_spot);
        }
        let pkg5 = tracker.record_query("verify_jwt_session", "agent-4", 1200, &sizes);
        assert!(pkg5.is_hot_spot);
        assert_eq!(pkg5.distinct_agents, 5);
        assert_eq!(pkg5.included_nodes.len(), 3);
        assert_eq!(pkg5.merged_bytes, 2600);
    }

    #[test]
    fn test_bloom_filter_never_has_false_negatives() {
        let syms = vec![
            "verify_jwt_session".to_string(),
            "compute_pipeline".to_string(),
            "ZeroLeakScanner".to_string(),
        ];
        let bf = SymbolBloomFilter::from_symbols(&syms);
        for s in &syms {
            assert!(bf.might_contain(s));
        }
        assert!(!bf.might_contain("completely_nonexistent_phantom_xyz_999"));
    }

    #[test]
    fn test_nvidia_nemotron_nim_profiles_resolve_before_llama() {
        let nemotron_llama = ModelWindowProfile::from_model("nvidia/llama-3.1-nemotron-70b-instruct", None);
        assert_eq!(nemotron_llama.context_window_tokens, 128_000);
        assert_eq!(nemotron_llama.effective_input_budget, 89_600);
        assert_eq!(nemotron_llama.preferred_tier, ElasticCompressionTier::SmartSkeleton);

        let nim_llama = ModelWindowProfile::from_model("nim/meta-llama-3.1-8b-instruct", None);
        assert_eq!(nim_llama.context_window_tokens, 128_000);

        let ultra_nemotron = ModelWindowProfile::from_model("nvidia/llama-3.1-nemotron-ultra-253b-v1", None);
        assert_eq!(ultra_nemotron.context_window_tokens, 256_000);
        assert_eq!(ultra_nemotron.preferred_tier, ElasticCompressionTier::FullBody);

        let nemotron_256k = ModelWindowProfile::from_model("nemotron-4-340b-256k", None);
        assert_eq!(nemotron_256k.context_window_tokens, 256_000);

        let plain_llama = ModelWindowProfile::from_model("meta-llama-3-8b-instruct", None);
        assert_eq!(plain_llama.context_window_tokens, 8_192);
        assert_eq!(plain_llama.preferred_tier, ElasticCompressionTier::SignatureOnly);
    }
}
