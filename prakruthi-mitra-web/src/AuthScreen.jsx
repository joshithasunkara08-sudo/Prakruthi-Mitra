import { useState } from "react";
import { authApi, setToken } from "./api";

export default function AuthScreen({ onAuthenticated }) {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [village, setVillage] = useState("");
  const [preferredLang, setPreferredLang] = useState("te-IN");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res =
        mode === "register"
          ? await authApi.register({
              full_name: fullName,
              phone,
              village,
              preferred_lang: preferredLang,
              password,
            })
          : await authApi.login({ phone, password });

      setToken(res.access_token);
      onAuthenticated(res.farmer);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="leaf">🌱</span>
          <div>
            <h1>Prakruthi Mitra</h1>
            <p>Farmer Portal • SQLite Account Access</p>
          </div>
        </div>

        <div className="tabs">
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => { setMode("login"); setError(""); }}
          >
            Login
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => { setMode("register"); setError(""); }}
          >
            Register
          </button>
        </div>

        <form onSubmit={handleSubmit} className="auth-form">
          {mode === "register" && (
            <>
              <label>
                Full Name
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Ramesh Reddy"
                  required
                />
              </label>
              <label>
                Village / Mandal
                <input
                  value={village}
                  onChange={(e) => setVillage(e.target.value)}
                  placeholder="Siddipet"
                />
              </label>
              <label>
                Preferred Language
                <select value={preferredLang} onChange={(e) => setPreferredLang(e.target.value)}>
                  <option value="te-IN">Telugu (te-IN)</option>
                  <option value="hi-IN">Hindi (hi-IN)</option>
                  <option value="en-IN">English (en-IN)</option>
                </select>
              </label>
            </>
          )}

          <label>
            Mobile Number
            <input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="9876543210"
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 6 characters"
              required
            />
          </label>

          {error && <div className="error-box">{error}</div>}

          <button type="submit" className="primary-btn" disabled={loading}>
            {loading ? "Please wait..." : mode === "login" ? "Login to Farm Assistant" : "Create Farmer Account"}
          </button>
        </form>
      </div>
    </div>
  );
}