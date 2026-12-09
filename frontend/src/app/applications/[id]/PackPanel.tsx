"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError, apiJson } from "@/lib/api";
import type { Pack, PackAnswer, PackFlag } from "@/lib/packTypes";

function fieldLabel(field: string): string {
  if (field === "summary") return "Summary";
  if (field === "cover_letter") return "Cover letter";
  if (field.startsWith("answer_")) return `Answer ${Number(field.slice(7)) + 1}`;
  return field;
}

function flagReason(flag: PackFlag): string {
  const parts: string[] = [];
  if (flag.terms.length > 0) {
    parts.push(`uses ${flag.terms.map((t) => `"${t}"`).join(", ")}, which your profile doesn't say`);
  }
  if (flag.numbers.length > 0) {
    parts.push(`mentions ${flag.numbers.join(", ")}, which isn't in your profile`);
  }
  return parts.join("; ");
}

type DraftFieldProps = {
  label: string;
  value: string;
  tall?: boolean;
  onChange: (value: string) => void;
  onCopy: () => void;
};

function DraftField({ label, value, tall, onChange, onCopy }: DraftFieldProps) {
  return (
    <div className="draft-field">
      <div className="draft-head">
        <span className="draft-label">{label}</span>
        <button type="button" className="text-button" onClick={onCopy}>
          Copy
        </button>
      </div>
      <textarea
        className={tall ? "tall" : undefined}
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}

export default function PackPanel({ applicationId }: { applicationId: string }) {
  const path = `/api/applications/${encodeURIComponent(applicationId)}/pack`;
  const [pack, setPack] = useState<Pack | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [summary, setSummary] = useState("");
  const [coverLetter, setCoverLetter] = useState("");
  const [answers, setAnswers] = useState<PackAnswer[]>([]);
  const [working, setWorking] = useState<"writing" | "saving" | null>(null);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const [needsProfile, setNeedsProfile] = useState(false);

  function show(next: Pack | null) {
    setPack(next);
    setSummary(next?.summary ?? "");
    setCoverLetter(next?.cover_letter ?? "");
    setAnswers(next?.answers ?? []);
    setDirty(false);
  }

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const loadedPack = await apiJson<Pack | null>(path);
        if (active) show(loadedPack);
      } catch (err) {
        if (active) setErrorText(err instanceof Error ? err.message : "The pack didn't load.");
      } finally {
        if (active) setLoaded(true);
      }
    })();
    return () => {
      active = false;
    };
  }, [path]);

  async function write() {
    if (pack && !window.confirm("Write new drafts? Your current drafts will be replaced.")) return;
    setWorking("writing");
    setMessage(null);
    setErrorText(null);
    setNeedsProfile(false);
    try {
      show(await apiJson<Pack>(path, { method: "POST" }));
      setMessage("Drafts written. Read every line before you use them.");
    } catch (err) {
      if (err instanceof ApiError && (err.status === 403 || err.status === 409)) setNeedsProfile(true);
      setErrorText(err instanceof Error ? err.message : "Writing failed. Try again.");
    } finally {
      setWorking(null);
    }
  }

  async function saveEdits() {
    setWorking("saving");
    setMessage(null);
    setErrorText(null);
    try {
      show(
        await apiJson<Pack>(path, {
          method: "PUT",
          body: JSON.stringify({ summary, cover_letter: coverLetter, answers }),
        }),
      );
      setMessage("Your edits are saved and checked again.");
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Saving failed. Try again.");
    } finally {
      setWorking(null);
    }
  }

  async function copy(value: string, what: string) {
    try {
      await navigator.clipboard.writeText(value);
      setMessage(`${what} copied.`);
    } catch {
      setErrorText("Copying didn't work. Select the text and copy it yourself.");
    }
  }

  return (
    <section className="panel" aria-labelledby="pack-heading">
      <div className="card-head">
        <h2 id="pack-heading" className="display">Application pack</h2>
        {pack && (
          <span className="small">{pack.edited_by_user ? "Edited by you" : "Written by AI, unchecked by you"}</span>
        )}
      </div>

      {!loaded && (
        <p className="small" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading
        </p>
      )}

      {loaded && !pack && (
        <>
          <p className="small">
            A short summary, a cover letter and answers to three likely questions, written only
            from your confirmed profile. Anything that isn&apos;t backed by your profile is
            flagged for you to check.
          </p>
          <button className="btn" type="button" disabled={working !== null} onClick={write}>
            {working === "writing" ? "Writing your drafts" : "Write my application pack"}
          </button>
        </>
      )}

      {working === "writing" && (
        <p className="small" role="status">
          <span className="loading-dot" aria-hidden="true" />
          The AI is writing. This can take up to a minute.
        </p>
      )}

      {pack && (
        <>
          {(pack.flags.length > 0 || pack.placeholders.length > 0) && (
            <div className="review-box" role="note">
              {pack.flags.length > 0 && (
                <>
                  <strong>Check these before you use them</strong>
                  <ul>
                    {pack.flags.map((flag, index) => (
                      <li key={`${flag.field}-${index}`}>
                        <em>{fieldLabel(flag.field)}:</em> &ldquo;{flag.sentence}&rdquo; {flagReason(flag)}.
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {pack.placeholders.length > 0 && (
                <p>
                  <strong>Fill in:</strong> {pack.placeholders.join(", ")}
                </p>
              )}
            </div>
          )}
          {pack.flags.length === 0 && pack.placeholders.length === 0 && (
            <p className="notice notice-ok">
              Every sentence was checked against your profile. Still read it once before sending.
            </p>
          )}

          <DraftField
            label="Summary"
            value={summary}
            onChange={(value) => {
              setSummary(value);
              setDirty(true);
            }}
            onCopy={() => copy(summary, "Summary")}
          />
          <DraftField
            label="Cover letter"
            value={coverLetter}
            tall
            onChange={(value) => {
              setCoverLetter(value);
              setDirty(true);
            }}
            onCopy={() => copy(coverLetter, "Cover letter")}
          />
          {answers.map((item, index) => (
            <DraftField
              key={`${item.question}-${index}`}
              label={item.question}
              value={item.answer}
              onChange={(value) => {
                setAnswers((list) => list.map((x, i) => (i === index ? { ...x, answer: value } : x)));
                setDirty(true);
              }}
              onCopy={() => copy(item.answer, "Answer")}
            />
          ))}

          <div className="row">
            <button className="btn" type="button" disabled={!dirty || working !== null} onClick={saveEdits}>
              {working === "saving" ? "Saving" : "Save my edits"}
            </button>
            <button className="btn btn-quiet" type="button" disabled={working !== null} onClick={write}>
              Write again
            </button>
          </div>
        </>
      )}

      {message && <p className="notice notice-ok" role="status">{message}</p>}
      {errorText && (
        <p className="notice notice-error" role="alert">
          {errorText} {needsProfile && <Link href="/profile">Open Profile</Link>}
        </p>
      )}
    </section>
  );
}