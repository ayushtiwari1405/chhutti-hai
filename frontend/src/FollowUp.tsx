import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "./api";

export type Kind = "WITHDRAW" | "CORRECT";
export type Earlier = { kind: Kind; reason: { en: string; hi: string } | null; done: boolean } | null;
type Preview = {
  blockers: string[];
  missingDates: string[];
  recipients: number;
  pending: boolean;
  alerts: { en?: string; hi?: string };
};

export default function FollowUp(props: {
  id: string;
  token: string;
  version: number;
  status: string;
  earlier: Earlier;
  order: object;
  demo: boolean;
  noNoteNeeded: boolean;
  kind: Kind | undefined;
  choose: (kind: Kind | undefined) => void;
  sent: () => Promise<void>;
  fail: (e: unknown) => void;
}) {
  const { id, token, version, status, earlier, order, demo, noNoteNeeded, kind, choose, sent, fail } = props;
  const [reason, setReason] = useState({ en: "", hi: "" });
  const [datesConfirmed, setDatesConfirmed] = useState(false);
  const [preview, setPreview] = useState<Preview & { key: string }>();
  const [confirming, setConfirming] = useState<{ body: object; preview: Preview }>();
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);

  const body = {
    kind,
    demo,
    order,
    noNoteNeeded,
    reason: reason.en.trim() || reason.hi.trim() ? reason : null,
  };
  const key = JSON.stringify([body, version]);

  useEffect(() => {
    if (!kind) return;
    let stale = false;
    const timer = setTimeout(async () => {
      try {
        const seen = await api<Preview>(`/orders/${id}/follow-up/preview`, { token, body });
        if (!stale) setPreview({ ...seen, key });
      } catch (e) {
        if (!stale) fail(e);
      }
    }, 400);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
    // `key` covers the whole body
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (confirming) dialog.current?.showModal();
    else dialog.current?.close();
  }, [confirming]);

  const unfinished = !demo && earlier && !earlier.done ? earlier : null;
  const withdrawn = status === "WITHDRAWN";
  const offered: Kind[] = unfinished
    ? unfinished.kind === "CORRECT"
      ? ["CORRECT", "WITHDRAW"]
      : ["WITHDRAW"]
    : withdrawn && !demo
      ? []
      : ["CORRECT", "WITHDRAW"];
  const label = (k: Kind) =>
    demo
      ? k === "CORRECT" ? "Test correction…" : "Test withdrawal…"
      : unfinished?.kind === k
        ? k === "CORRECT" ? "Retry correction…" : "Retry withdrawal…"
        : k === "CORRECT" ? "Correct…" : "Withdraw…";
  const fresh = kind && preview?.key === key ? preview : undefined;
  const canSend = !!fresh && !fresh.blockers.length && (!fresh.missingDates.length || datesConfirmed);

  async function send() {
    if (!confirming) return;
    setSending(true);
    try {
      const done = await api<{ delivered: number; failed: string[]; audioFailed: number }>(`/orders/${id}/follow-up`, {
        token,
        body: confirming.body,
      });
      setResult(
        `Delivered to ${done.delivered}.` +
          (done.failed.length ? ` ${done.failed.length} failed.` : "") +
          (done.audioFailed ? ` ${done.audioFailed} without audio.` : ""),
      );
      choose(undefined);
      if (!demo) await sent();
    } catch (e) {
      setResult(`Not sent: ${e instanceof Error ? e.message : "something went wrong"}`);
      if (e instanceof ApiError && e.status === 409) await sent();
      if (e instanceof ApiError && (e.status === 401 || e.status === 0)) fail(e);
    } finally {
      setSending(false);
      setConfirming(undefined);
    }
  }

  return (
    <section aria-label="Correct or withdraw" className="follow-up">
      <h2>{demo ? "Test a correction or withdrawal" : "Correct or withdraw"}</h2>
      {withdrawn && <p>This order was withdrawn.</p>}
      {unfinished && <p className="error">The last follow-up did not reach everyone.</p>}
      {!kind && (
        <div className="actions">
          {offered.map((k) => (
            <button key={k} onClick={() => { setResult(""); setDatesConfirmed(false); choose(k); }}>
              {label(k)}
            </button>
          ))}
        </div>
      )}
      {kind && (
        <>
          {kind === "CORRECT" && !unfinished && <p>Fix the fields above. The district can't change.</p>}
          {!fresh?.pending &&
            (["en", "hi"] as const).map((lang) => (
              <label key={lang}>
                Reason, optional ({lang === "en" ? "English" : "Hindi"})
                <input lang={lang} value={reason[lang]} onChange={(e) => setReason({ ...reason, [lang]: e.target.value })} />
              </label>
            ))}
          {!fresh && <p>Updating preview…</p>}
          {!!fresh?.blockers.length && (
            <div className="error">
              <strong>Can't send yet:</strong>
              <ul>{fresh.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
            </div>
          )}
          {fresh?.alerts.en && (
            <div className="alerts">
              <pre lang="en">{fresh.alerts.en}</pre>
              <pre lang="hi">{fresh.alerts.hi}</pre>
            </div>
          )}
          {!!fresh?.missingDates.length && (
            <label className="check">
              <input type="checkbox" checked={datesConfirmed} onChange={(e) => setDatesConfirmed(e.target.checked)} />
              The order does not state {fresh.missingDates.join(" or ")}. Send without it.
            </label>
          )}
          <div className="actions">
            <button
              className="primary"
              disabled={!canSend}
              onClick={() => fresh && setConfirming({ body: { ...body, version, datesConfirmed }, preview: fresh })}
            >
              Review and send…
            </button>
            <button onClick={() => { choose(undefined); void sent(); }}>Cancel</button>
          </div>
        </>
      )}
      {result && <p className="result" role="status">{result}</p>}

      <dialog ref={dialog} onClose={() => setConfirming(undefined)}>
        {confirming && (
          <>
            <h2>
              Send {demo ? "a TEST" : "this"} {kind === "CORRECT" ? "correction" : "withdrawal"} to{" "}
              {confirming.preview.recipients} person(s)?
            </h2>
            <div className="alerts">
              <pre lang="en">{confirming.preview.alerts.en}</pre>
              <pre lang="hi">{confirming.preview.alerts.hi}</pre>
            </div>
            {!demo && <p>The public page changes as soon as you confirm.</p>}
            <div className="actions">
              <button className="primary" disabled={sending} onClick={send}>{sending ? "Sending…" : "Send now"}</button>
              <button disabled={sending} onClick={() => setConfirming(undefined)}>Cancel</button>
            </div>
          </>
        )}
      </dialog>
    </section>
  );
}
