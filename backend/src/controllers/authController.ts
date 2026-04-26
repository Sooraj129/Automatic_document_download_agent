import { Request, Response } from "express";
import { login } from "../services/authService";

export function handleLogin(req: Request, res: Response): void {
  const { username, password } = req.body as {
    username?: string;
    password?: string;
  };
  if (!username || !password) {
    res.status(400).json({ error: "username and password are required" });
    return;
  }
  try {
    const token = login(username, password);
    res.json({ token, user: { username, role: "admin" } });
  } catch {
    res.status(401).json({ error: "Invalid credentials" });
  }
}
