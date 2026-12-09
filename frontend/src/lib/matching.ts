import { apiJson } from "@/lib/api";
import type { MatchingResult } from "@/lib/jobTypes";

type Progress = (result: MatchingResult, assessedSoFar: number) => void | Promise<void>;

/** Run matching in small batches until done, or until the AI is busy. */
export async function runMatching(
  onProgress?: Progress,
): Promise<{ result: MatchingResult; assessed: number }> {
  let assessed = 0;
  let result: MatchingResult | null = null;
  for (let round = 0; round < 20; round += 1) {
    result = await apiJson<MatchingResult>("/api/matching/run", { method: "POST" });
    assessed += result.fit_assessed;
    if (onProgress) await onProgress(result, assessed);
    if (result.remaining === 0 || result.fit_assessed === 0) break;
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  return { result: result as MatchingResult, assessed };
}