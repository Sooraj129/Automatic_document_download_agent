import { Request, Response, NextFunction } from "express";
import { verify, AuthPayload } from "../services/authService";

export interface AuthedRequest extends Request {
  user?: AuthPayload;
}

export function requireAuth(
  req: AuthedRequest,
  res: Response,
  next: NextFunction
): void {
  const header = req.headers.authorization ?? "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (!token) {
    res.status(401).json({ error: "Missing bearer token" });
    return;
  }
  try {
    req.user = verify(token);
    next();
  } catch {
    res.status(401).json({ error: "Invalid or expired token" });
  }
}
