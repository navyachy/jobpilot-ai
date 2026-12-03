"use client";

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/config";

type HealthState =
  | { status: "loading" }
  | { status: "connected"; service: string; environment: string }
  | { status: "error"; message: string };

export default function HomePage() {
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

  useEffect(() => {
    let active = true;

    async function checkBackendHealth() {
      try {
        const response = await fetch(`${API_BASE_URL}/health`, {
          cache: "no-store",
        });
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const data = (await response.json()) as {
          status?: string;
          service?: string;
          environment?: string;
        };
        if (active && data.status === "ok") {
          setHealth({
            status: "connected",
            service: data.service ?? "backend",
            environment: data.environment ?? "unknown",
          });
        } else if (active) {
          setHealth({ status: "error", message: "Unexpected health payload" });
        }
      } catch (err) {
        if (active) {
          setHealth({
            status: "error",
            message: err instanceof Error ? err.message : "Connection failed",
          });
        }
      }
    }

    void checkBackendHealth();
    return () => {
      active = false;
    };
  }, []);

  return (
    <main
      style={{
        maxWidth: "720px",
        margin: "4rem auto",
        padding: "2rem",
        backgroundColor: "#ffffff",
        borderRadius: "12px",
        border: "1px solid #e2e8f0",
      }}
    >
      <h1 style={{ marginTop: 0 }}>JobPilot AI</h1>
      <p style={{ color: "#475569", lineHeight: 1.6 }}>
        Minimal Next.js + FastAPI application skeleton.
      </p>

      <section
        style={{
          marginTop: "1.5rem",
          padding: "1rem",
          borderRadius: "8px",
          backgroundColor: "#f1f5f9",
        }}
      >
        <p style={{ margin: "0 0 0.5rem 0" }}>
          <strong>Configured Backend API URL:</strong>{" "}
          <code>{API_BASE_URL}</code>
        </p>
        <p style={{ margin: 0 }}>
          <strong>Backend Health:</strong>{" "}
          {health.status === "loading" && "Checking..."}
          {health.status === "connected" &&
            `Connected (${health.service}, ${health.environment})`}
          {health.status === "error" &&
            `Unavailable (${health.message})`}
        </p>
      </section>
    </main>
  );
}
