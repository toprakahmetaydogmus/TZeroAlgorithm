"""
Tests for T-Zero Polyglot Signature Extractor and Token Reducer.
Validates zero-cost AST/regex signature extraction across TypeScript, Go, Rust, Java, C#, and C++.
"""

import unittest
from tzero.tzero_v3 import PolyglotSignatureExtractor, TokenReducer


class TestPolyglotSignatureExtractor(unittest.TestCase):
    def setUp(self):
        self.extractor = PolyglotSignatureExtractor()

    def test_typescript_extraction(self):
        ts_code = """
import { Injectable, Logger } from '@nestjs/common';
import * as fs from 'fs';

export interface UserSession {
    id: string;
    token: string;
    expiresAt: Date;
}

export type Role = 'ADMIN' | 'USER' | 'GUEST';

@Injectable()
export class AuthService {
    private readonly logger = new Logger(AuthService.name);

    constructor(private readonly userRepo: UserRepository) {
        this.logger.log('AuthService initialized');
    }

    async validateToken(token: string): Promise<UserSession | null> {
        let decoded = null;
        for (let i = 0; i < 100; i++) {
            decoded = doHeavyWork(token, i);
        }
        return decoded;
    }

    public static hashPassword(raw: string): string {
        return "hashed_" + raw;
    }
}
"""
        result = self.extractor.extract("service.ts", ts_code)
        self.assertIn("export interface UserSession", result)
        self.assertIn("export type Role", result)
        self.assertIn("export class AuthService", result)
        self.assertIn("async validateToken", result)
        self.assertIn("hashPassword", result)
        # Verify internal implementation loops are pruned
        self.assertNotIn("for (let i = 0; i < 100; i++)", result)

    def test_go_extraction(self):
        go_code = """
package worker

import (
    "context"
    "fmt"
    "time"
)

type WorkerConfig struct {
    MaxRetries int
    Timeout    time.Duration
}

type Processor interface {
    Process(ctx context.Context, data []byte) error
}

func NewWorker(cfg WorkerConfig) *Worker {
    return &Worker{cfg: cfg}
}

func (w *Worker) Start(ctx context.Context) error {
    for {
        select {
        case <-ctx.Done():
            return ctx.Err()
        default:
            time.Sleep(100 * time.Millisecond)
        }
    }
}
"""
        result = self.extractor.extract("worker.go", go_code)
        self.assertIn("package worker", result)
        self.assertIn("type WorkerConfig struct", result)
        self.assertIn("type Processor interface", result)
        self.assertIn("func NewWorker", result)
        self.assertIn("func (w *Worker) Start", result)
        self.assertNotIn("time.Sleep(100 * time.Millisecond)", result)

    def test_rust_extraction(self):
        rust_code = """
use std::sync::Arc;
use std::collections::HashMap;

pub struct CacheManager<T> {
    store: Arc<HashMap<String, T>>,
    ttl: u64,
}

pub trait Cacheable {
    fn key(&self) -> String;
}

impl<T> CacheManager<T> {
    pub fn new(ttl: u64) -> Self {
        Self {
            store: Arc::new(HashMap::new()),
            ttl,
        }
    }

    pub async fn get(&self, key: &str) -> Option<T> {
        // internal lookup
        let found = self.store.get(key);
        found.cloned()
    }
}
"""
        result = self.extractor.extract("cache.rs", rust_code)
        self.assertIn("pub struct CacheManager", result)
        self.assertIn("pub trait Cacheable", result)
        self.assertIn("impl<T> CacheManager", result)
        self.assertIn("pub fn new", result)
        self.assertIn("pub async fn get", result)
        self.assertNotIn("let found = self.store.get(key);", result)

    def test_java_extraction(self):
        java_code = """
package com.tzero.security;

import java.util.List;
import java.util.Map;

public class SecurityAuditor implements Auditor {
    private final String secretKey;

    public SecurityAuditor(String secretKey) {
        this.secretKey = secretKey;
    }

    @Override
    public boolean auditRequest(String payload) {
        int hash = payload.hashCode();
        return hash > 0;
    }

    protected void cleanUp() {
        System.out.println("Cleaning up");
    }
}
"""
        result = self.extractor.extract("SecurityAuditor.java", java_code)
        self.assertIn("package com.tzero.security;", result)
        self.assertIn("public class SecurityAuditor", result)
        self.assertIn("public SecurityAuditor", result)
        self.assertIn("public boolean auditRequest", result)
        self.assertNotIn("int hash = payload.hashCode();", result)

    def test_csharp_extraction(self):
        csharp_code = """
using System;
using System.Threading.Tasks;

namespace TZero.Engine
{
    public interface ITokenOptimizer
    {
        Task<int> OptimizeAsync(string code);
    }

    public class TokenOptimizer : ITokenOptimizer
    {
        public async Task<int> OptimizeAsync(string code)
        {
            var tokens = code.Split(' ');
            await Task.Delay(10);
            return tokens.Length;
        }
    }
}
"""
        result = self.extractor.extract("TokenOptimizer.cs", csharp_code)
        self.assertIn("namespace TZero.Engine", result)
        self.assertIn("public interface ITokenOptimizer", result)
        self.assertIn("public class TokenOptimizer", result)
        self.assertIn("public async Task<int> OptimizeAsync", result)
        self.assertNotIn("var tokens = code.Split(' ');", result)

    def test_cpp_extraction(self):
        cpp_code = """
#include <iostream>
#include <vector>
#include <string>

namespace TZero {
    class Lexer {
    public:
        Lexer(const std::string& input);
        std::vector<std::string> tokenize();
    private:
        std::string source;
    };
}
"""
        result = self.extractor.extract("lexer.hpp", cpp_code)
        self.assertIn("#include <iostream>", result)
        self.assertIn("class Lexer", result)
        self.assertIn("tokenize()", result)

    def test_kotlin_extraction(self):
        kt_code = """
package com.tzero.mobile

import android.os.Bundle
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

data class UserSession(val id: String, val token: String)

interface UserRepository {
    suspend fun getSession(id: String): UserSession?
}

@Inject
class AuthViewModel(private val repo: UserRepository) {
    val isAuthenticated: Boolean = true

    suspend fun login(credentials: Map<String, String>): Result<UserSession> {
        var retries = 0
        for (i in 0..100) {
            retries += i
        }
        return Result.success(UserSession("1", "xyz"))
    }

    fun logout() = repo.clear()
}
"""
        result = self.extractor.extract("AuthViewModel.kt", kt_code)
        self.assertIn("package com.tzero.mobile", result)
        self.assertIn("data class UserSession", result)
        self.assertIn("interface UserRepository", result)
        self.assertIn("class AuthViewModel", result)
        self.assertIn("suspend fun login", result)
        self.assertIn("fun logout()", result)
        self.assertNotIn("for (i in 0..100)", result)

    def test_swift_extraction(self):
        swift_code = """
import SwiftUI
import Combine

public struct UserProfile: Identifiable, Codable {
    public let id: UUID
    public var username: String
}

protocol AuthenticationServiceProtocol {
    func authenticate(token: String) async throws -> UserProfile
}

@MainActor
final class ProfileViewModel: ObservableObject {
    @Published var currentUser: UserProfile?
    private let authService: AuthenticationServiceProtocol

    init(authService: AuthenticationServiceProtocol) {
        self.authService = authService
    }

    func loadProfile() async {
        for attempt in 0..<100 {
            doHeavyWork(attempt)
        }
    }
}
"""
        result = self.extractor.extract("ProfileViewModel.swift", swift_code)
        self.assertIn("import SwiftUI", result)
        self.assertIn("struct UserProfile", result)
        self.assertIn("protocol AuthenticationServiceProtocol", result)
        self.assertIn("class ProfileViewModel", result)
        self.assertIn("init(authService", result)
        self.assertIn("func loadProfile()", result)
        self.assertNotIn("for attempt in 0..<100", result)


class TestTokenReducerPolyglot(unittest.TestCase):
    def test_csharp_preserves_properties_and_multiline_signatures(self):
        from tzero.tzero_polyglot import PolyglotTokenReducer

        source = """namespace Example;
public class PanelViewModel
{
    public string Title { get; private set; } = DefaultTitle();
    public string Label => ComputeLabel();
    public int Count { get => ReadCount(); set { WriteCount(value); } }
    public void Open(
        string path,
        bool readOnly = false)
    {
        LoadInternal(path, readOnly);
    }
}
"""
        cli_reduced = TokenReducer.reduce(source, "PanelViewModel.cs", mode="ultra")
        package_reduced = PolyglotTokenReducer.reduce_code(source, "PanelViewModel.cs")
        self.assertEqual(cli_reduced, package_reduced)
        self.assertLess(len(cli_reduced), len(source))
        self.assertIn("public string Title { get; private set; }", cli_reduced)
        self.assertIn("public string Label => ...;", cli_reduced)
        self.assertIn("public int Count { get => ...; set { ... } }", cli_reduced)
        self.assertIn("public void Open(\n        string path,\n        bool readOnly = false)", cli_reduced)
        for implementation in ("DefaultTitle", "ComputeLabel", "ReadCount", "WriteCount", "LoadInternal"):
            self.assertNotIn(implementation, cli_reduced)
        self.assertEqual(TokenReducer.reduce(source, "PanelViewModel.cs", mode="none"), source)

    def test_reduce_polyglot_savings(self):
        long_ts = """
import { Controller, Get, Post, Body, Param } from '@nestjs/common';

export interface DataPayload {
    id: number;
    value: string;
}

@Controller('data')
export class DataController {
    @Get(':id')
    async getData(@Param('id') id: string): Promise<DataPayload> {
        // Very long processing
""" + "\n".join([f"        const x_{i} = {i} * 42; console.log(x_{i});" for i in range(150)]) + """
        return { id: 1, value: "test" };
    }

    @Post()
    createData(@Body() payload: DataPayload): boolean {
        return true;
    }
}
"""
        reduced, savings = TokenReducer.reduce_content("controller.ts", long_ts)
        self.assertGreater(savings, 60.0)
        self.assertIn("export class DataController", reduced)
        self.assertIn("async getData", reduced)
        self.assertNotIn("const x_50", reduced)

    def test_reduce_kotlin_and_swift_savings(self):
        long_kt = """
package com.app.analytics

class HeavyProcessor {
    fun processEvents() {
""" + "\n".join([f"        val event_{i} = calculate({i}); log(event_{i});" for i in range(120)]) + """
    }
}
"""
        reduced_kt, savings_kt = TokenReducer.reduce_content("HeavyProcessor.kt", long_kt)
        self.assertGreater(savings_kt, 60.0)
        self.assertIn("class HeavyProcessor", reduced_kt)
        self.assertNotIn("val event_50", reduced_kt)

        long_swift = """
import Foundation

class HeavySwiftManager {
    func runLoop() {
""" + "\n".join([f"        let item_{i} = transform({i})" for i in range(120)]) + """
    }
}
"""
        reduced_swift, savings_swift = TokenReducer.reduce_content("HeavySwiftManager.swift", long_swift)
        self.assertGreater(savings_swift, 60.0)
        self.assertIn("class HeavySwiftManager", reduced_swift)
        self.assertNotIn("let item_50", reduced_swift)

        # Test Ruby reduction via TokenReducer
        long_ruby = """
require 'json'

class HeavyRubyWorker
    def execute
""" + "\n".join([f"        run_step_{i}()" for i in range(100)]) + """
    end
end
"""
        reduced_rb, savings_rb = TokenReducer.reduce_content("HeavyRubyWorker.rb", long_ruby)
        self.assertGreater(savings_rb, 50.0)
        self.assertIn("class HeavyRubyWorker", reduced_rb)
        self.assertNotIn("run_step_50", reduced_rb)

        # Test PHP reduction via TokenReducer
        long_php = """<?php
namespace App\\Jobs;

class HeavyPhpJob {
    public function handle(): void {
""" + "\n".join([f"        $this->processItem({i});" for i in range(100)]) + """
    }
}
"""
        reduced_php, savings_php = TokenReducer.reduce_content("HeavyPhpJob.php", long_php)
        self.assertGreater(savings_php, 50.0)
        self.assertIn("class HeavyPhpJob", reduced_php)
        self.assertNotIn("processItem(50)", reduced_php)

        # Test Dart reduction via TokenReducer
        long_dart = """import 'package:flutter/material.dart';

class HeavyDartWidget {
    void buildComplexUI() {
""" + "\n".join([f"        renderNode({i});" for i in range(100)]) + """
    }
}
"""
        reduced_dart, savings_dart = TokenReducer.reduce_content("HeavyDartWidget.dart", long_dart)
        self.assertGreater(savings_dart, 50.0)
        self.assertIn("class HeavyDartWidget", reduced_dart)
        self.assertNotIn("renderNode(50)", reduced_dart)

        # Test Scala reduction via TokenReducer
        long_scala = """package com.app.pipeline

import scala.concurrent.Future

object HeavyPipeline {
    def execute() {
""" + "\n".join([f"        runJob({i})" for i in range(100)]) + """
    }
}
"""
        reduced_scala, savings_scala = TokenReducer.reduce_content("HeavyPipeline.scala", long_scala)
        self.assertGreater(savings_scala, 50.0)
        self.assertIn("object HeavyPipeline", reduced_scala)
        self.assertNotIn("runJob(50)", reduced_scala)

        # Test Elixir reduction via TokenReducer
        long_elixir = """defmodule HeavyElixirWorker do
    use GenServer

    def perform_all() do
""" + "\n".join([f"        dispatch({i})" for i in range(100)]) + """
    end
end
"""
        reduced_elixir, savings_elixir = TokenReducer.reduce_content("worker.ex", long_elixir)
        self.assertGreater(savings_elixir, 50.0)
        self.assertIn("defmodule HeavyElixirWorker do", reduced_elixir)
        self.assertNotIn("dispatch(50)", reduced_elixir)

    def test_java_multiline_method_no_ellipsis_literal(self):
        from tzero.tzero_polyglot import PolyglotTokenReducer
        java_code = (
            "public class Service {\n"
            "    public void execute(int count)\n"
            "    {\n"
            "        int x = count + 1;\n"
            "    }\n"
            "}\n"
        )
        reduced = PolyglotTokenReducer.reduce_java(java_code, mode="ultra")
        self.assertNotIn("Ellipsis", reduced)
        self.assertIn("public void execute(int count) { ... }", reduced)


if __name__ == '__main__':
    unittest.main()


