import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type District } from "./api";
import FollowUp, { type Earlier, type Kind } from "./FollowUp";

type Rule = { classes: string; action: string; start: string | null; end: string | null };
type Order = {
  isSchoolOrder: boolean;
  district: string | null;
  orderDate?: string | null;
  effectiveFrom: string | null;
  effectiveTo: string | null;
  rules: Rule[];
  exceptions: string[];
  note: { hi: string; en: string } | null;
  warnings?: string[];
  [other: string]: unknown;
};
type Item = {
  orderId: string;
  status: string;
  version: number;
  order: Order | null;
  delivered: number;
  sourceUrl: string;
  fileUrl: string;
  followUp: Earlier;
};
type Row = { orderId: string; status: string; createdAt: string; district: string | null };
type Preview = { blockers: string[]; missingDates: string[]; subscribers: number; alerts: { en?: string; hi?: string } };

const TOKEN_KEY = "chhutti-admin-token";
const message = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

export default function Review() {
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? "");
  const [rows, setRows] = useState<Row[]>();
  const [districts, setDistricts] = useState<District[]>([]);
  const [openId, setOpenId] = useState<string>();
  const [error, setError] = useState("");

  useEffect(() => {
    document.documentElement.lang = "en";
    document.title = "Review orders · Chhutti Hai?";
  }, []);

  const signOut = useCallback((reason = "") => {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken("");
    setRows(undefined);
    setOpenId(undefined);
    setError(reason);
  }, []);

  const fail = useCallback(
    (e: unknown) => (e instanceof ApiError && e.status === 401 ? signOut("Wrong admin token.") : setError(message(e))),
    [signOut],
  );

  const refresh = useCallback(async () => {
    try {
      setRows((await api<{ orders: Row[] }>("/orders", { token })).orders);
      setDistricts((await api<{ districts: District[] }>("/districts")).districts);
      setError("");
    } catch (e) {
      fail(e);
    }
  }, [token, fail]);

  useEffect(() => {
    if (token) void refresh();
  }, [token, refresh]);

  if (!token) {
    return (
      <div className="admin">
        <header className="mast">
          <div className="signin">
            <h1>Review orders</h1>
            <p>Chhutti Hai? operator sign-in</p>
          </div>
        </header>
        <main className="signin">
        {error && <p className="error" role="alert">{error}</p>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const value = String(new FormData(e.currentTarget).get("token") ?? "").trim();
            if (!value) return;
            sessionStorage.setItem(TOKEN_KEY, value);
            setError("");
            setToken(value);
          }}
        >
          <label>
            Admin token
            <input name="token" type="password" autoComplete="off" required />
          </label>
          <button className="primary">Continue</button>
        </form>
        </main>
      </div>
    );
  }

  return (
    <div className="admin">
      <header className="mast">
        <div className="review">
          <div>
            <h1>Review orders</h1>
            <p>Chhutti Hai? Nothing is sent until you confirm it.</p>
          </div>
          <nav>
            <a href="#/">Public page</a>
            <button onClick={() => signOut()}>Sign out</button>
          </nav>
        </div>
      </header>
      <main className="review">
      {error && <p className="error" role="alert">{error}</p>}

      {openId ? (
        <Editor
          key={openId}
          id={openId}
          token={token}
          districts={districts}
          fail={fail}
          close={() => {
            setOpenId(undefined);
            void refresh();
          }}
        />
      ) : (
        <>
          <Upload token={token} fail={fail} done={setOpenId} />
          <h2>Orders</h2>
          {!rows && <p>Loading…</p>}
          {rows?.length === 0 && <p>No orders yet. Upload one above.</p>}
          {!!rows?.length && (
            <table>
              <thead>
                <tr><th>Uploaded</th><th>District</th><th>Status</th><th></th></tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.orderId}>
                    <td>{new Date(row.createdAt).toLocaleString("en-IN")}</td>
                    <td>{row.district ?? "Not filled in"}</td>
                    <td><Status value={row.status} /></td>
                    <td><button onClick={() => setOpenId(row.orderId)}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
      </main>
    </div>
  );
}

const Status = ({ value }: { value: string }) => (
  <span className={`status ${value}`}>{value.replace("_", " ").toLowerCase()}</span>
);

function Upload({ token, fail, done }: { token: string; fail: (e: unknown) => void; done: (id: string) => void }) {
  const [busy, setBusy] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const file = data.get("file") as File;
    const sourceUrl = String(data.get("sourceUrl") ?? "").trim();
    if (!["application/pdf", "image/jpeg", "image/png"].includes(file.type)) {
      return fail(new Error("Choose a PDF, JPEG or PNG file."));
    }
    if (file.size > 10 * 1024 * 1024) return fail(new Error("The file is over 10 MB."));
    try {
      setBusy("Uploading…");
      const created = await api<{ orderId: string; upload: { url: string; fields: Record<string, string> } }>(
        "/orders/upload-url",
        { token, body: { contentType: file.type, ...(sourceUrl && { sourceUrl }) } },
      );
      const form = new FormData();
      Object.entries(created.upload.fields).forEach(([k, v]) => form.append(k, v));
      form.append("file", file); // S3 ignores fields that come after the file
      const response = await fetch(created.upload.url, { method: "POST", body: form });
      if (!response.ok) throw new Error(`Upload refused (HTTP ${response.status}).`);
      setBusy("Reading the order…");
      for (let i = 0; i < 60; i++) {
        const item = await api<Item>(`/orders/${created.orderId}`, { token });
        if (item.status !== "UPLOADING") return done(created.orderId);
        await new Promise((resolve) => setTimeout(resolve, 2000));
      }
      throw new Error("The file is taking too long to process. Open it from the list later.");
    } catch (e) {
      fail(e);
    } finally {
      setBusy("");
    }
  }

  return (
    <form className="upload" onSubmit={submit}>
      <h2>Upload an order</h2>
      <label>
        PDF or photo
        <input name="file" type="file" accept="application/pdf,image/jpeg,image/png" required />
      </label>
      <label>
        Official link (optional)
        <input name="sourceUrl" type="url" pattern="https://.*" placeholder="https://" />
      </label>
      <button className="primary" disabled={!!busy}>{busy || "Upload"}</button>
    </form>
  );
}

/** What gets previewed and sent: blank inputs become null, blank lines are dropped. */
function clean(order: Order): Order {
  const note = order.note && (order.note.en.trim() || order.note.hi.trim()) ? order.note : null;
  return {
    ...order,
    note,
    district: order.district || null,
    orderDate: order.orderDate || null,
    effectiveFrom: order.effectiveFrom || null,
    effectiveTo: order.effectiveTo || null,
    exceptions: order.exceptions.map((e) => e.trim()).filter(Boolean),
    rules: order.rules.map((r) => ({ ...r, start: r.start || null, end: r.end || null })),
  };
}

function Editor(props: {
  id: string;
  token: string;
  districts: District[];
  fail: (e: unknown) => void;
  close: () => void;
}) {
  const { id, token, districts, fail, close } = props;
  const [item, setItem] = useState<Item>();
  const [order, setOrder] = useState<Order>();
  const [demo, setDemo] = useState(false);
  const [datesConfirmed, setDatesConfirmed] = useState(false);
  const [noNoteNeeded, setNoNoteNeeded] = useState(false);
  const [preview, setPreview] = useState<Preview & { key: string }>();
  const [confirming, setConfirming] = useState<{ payload: Order; preview: Preview; demo: boolean }>();
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState("");
  const [kind, setKind] = useState<Kind>();
  const dialog = useRef<HTMLDialogElement>(null);

  const load = useCallback(async () => {
    try {
      const loaded = await api<Item>(`/orders/${id}`, { token });
      setItem(loaded);
      setOrder(loaded.order ?? undefined);
    } catch (e) {
      fail(e);
    }
  }, [id, token, fail]);

  useEffect(() => {
    void load();
  }, [load]);

  const payload = order && clean(order);
  const key = JSON.stringify([payload, demo]);

  useEffect(() => {
    if (!payload) return;
    let stale = false;
    const timer = setTimeout(async () => {
      try {
        const seen = await api<Preview>(`/orders/${id}/preview`, { token, body: { order: payload, demo } });
        if (!stale) setPreview({ ...seen, key });
      } catch (e) {
        if (!stale) fail(e);
      }
    }, 400);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
    // `key` covers payload and demo
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (confirming) dialog.current?.showModal();
    else dialog.current?.close();
  }, [confirming]);

  if (!item) return <p>Loading…</p>;
  if (!order || !payload) return <p>This file is still being processed. <button onClick={load}>Check again</button></p>;

  const closed = ["SENT", "REJECTED", "WITHDRAWN"].includes(item.status);
  const started = item.status === "SENT" || item.status === "APPROVED";
  const unfinished = !!item.followUp && !item.followUp.done;
  // Once sending has started the fields only change as part of a correction.
  const correcting = kind === "CORRECT" && !unfinished;
  const locked = (closed || item.status === "APPROVED") && !correcting;
  const fresh = preview?.key === key ? preview : undefined;
  const set = (changes: Partial<Order>) => {
    setOrder({ ...order, ...changes });
    setResult("");
    setDatesConfirmed(false);
  };
  const setRule = (index: number, changes: Partial<Rule>) =>
    set({ rules: order.rules.map((r, i) => (i === index ? { ...r, ...changes } : r)) });

  const needsNote = payload.exceptions.length > 0 && !payload.note && !noNoteNeeded && item.status !== "APPROVED";
  const needsDates = !!fresh?.missingDates.length && !datesConfirmed;
  const canSend = !!fresh && !fresh.blockers.length && !needsNote && !needsDates && (!closed || demo) && !["REJECTED", "WITHDRAWN"].includes(item.status);

  async function send() {
    if (!confirming || !item) return;
    setSending(true);
    try {
      const sent = await api<{ delivered: number; failed: string[]; audioFailed: number }>(`/orders/${id}/approve`, {
        token,
        body: {
          order: confirming.payload,
          version: item.version,
          demo: confirming.demo,
          datesConfirmed: true,
          noNoteNeeded: noNoteNeeded || item.status === "APPROVED",
        },
      });
      setResult(
        `Delivered to ${sent.delivered}.` +
          (sent.failed.length ? ` ${sent.failed.length} failed. Send again to retry them.` : "") +
          (sent.audioFailed ? ` ${sent.audioFailed} without audio.` : ""),
      );
      if (!confirming.demo) await load();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) await load();
      setResult(`Not sent: ${message(e)}`);
      if (e instanceof ApiError && (e.status === 401 || e.status === 0)) fail(e);
    } finally {
      setSending(false);
      setConfirming(undefined);
    }
  }

  async function reject() {
    if (!window.confirm("Reject this order? It can't be sent afterwards.")) return;
    try {
      await api(`/orders/${id}/reject`, { token, body: {} });
      close();
    } catch (e) {
      fail(e);
    }
  }

  return (
    <>
      <p>
        <button className="quiet" onClick={close}>← All orders</button> Status: <Status value={item.status} />
        {item.delivered > 0 && ` · delivered to ${item.delivered}`}
      </p>
      <div className="split">
        <section aria-label="Original document" className="original">
          {item.fileUrl.split("?")[0].endsWith(".pdf") ? (
            <iframe src={`${item.fileUrl}#navpanes=0&view=FitH`} title="Original order" />
          ) : (
            <img src={item.fileUrl} alt="Original order" />
          )}
          <p><a href={item.fileUrl} target="_blank" rel="noreferrer">Open the file</a> (link lasts 5 minutes)</p>
        </section>

        <section aria-label="Extracted fields">
          {!!order.warnings?.length && (
            <ul className="warnings">{order.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
          )}
          <fieldset disabled={locked}>
            <label className="check">
              <input type="checkbox" checked={order.isSchoolOrder === true} onChange={(e) => set({ isSchoolOrder: e.target.checked })} />
              This document changes school days or hours
            </label>
            <label>
              District
              <select value={order.district ?? ""} disabled={correcting && !demo} onChange={(e) => set({ district: e.target.value })}>
                <option value="">Choose…</option>
                {order.district && !districts.some((d) => d.key === order.district) && (
                  <option value={order.district}>{order.district} (not supported)</option>
                )}
                {districts.map((d) => <option key={d.key} value={d.key}>{d.en}</option>)}
              </select>
            </label>
            <div className="row">
              {(["orderDate", "effectiveFrom", "effectiveTo"] as const).map((field) => (
                <label key={field}>
                  {{ orderDate: "Issued", effectiveFrom: "From", effectiveTo: "To" }[field]}
                  <input type="date" value={order[field] ?? ""} onChange={(e) => set({ [field]: e.target.value })} />
                </label>
              ))}
            </div>

            <h3>Rules</h3>
            {order.rules.map((rule, i) => (
              <div className="row rule" key={i}>
                <label>
                  Classes
                  <input value={rule.classes} placeholder="1-8" onChange={(e) => setRule(i, { classes: e.target.value })} />
                </label>
                <label>
                  What happens
                  <select value={rule.action} onChange={(e) => setRule(i, { action: e.target.value })}>
                    <option value="CLOSED">Closed</option>
                    <option value="TIMING_CHANGE">Timings change</option>
                    <option value="ONLINE">Online</option>
                  </select>
                </label>
                <label>
                  Start
                  <input type="time" value={rule.start ?? ""} onChange={(e) => setRule(i, { start: e.target.value })} />
                </label>
                <label>
                  End
                  <input type="time" value={rule.end ?? ""} onChange={(e) => setRule(i, { end: e.target.value })} />
                </label>
                <button type="button" className="quiet" onClick={() => set({ rules: order.rules.filter((_, n) => n !== i) })}>
                  Remove
                </button>
              </div>
            ))}
            <button type="button" onClick={() => set({ rules: [...order.rules, { classes: "", action: "CLOSED", start: null, end: null }] })}>
              Add rule
            </button>

            <label>
              Exceptions in the order (one per line)
              <textarea rows={3} value={order.exceptions.join("\n")} onChange={(e) => set({ exceptions: e.target.value.split("\n") })} />
            </label>
            {(["en", "hi"] as const).map((lang) => (
              <label key={lang}>
                Note to parents ({lang === "en" ? "English" : "Hindi"})
                <textarea
                  rows={2}
                  lang={lang}
                  value={order.note?.[lang] ?? ""}
                  onChange={(e) => set({ note: { en: "", hi: "", ...order.note, [lang]: e.target.value } })}
                />
              </label>
            ))}
            {payload.exceptions.length > 0 && !payload.note && (
              <label className="check">
                <input type="checkbox" checked={noNoteNeeded} onChange={(e) => setNoNoteNeeded(e.target.checked)} />
                No note needed for these exceptions
              </label>
            )}
          </fieldset>
        </section>
      </div>

      <section aria-label="Preview" aria-live="polite" hidden={!!kind}>
        <h2>What parents will get</h2>
        <label className="check test">
          <input type="checkbox" checked={demo} onChange={(e) => setDemo(e.target.checked)} />
          Test send (marked “TEST: this is an old order”)
        </label>
        {!fresh && <p>Updating preview…</p>}
        {!!fresh?.blockers.length && (
          <div className="error">
            <strong>Can't send yet:</strong>
            <ul>{fresh.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
          </div>
        )}
        <Alerts alerts={fresh?.alerts} />
        {!!fresh?.missingDates.length && (
          <label className="check">
            <input type="checkbox" checked={datesConfirmed} onChange={(e) => setDatesConfirmed(e.target.checked)} />
            The order does not state {fresh.missingDates.join(" or ")}. Send without it.
          </label>
        )}
        {needsNote && <p>Write the note in both languages, or tick “No note needed”.</p>}
        {result && <p className="result" role="status">{result}</p>}
        <div className="actions">
          <button className="primary" disabled={!canSend} onClick={() => fresh && setConfirming({ payload, preview: fresh, demo })}>
            {demo ? "Send test…" : item.status === "APPROVED" ? "Retry sending…" : "Send…"}
          </button>
          {!locked && <button onClick={reject}>Reject</button>}
        </div>
      </section>

      {(started || item.status === "WITHDRAWN" || demo) && item.status !== "REJECTED" && (
        <FollowUp
          id={id}
          token={token}
          version={item.version}
          status={item.status}
          earlier={item.followUp}
          order={payload}
          demo={demo}
          noNoteNeeded={noNoteNeeded}
          kind={kind}
          choose={setKind}
          sent={load}
          fail={fail}
        />
      )}

      <dialog ref={dialog} onClose={() => setConfirming(undefined)}>
        {confirming && (
          <>
            <h2>
              Send {confirming.demo ? "a TEST alert" : "this alert"} to {confirming.preview.subscribers} subscriber(s) in{" "}
              {confirming.payload.district}?
            </h2>
            <Alerts alerts={confirming.preview.alerts} />
            <p>A delivered message can't be recalled.</p>
            <div className="actions">
              <button className="primary" disabled={sending} onClick={send}>{sending ? "Sending…" : "Send now"}</button>
              <button disabled={sending} onClick={() => setConfirming(undefined)}>Cancel</button>
            </div>
          </>
        )}
      </dialog>
    </>
  );
}

function Alerts({ alerts }: { alerts?: Preview["alerts"] }) {
  if (!alerts?.en) return null;
  return (
    <div className="alerts">
      <pre lang="en">{alerts.en}</pre>
      <pre lang="hi">{alerts.hi}</pre>
    </div>
  );
}
