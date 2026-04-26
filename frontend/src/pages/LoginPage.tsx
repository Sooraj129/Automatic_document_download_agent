import React, { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export const LoginPage: React.FC = () => {
  const { signIn } = useAuth();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("admin");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const location = useLocation() as { state?: { from?: { pathname?: string } } };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(username, password);
      navigate(location.state?.from?.pathname ?? "/", { replace: true });
    } catch {
      setError("Invalid credentials");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-shell login-shell--v2">
      <div className="login-aurora" aria-hidden />
      <form className="login-card login-card--v2" onSubmit={onSubmit}>
        <div className="login-brand">
          <div className="login-logo">DP</div>
          <div>
            <div className="login-app-name">Download Property Agent</div>
            <div className="login-app-sub">Texas county document console</div>
          </div>
        </div>

        <h1 className="login-heading">Welcome back</h1>
        <p className="login-subtitle">Sign in to continue to your dashboard</p>

        <div className="login-field">
          <label>Username</label>
          <input
            className="login-input"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoFocus
            autoComplete="username"
          />
        </div>

        <div className="login-field">
          <label>Password</label>
          <input
            className="login-input"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />
        </div>

        {error && <div className="login-error">{error}</div>}

        <button type="submit" className="login-submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>

        <div className="login-footnote">
          Default credentials: <code>admin / admin</code>
        </div>
      </form>
    </div>
  );
};
