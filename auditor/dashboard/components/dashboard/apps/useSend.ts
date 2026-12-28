"use client";

import { useState } from "react";

const ERRORS: Record<string, string> = {
    exists: "There is an app with this name already. Nothing was saved.",
    bad_name: "A name starts with a small letter, and has at most 40 small letters, digits and \"-\". Nothing was saved.",
    bad_limit: "A limit is a whole number above 0. Nothing was saved.",
    bad_value: "There is a value here that can't be saved. Nothing was saved.",
    no_app: "This app isn't there. Nothing was saved.",
    revoked_before: "Somebody else revoked this key before you.",
    no_person: "This person isn't here any more. Nothing was saved.",
    bad_email: "This is no email address. Nothing was saved.",
    known_email: "There is somebody with this email already. Nothing was saved.",
    has_password: "This person has a password already, so there is no new link.",
    changed_before: "Somebody else saved settings since you began. Nothing was saved.",
};

/** Sends a change to our own server. `error` says why it wasn't made. `onDone` is called after every answer, so that the page shows how things are now. */
export function useSend(onDone: () => void) {
    const [sending, setSending] = useState(false);
    const [error, setError] = useState("");

    /** What the server says, or null when nothing was changed. */
    async function send(url: string, body: object): Promise<Record<string, unknown> | null> {
        setSending(true);
        setError("");
        try {
            const answer = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
            if (answer.ok) return await answer.json();
            const { error, problem } = await answer.json().catch(() => ({}));
            setError(answer.status === 401 ? "Your login has ended. Nothing was saved. Log in again."
                : error === "wrong_settings" ? `Nothing was saved. ${problem}.` : ERRORS[error] ?? "That didn't work. Nothing was saved.");
        } catch {
            setError("The server didn't answer. Maybe it was saved: look at the list here before you repeat it. Revoke a new key that nobody has seen; for a link, make another one.");
        } finally {
            setSending(false);
            onDone();
        }
        return null;
    }
    return { send, sending, error, forget: () => setError("") };
}
