import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Public from "./Public";
import Review from "./Review";
import "./styles.css";

function App() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const onChange = () => setHash(location.hash);
    addEventListener("hashchange", onChange);
    return () => removeEventListener("hashchange", onChange);
  }, []);
  return hash.startsWith("#/review") ? <Review /> : <Public />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
