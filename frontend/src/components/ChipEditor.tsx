"use client";

import { useState, type KeyboardEvent } from "react";

type Props = {
    id: string;
    label: string;
    values: string[];
    placeholder: string;
    hint?: string;
    onAdd: (value: string) => void;
    onRemove: (index: number) => void;
};

export default function ChipEditor({ id, label, values, placeholder, hint, onAdd, onRemove }: Props) {
    const [draft, setDraft] = useState("");

    function add() {
        const value = draft.trim();
        if (value) {
            onAdd(value);
            setDraft("");
        }
    }

    function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
        if (event.key === "Enter") {
            event.preventDefault();
            add();
        }
    }

    return (
        <div>
            <h3 id={`${id}-label`} className="display section-label">{label}</h3>
            {hint && <p className="small">{hint}</p>}
            {values.length > 0 && (
                <div className="chips">
                    {values.map((value, index) => (
                        <span key={`${value}-${index}`} className="chip">
                            {value}
                            <button type="button" aria-label={`Remove ${value}`} onClick={() => onRemove(index)}>
                                ×
                            </button>
                        </span>
                    ))}
                </div>
            )}
            <div className="chip-input">
                <input
                    aria-labelledby={`${id}-label`}
                    value={draft}
                    placeholder={placeholder}
                    maxLength={120}
                    onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={handleKeyDown}
                />
                <button className="btn btn-quiet btn-small" type="button" onClick={add}>
                    Add
                </button>
            </div>
        </div>
    );
}