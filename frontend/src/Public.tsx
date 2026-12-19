import { useEffect, useState } from "react";
import { api, safeLink, type District, type Lang } from "./api";

type Parts = { title: string; dates: string; rules: string[]; note: string | null };
type Order = { withdrawn: boolean; corrected: boolean; orderDate: string | null; actions: string[]; sourceUrl: string; text: Record<Lang, Parts> };

const BOT = "https://t.me/chutti_hai_alerts_bot";

const T = {
  hi: {
    name: "छुट्टी है?",
    tagline: "आपके ज़िले का सरकारी आदेश, आसान भाषा में",
    district: "ज़िला चुनें",
    loading: "देख रहे हैं…",
    failed: "जानकारी नहीं मिल पाई। इसका मतलब यह नहीं है कि कोई आदेश नहीं है।",
    retry: "फिर कोशिश करें",
    none: (d: string) => `${d} के लिए हमारे पास छुट्टी का कोई आदेश नहीं है।`,
    check: "पक्का करने के लिए अपने स्कूल से पूछें।",
    issued: "आदेश की तारीख़",
    official: "सरकारी आदेश देखें",
    telegram: "Telegram पर सूचना पाएँ",
    alertsHead: "अलर्ट सीधे आपके फ़ोन पर",
    alerts: "आपके ज़िले का आदेश मंज़ूर होते ही Telegram पर लिखा हुआ और आवाज़ वाला संदेश।",
    forwardHead: "कोई मैसेज फ़ॉरवर्ड होकर आया?",
    forward: "उसे हमारे Telegram बॉट को भेजें। वह आपके ज़िले के मंज़ूर आदेश दिखाएगा ताकि आप मिला सकें। वह सही या ग़लत का फ़ैसला नहीं करता।",
    sourceHead: "यह जानकारी कहाँ से आती है",
    source: "ज़िला प्रशासन के आदेशों से। भेजने से पहले एक व्यक्ति हर आदेश जाँचता है। यह सरकारी सेवा नहीं है।",
    withdrawn: "यह सूचना वापस ले ली गई है",
    corrected: "सुधारी गई",
    closed: "छुट्टी",
    timing: "समय बदला",
    online: "ऑनलाइन",
  },
  en: {
    name: "Chhutti Hai?",
    tagline: "Your district's school order, in plain words",
    district: "Choose your district",
    loading: "Checking…",
    failed: "We could not load this. That does not mean there is no order.",
    retry: "Try again",
    none: (d: string) => `We have no closure order for ${d}.`,
    check: "Check with your school to be sure.",
    issued: "Order issued",
    official: "See the official order",
    telegram: "Get alerts on Telegram",
    alertsHead: "Alerts on your phone",
    alerts: "A written and spoken message on Telegram as soon as your district's order is approved.",
    forwardHead: "Got a forwarded message?",
    forward: "Send it to our Telegram bot. It shows your district's approved orders so you can compare. It does not judge whether a message is true.",
    sourceHead: "Where this comes from",
    source: "District administration orders. A person checks each one before it is sent. This is not a government service.",
    withdrawn: "This notice was withdrawn",
    corrected: "Corrected",
    closed: "Closed",
    timing: "Timings changed",
    online: "Online",
  },
};

const KINDS = { CLOSED: ["closed", "closed"], TIMING_CHANGE: ["timing", "timing"], ONLINE: ["online", "online"] } as const;

// Private windows can refuse storage; the page still works without remembering.
function remembered(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function remember(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* not remembered */
  }
}

const formatDate = (iso: string, lang: Lang) => {
  const date = new Date(`${iso}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleDateString(lang === "hi" ? "hi-IN" : "en-IN", { day: "numeric", month: "long", year: "numeric" });
};

export default function Public() {
  const [lang, setLang] = useState<Lang>(remembered("lang") === "en" ? "en" : "hi");
  const [districts, setDistricts] = useState<District[]>([]);
  const [district, setDistrict] = useState(remembered("district") ?? "Lucknow");
  const [result, setResult] = useState<{ district: string; orders?: Order[]; failed?: true }>();
  const [attempt, setAttempt] = useState(0);
  const t = T[lang];

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t.name;
    remember("lang", lang);
  }, [lang, t.name]);

  useEffect(() => {
    let stale = false;
    setResult(undefined);
    remember("district", district);
    Promise.all([
      api<{ districts: District[] }>("/districts"),
      api<{ orders: Order[] }>(`/districts/${encodeURIComponent(district)}/status`),
    ]).then(
      ([list, status]) => {
        if (stale) return;
        setDistricts(list.districts);
        setResult({ district, orders: status.orders });
      },
      () => !stale && setResult({ district, failed: true }),
    );
    return () => {
      stale = true;
    };
  }, [district, attempt]);

  const current = result?.district === district ? result : undefined;
  const name = districts.find((d) => d.key === district)?.[lang] ?? district;

  return (
    <div className="public">
      <header>
        <div className="wrap">
          <div>
            <h1>{t.name}</h1>
            <p>{t.tagline}</p>
          </div>
          <button className="lang" onClick={() => setLang(lang === "hi" ? "en" : "hi")} lang={lang === "hi" ? "en" : "hi"}>
            {lang === "hi" ? "English" : "हिंदी"}
          </button>
        </div>
      </header>

      <main className="wrap">
        <label className="district">
          {t.district}
          <select value={district} onChange={(e) => setDistrict(e.target.value)}>
            {districts.length === 0 && <option value={district}>{district}</option>}
            {districts.map((d) => (
              <option key={d.key} value={d.key}>
                {d[lang]}
              </option>
            ))}
          </select>
        </label>

        <div aria-live="polite">
          {!current && <p className="big">{t.loading}</p>}
          {current?.failed && (
            <section className="notice unknown">
              <div className="band">
                <p className="big">{t.failed}</p>
              </div>
              <button onClick={() => setAttempt(attempt + 1)}>{t.retry}</button>
            </section>
          )}
          {current?.orders?.length === 0 && (
            <section className="notice unknown">
              <div className="band">
                <p className="big">{t.none(name)}</p>
              </div>
              <p>{t.check}</p>
            </section>
          )}
          {current?.orders?.map((order, i) => {
            const text = order.text[lang];
            if (order.withdrawn) {
              return (
                <article key={i} className="notice unknown">
                  <div className="band">
                    <h2>{t.withdrawn}</h2>
                    <p className="dates">{text.dates}</p>
                  </div>
                  <p>{t.check}</p>
                  <p className="meta">
                    <a href={safeLink(order.sourceUrl)} target="_blank" rel="noreferrer">
                      {t.official}
                    </a>
                  </p>
                </article>
              );
            }
            const kinds = [...new Set(order.actions)].map((a) => KINDS[a as keyof typeof KINDS]).filter(Boolean);
            return (
              <article key={i} className={`notice ${kinds.length === 1 ? kinds[0][0] : "mixed"}`}>
                <div className="band">
                  <p className="kinds">
                    {kinds.map(([style, label]) => (
                      <span key={style} className={style}>
                        {t[label]}
                      </span>
                    ))}
                    {order.corrected && <span>{t.corrected}</span>}
                  </p>
                  <h2>{text.title}</h2>
                  <p className="dates">{text.dates}</p>
                </div>
                <ul>
                  {text.rules.map((rule) => (
                    <li key={rule}>{rule}</li>
                  ))}
                </ul>
                {text.note && <p className="note">{text.note}</p>}
                <p className="meta">
                  {order.orderDate && `${t.issued}: ${formatDate(order.orderDate, lang)} · `}
                  <a href={safeLink(order.sourceUrl)} target="_blank" rel="noreferrer">
                    {t.official}
                  </a>
                </p>
              </article>
            );
          })}
        </div>

        <a className="subscribe" href={BOT} target="_blank" rel="noreferrer">
          {t.telegram}
        </a>

        <section className="about">
          <h2>{t.alertsHead}</h2>
          <p>{t.alerts}</p>
          <h2>{t.forwardHead}</h2>
          <p>{t.forward}</p>
          <h2>{t.sourceHead}</h2>
          <p>{t.source}</p>
        </section>
      </main>
    </div>
  );
}
