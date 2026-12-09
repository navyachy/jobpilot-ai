"use client";

import { useEffect, useState } from "react";

import { onSlowRequests } from "@/lib/api";

/** Shown while the free-plan backend wakes up after a quiet spell. */
export default function WakeNotice() {
  const [slow, setSlow] = useState(false);

  useEffect(() => onSlowRequests(setSlow), []);

  if (!slow) return null;
  return (
    <div className="wake-notice" role="status">
      <span className="loading-dot" aria-hidden="true" />
      Waking up JobPilot. On the free plan this can take up to a minute after a quiet spell.
    </div>
  );
}